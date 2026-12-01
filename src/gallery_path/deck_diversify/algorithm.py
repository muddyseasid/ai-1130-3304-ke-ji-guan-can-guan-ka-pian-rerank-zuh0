from .contracts import DeckDiversify


def _greedy(ranked_cards, starting_floor, card_limit, switch_cost):
    """贪心重排：每次选卡重算楼层变更成本，并强制打散连续同类分组。"""
    remaining = {card["id"]: card for card in ranked_cards}
    if len(remaining) != len(ranked_cards):
        raise ValueError("duplicate card in rank list")
    selection = []
    previous = None
    floor = starting_floor
    while remaining and len(selection) < card_limit:
        candidates = []
        for card in remaining.values():
            if card["group"] == previous:
                continue
            increment = card["score"] - switch_cost * abs(card["floor"] - floor)
            candidates.append((-increment, card["id"]))
        if not candidates:
            break
        _, identity = min(candidates)
        picked = remaining.pop(identity)
        selection.append(
            {
                "id": identity,
                "floor": picked["floor"],
                "group": picked["group"],
                "topic": picked["topic"],
                "score": picked["score"],
                "utility": round(
                    picked["score"] - switch_cost * abs(picked["floor"] - floor), 6
                ),
            }
        )
        floor, previous = picked["floor"], picked["group"]
    return selection, sorted(remaining)


def _floor_transitions(entries, starting_floor):
    total = 0
    last = starting_floor
    for entry in entries:
        total += abs(entry["floor"] - last)
        last = entry["floor"]
    return total


def _route_entry(card, *, trial, switch_cost, current_floor):
    entry = {
        "id": card["id"],
        "floor": card["floor"],
        "group": card["group"],
        "topic": card["topic"],
        "utility": round(card["score"] - switch_cost * abs(card["floor"] - current_floor), 6),
    }
    if trial:
        entry["trial"] = True
    return entry


def _public_cards(entries):
    """对外只暴露导览卡契约字段；topic/score 仅为内部选卡所用。"""
    cards = []
    for entry in entries:
        card = {
            "id": entry["id"],
            "floor": entry["floor"],
            "group": entry["group"],
            "utility": entry["utility"],
        }
        if entry.get("trial"):
            card["trial"] = True
        cards.append(card)
    return cards


