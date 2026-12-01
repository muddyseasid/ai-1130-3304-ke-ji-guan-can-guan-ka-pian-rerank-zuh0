from .contracts import DeckDiversify


def calculate(request: DeckDiversify) -> dict:
    ranked_cards = request.ranked_cards
    starting_floor = request.starting_floor
    card_limit = request.card_limit
    switch_cost = request.switch_cost
    if card_limit < 1 or card_limit > 30 or switch_cost < 0:
        raise ValueError("invalid deck size or cost")
    remaining = {card["id"]: card for card in ranked_cards}
    if len(remaining) != len(ranked_cards):
        raise ValueError("duplicate card in rank list")
    selection = []
    previous = None
    floor = starting_floor
    while remaining and len(selection) < card_limit:
        ranked = []
        for card in remaining.values():
            if card["group"] == previous:
                continue
            increment = card["score"] - switch_cost * abs(card["floor"] - floor)
            ranked.append((-increment, card["id"]))
        if not ranked:
            break
        negative, identity = min(ranked)
        picked = remaining.pop(identity)
        selection.append(
            {
                "id": identity,
                "floor": picked["floor"],
                "group": picked["group"],
                "utility": round(-negative, 6),
            }
        )
        floor, previous = picked["floor"], picked["group"]
    return {"tour_cards": selection, "left_out": sorted(remaining)}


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
    return result
