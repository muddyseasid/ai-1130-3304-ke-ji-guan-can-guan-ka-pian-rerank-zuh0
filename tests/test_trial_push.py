from copy import deepcopy

import pytest
from gallery_path.deck_diversify.service import execute, inspect
from gallery_path.deck_diversify.contracts import StageInputError


def _row(id, floor, group, topic, score):
    return {
        "close": 90, "floor": floor, "group": group, "id": id, "open": 0,
        "posterior": 0.5, "queue": 3, "rate": 0.5, "score": score,
        "support": 5, "topic": topic,
    }


# 全部位于 1 楼的基线卡组，楼层变更为 0，便于验证“家长不多跑楼层”。
RANKED = [
    _row("Hands", 1, "interactive", "robotics", 1.558602),
    _row("Dome", 1, "immersive", "space", 1.511746),
    _row("Bloom", 1, "audio", "sound", 1.2),
]
BASE = {
    "ranked_cards": RANKED,
    "starting_floor": 1,
    "card_limit": 3,
    "switch_cost": 0.4,
}


@pytest.fixture
def inputs():
    return deepcopy(BASE)


def _with_trial(inputs, *cards, limit=None):
    inputs["ranked_cards"] = RANKED + list(cards)
    request = {"exhibit_ids": [card["id"] for card in cards]}
    if limit is not None:
        request["limit"] = limit
    inputs["trial_push"] = request
    return execute(inputs)


def test_same_floor_same_topic_swap_is_issued_without_extra_floors(inputs):
    out = _with_trial(inputs, _row("Gizmo", 1, "tactile", "robotics", 2.0))
    report = out["trial_push"]
    assert report["placed"] == ["Gizmo"]
    assert report["deferred"] == []
    assert report["baseline_topics_preserved"] is True
    assert report["floor_changes"] == report["baseline_floor_changes"] == 0
    ids = [card["id"] for card in out["tour_cards"]]
    assert "Gizmo" in ids and "Hands" not in ids
    issued = next(card for card in out["tour_cards"] if card["id"] == "Gizmo")
    assert issued["trial"] is True
    assert "Hands" in out["left_out"]


def test_cross_floor_trial_is_deferred_to_keep_family_on_one_level(inputs):
    out = _with_trial(inputs, _row("Nova", 2, "tactile", "robotics", 2.0))
    report = out["trial_push"]
    assert report["placed"] == []
    assert report["deferred"] == [{"id": "Nova", "reason": "FLOOR_CHANGE_INCREASED"}]
    assert [card["id"] for card in out["tour_cards"]] == ["Hands", "Dome", "Bloom"]
    assert "Nova" in out["left_out"]


def test_trial_cannot_drop_a_baseline_interest_topic(inputs):
    # 基线已占满 card_limit：新主题卡既无法同主题替换，也没有追加余量。
    inputs["ranked_cards"] = RANKED + [_row("Echo", 1, "visual", "space", 1.1)]
    inputs["card_limit"] = 3
    inputs["trial_push"] = {"exhibit_ids": ["Myst"]}
    inputs["ranked_cards"].append(_row("Myst", 1, "visual", "biology", 2.0))
    out = execute(inputs)
    report = out["trial_push"]
    assert report["placed"] == []
    assert report["deferred"][0]["reason"] == "TOPIC_NOT_COVERED_BY_BASELINE"
    assert report["baseline_topics_preserved"] is True
    # 导览仍由原基线卡组构成，兴趣主题一个不少
    assert [card["id"] for card in out["tour_cards"]] == ["Hands", "Dome", "Bloom"]


def test_trial_respects_the_consecutive_group_breakup(inputs):
    # 替换 Hands（第 1 位）时，immersive 与后一张 Dome 同组会连续。
    out = _with_trial(inputs, _row("Dup", 1, "immersive", "robotics", 2.0))
    assert out["trial_push"]["deferred"][0]["reason"] == "CONSECUTIVE_GROUP_CONFLICT"


def test_trial_quota_caps_how_many_new_exhibits_enter(inputs):
    out = _with_trial(
        inputs,
        _row("A1", 1, "tactile", "robotics", 2.0),
        _row("A2", 1, "visual", "sound", 1.9),
        limit=1,
    )
    report = out["trial_push"]
    assert len(report["placed"]) == 1
    assert report["deferred"] == [{"id": "A2", "reason": "TRIAL_QUOTA_FILLED"}]