def calculate(request: DeckDiversify) -> dict:
    ranked_cards = request.ranked_cards
    starting_floor = request.starting_floor
    card_limit = request.card_limit
    switch_cost = request.switch_cost
    if card_limit < 1 or card_limit > 30 or switch_cost < 0:
        raise ValueError("invalid deck size or cost")

    trial_request = request.trial_push
    if trial_request is None:
        baseline, baseline_left_out = _greedy(
            ranked_cards, starting_floor, card_limit, switch_cost
        )
        return {"tour_cards": _public_cards(baseline), "left_out": baseline_left_out}

    wanted = trial_request["exhibit_ids"]
    quota = trial_request.get("limit", len(wanted))
    pool = {card["id"]: card for card in ranked_cards}
    if len(pool) != len(ranked_cards):
        raise ValueError("duplicate card in rank list")

    # 基线导览先按原规则计算，试推卡不参与基线选卡，只在后续受控环节进入。
    trial_ids = set(wanted)
    baseline_pool = [card for card in ranked_cards if card["id"] not in trial_ids]
    baseline, baseline_left_out = _greedy(
        baseline_pool, starting_floor, card_limit, switch_cost
    )
    baseline_floor_changes = _floor_transitions(baseline, starting_floor)
    baseline_topics = {entry["topic"] for entry in baseline}
    entries = [dict(entry) for entry in baseline]
    placed: list[str] = []
    # 每个试推展项最终只保留一条未入选原因。
    reasons: dict[str, str] = {}
    occupied = {entry["id"] for entry in entries}
    # 试推候选按既有推荐排序取优先级，保证结果可复现。
    ordered = [card for card in ranked_cards if card["id"] in wanted]
    rank_position = {card["id"]: index for index, card in enumerate(ranked_cards)}

    # 阶段一：同主题原位替换。保住原导览覆盖的兴趣主题，且楼层变更不增加。
    for identity in wanted:
        if identity not in rank_position:
            reasons[identity] = "NOT_IN_RANKED_POOL"
    for card in ordered:
        identity = card["id"]
        if identity in reasons:
            continue
        if len(placed) >= quota:
            reasons[identity] = "TRIAL_QUOTA_FILLED"
            continue
        target = next(
            (
                index
                for index, entry in enumerate(entries)
                if entry["topic"] == card["topic"] and "trial" not in entry
            ),
            None,
        )
        if target is None:
            reasons[identity] = "TOPIC_NOT_COVERED_BY_BASELINE"
            continue
        previous_group = entries[target - 1]["group"] if target > 0 else None
        next_group = entries[target + 1]["group"] if target + 1 < len(entries) else None
        if card["group"] in (previous_group, next_group):
            reasons[identity] = "CONSECUTIVE_GROUP_CONFLICT"
            continue
        # 同层原位替换：试推卡与被替换卡楼层一致，楼层动线逐段不变，家长不会多跑楼层。
        if card["floor"] != entries[target]["floor"]:
            reasons[identity] = "FLOOR_CHANGE_INCREASED"
            continue
        current_floor = starting_floor if target == 0 else entries[target - 1]["floor"]
        candidate = _route_entry(
            card, trial=True, switch_cost=switch_cost, current_floor=current_floor
        )
        replaced = entries[target]["id"]
        entries = entries[:target] + [candidate] + entries[target + 1 :]
        occupied.discard(replaced)
        occupied.add(identity)
        placed.append(identity)

    # 阶段二：名额与卡位仍有余量时，仅在当前楼层同层追加，避免家长多跑楼层。
    # 追加不替换任何基线卡，原导览的兴趣主题天然保留，因此“主题不在基线内”的
    # 试推卡仍可在同层、不同组、有余量时追加进来。
    floor = entries[-1]["floor"] if entries else starting_floor
    previous_group = entries[-1]["group"] if entries else None
    appendable = {"TOPIC_NOT_COVERED_BY_BASELINE"}
    for card in ordered:
        identity = card["id"]
        if identity in occupied:
            continue
        if identity in reasons and reasons[identity] not in appendable:
            continue
        if len(placed) >= quota or len(entries) >= card_limit:
            reasons.setdefault(identity, "TRIAL_CAPACITY_FILLED")
        elif card["floor"] != floor:
            # 楼层与分组是硬性动线约束，优先于阶段一的主题归类原因。
            reasons[identity] = "FLOOR_CHANGE_INCREASED"
        elif card["group"] == previous_group:
            reasons[identity] = "CONSECUTIVE_GROUP_CONFLICT"
        else:
            entries.append(
                _route_entry(card, trial=True, switch_cost=switch_cost, current_floor=floor)
            )
            occupied.add(identity)
            placed.append(identity)
            reasons.pop(identity, None)
            previous_group = card["group"]

    deferred = [{"id": identity, "reason": reasons[identity]} for identity in wanted if identity in reasons]
    covered = {entry["topic"] for entry in entries}
    swapped_out = {
        entry["id"] for entry in baseline if entry["id"] not in occupied
    }
    left_out = sorted(
        set(baseline_left_out)
        | swapped_out
        | {
            identity
            for identity in wanted
            if identity not in placed and identity in pool and identity not in occupied
        }
    )
    return {
        "tour_cards": _public_cards(entries),
        "left_out": left_out,
        "trial_push": {
            "requested": list(wanted),
            "quota": quota,
            "placed": placed,
            "deferred": deferred,
            "baseline_topics_preserved": baseline_topics.issubset(covered),
            "baseline_floor_changes": baseline_floor_changes,
            "floor_changes": _floor_transitions(entries, starting_floor),
        },
    }


def review(request: DeckDiversify, output: dict) -> dict:
    if not (
        all(
            a["group"] != b["group"] for a, b in zip(output["tour_cards"], output["tour_cards"][1:])
        )
    ):
        raise ValueError("deck_diversify" + " 结果无法与业务输入对账")
    result = {
        "route_card_count": len(output["tour_cards"]),
        "spare_cards": len(output["left_out"]),
        "used_gallery_groups": len({row["group"] for row in output["tour_cards"]}),
    }
    if "trial_push" in output:
        result["trial_cards_issued"] = len(output["trial_push"]["placed"])
        result["trial_cards_deferred"] = len(output["trial_push"]["deferred"])
    return result