def test_unknown_trial_id_is_reported_not_silently_dropped(inputs):
    inputs["trial_push"] = {"exhibit_ids": ["Ghost"]}
    out = execute(inputs)
    assert out["trial_push"]["deferred"] == [
        {"id": "Ghost", "reason": "NOT_IN_RANKED_POOL"}
    ]
    assert out["trial_push"]["placed"] == []


def test_spare_slot_allows_a_same_floor_append(inputs):
    # 基线 3 张卡后仍有卡位余量；Tail 的主题不在基线覆盖内，替换阶段不收，
    # 但在同层、不同组、有余量时走追加路径。
    inputs["ranked_cards"] = RANKED + [_row("Echo", 1, "audio", "space", 0.9)]
    inputs["card_limit"] = 4
    inputs["trial_push"] = {"exhibit_ids": ["Tail"]}
    inputs["ranked_cards"].append(_row("Tail", 1, "tactile", "biology", 1.0))
    out = execute(inputs)
    report = out["trial_push"]
    assert report["placed"] == ["Tail"]
    assert report["floor_changes"] == 0
    assert [card["id"] for card in out["tour_cards"]][-1] == "Tail"
    assert all(card["floor"] == 1 for card in out["tour_cards"])


def test_cross_floor_append_is_rejected(inputs):
    inputs["ranked_cards"] = RANKED + [_row("Echo", 1, "audio", "space", 0.9)]
    inputs["card_limit"] = 4
    inputs["trial_push"] = {"exhibit_ids": ["Tail2"]}
    inputs["ranked_cards"].append(_row("Tail2", 2, "tactile", "biology", 1.0))
    out = execute(inputs)
    assert out["trial_push"]["deferred"][0]["reason"] == "FLOOR_CHANGE_INCREASED"
    assert out["trial_push"]["placed"] == []


def test_baseline_route_is_unchanged_when_trial_is_requested(inputs):
    without = execute(deepcopy(BASE))
    inputs["ranked_cards"] = RANKED + [_row("X", 1, "visual", "biology", 9.9)]
    inputs["trial_push"] = {"exhibit_ids": ["X"]}
    with_trial = execute(inputs)
    baseline_ids = [card["id"] for card in without["tour_cards"]]
    kept = [card["id"] for card in with_trial["tour_cards"] if not card.get("trial")]
    assert kept == baseline_ids


def test_without_trial_push_the_legacy_output_shape_is_unchanged(inputs):
    out = execute(inputs)
    assert "trial_push" not in out
    assert all("trial" not in card for card in out["tour_cards"])


def test_each_deferred_exhibit_keeps_a_single_reason(inputs):
    out = _with_trial(
        inputs,
        _row("A1", 1, "tactile", "robotics", 2.0),
        _row("A2", 1, "visual", "sound", 1.9),
        limit=1,
    )
    ids = [item["id"] for item in out["trial_push"]["deferred"]]
    assert len(ids) == len(set(ids))


def test_invalid_trial_contract_is_rejected(inputs):
    inputs["trial_push"] = {"exhibit_ids": []}
    with pytest.raises(StageInputError):
        inspect(inputs)
    inputs2 = deepcopy(BASE)
    inputs2["trial_push"] = {"exhibit_ids": ["A", "A"]}
    with pytest.raises(StageInputError):
        inspect(inputs2)
    inputs3 = deepcopy(BASE)
    inputs3["trial_push"] = {"exhibit_ids": ["A"], "limit": 5}
    with pytest.raises(StageInputError):
        inspect(inputs3)


def test_trial_observations_are_stable(inputs):
    out = _with_trial(inputs, _row("Gizmo", 1, "tactile", "robotics", 2.0))
    record = inspect(
        {**deepcopy(BASE),
         "ranked_cards": RANKED + [_row("Gizmo", 1, "tactile", "robotics", 2.0)],
         "trial_push": {"exhibit_ids": ["Gizmo"]}}
    )
    assert record["observations"]["trial_cards_issued"] == 1
    assert record["observations"]["trial_cards_deferred"] == 0
    assert record["data"] == out
