from copy import deepcopy

import pytest

from gallery_path.documents import read_scenario
from gallery_path.receipt import verify
from gallery_path.workflow import WorkflowError, run


def _revised_case():
    case = deepcopy(read_scenario("regular"))
    # Orbit 改版到第 2 版：40 条旧互动隔离，仅 2 条当版样本。
    for card in case["cards"]:
        if card["id"] == "Orbit":
            card["revision"] = 2
            card["legacy_observations"] = 40
            card["observations"] = 2
    # 新增一张同主题（space）、同层（1 楼）、不同组的改版试推卡。
    case["cards"].append(
        {
            "id": "Pulsar",
            "topic": "space",
            "floor": 1,
            "queue": 4,
            "open": 0,
            "close": 90,
            "group": "tactile",
            "rate": 0.8,
            "revision": 2,
            "observations": 1,
            "legacy_observations": 33,
        }
    )
    case["trial_push"] = {"exhibit_ids": ["Pulsar"]}
    return case


def test_trial_deck_is_published_through_the_same_pipeline():
    report = run(_revised_case())
    assert report["completed"] is True
    assert report["stage_count"] == 5
    result = report["result"]
    assert result["decision"] == "PUBLISH_DECK"
    trial_stops = [stop for stop in result["journey"] if stop.get("trial")]
    assert [stop["exhibit"] for stop in trial_stops] == ["Pulsar"]
    assert result["handoff"]["trial_exhibits"] == ["Pulsar"]


def test_trial_keeps_baseline_floor_path_and_interest_topics():
    baseline = run(deepcopy(read_scenario("regular")))["result"]
    report = run(_revised_case())
    deck = report["stages"][3]["data"]["trial_push"]
    # 家长不多跑楼层：试推导览的楼层变更不超过原导览。
    assert report["result"]["changes_of_floor"] <= baseline["changes_of_floor"]
    assert deck["floor_changes"] <= deck["baseline_floor_changes"]
    # 原导览覆盖的兴趣主题全部保留。
    assert deck["baseline_topics_preserved"] is True
    assert {"space", "robotics", "sound"}.issubset(_topics_of(report))


def _topics_of(report):
    topic_by_id = {
        card["id"]: card["topic"]
        for card in report["stages"][2]["data"]["ranked_cards"]
    }
    return {
        topic_by_id[stop["exhibit"]]
        for stop in report["result"]["journey"]
    }


def test_legacy_interactions_never_feed_the_revised_prior():
    report = run(_revised_case())
    orbit = next(
        card
        for card in report["stages"][2]["data"]["ranked_cards"]
        if card["id"] == "Orbit"
    )
    assert orbit["revision"] == 2
    assert orbit["support"] == 2
    assert orbit["legacy_observations"] == 40
    # 仅用 2 条当版样本与馆内均值平滑，旧的 40 条不参与。
    expected = (2 * 0.7 + 1.5 * 0.4) / (2 + 1.5)
    assert orbit["posterior"] == round(expected, 6)


def test_late_interactions_cannot_rewrite_an_already_sealed_receipt():
    sealed = run(_revised_case())
    fingerprint = sealed["receipt_sha256"]
    station_order = [stop["exhibit"] for stop in sealed["result"]["journey"]]

    # 晚到的互动只追加在当版样本上，重新出单是一份新单据；旧单指纹保持不变。
    later = _revised_case()
    for card in later["cards"]:
        if card["id"] == "Pulsar":
            card["observations"] = 50
    rerun = run(later)
    assert sealed["receipt_sha256"] == fingerprint
    assert [stop["exhibit"] for stop in sealed["result"]["journey"]] == station_order

    # 旧单仍可凭原始单据复算核对，站序与签发时一致。
    checked = verify(sealed, _revised_case())
    assert checked["valid"] is True
    assert checked["damaged_stages"] == []
    # 新单据与旧单是不同指纹，证明晚到数据没有回写旧单。
    assert rerun["receipt_sha256"] != fingerprint


def test_trial_push_is_an_optional_document_field():
    regular = deepcopy(read_scenario("regular"))
    report = run(regular)
    assert "trial_push" not in report["stages"][3]["data"]
    # 未声明 trial_push 时，决策与原行为完全一致。
    assert report["result"]["decision"] == "PUBLISH_DECK"


def test_unknown_trial_field_is_still_rejected_at_the_envelope(case):
    case["trial_push_typo"] = {"exhibit_ids": ["Pulsar"]}
    with pytest.raises(WorkflowError) as problem:
        run(case)
    assert problem.value.code == "INVALID_DOCUMENT"
    assert problem.value.fields == [
        {"field": "trial_push_typo", "kind": "unexpected"}
    ]


def test_operations_blocking_still_keeps_a_trial_card_off_the_route():
    case = _revised_case()
    for card in case["cards"]:
        if card["id"] == "Pulsar":
            card["queue"] = 99  # 超过 queue_limit，运营拦截优先于试推
    report = run(case)
    assert "Pulsar" in report["result"]["excluded_by_operations"]
    assert all(stop["exhibit"] != "Pulsar" for stop in report["result"]["journey"])
    deck = report["stages"][3]["data"]["trial_push"]
    assert deck["placed"] == []
    assert deck["deferred"][0]["reason"] == "NOT_IN_RANKED_POOL"


def test_zero_quota_leaves_the_baseline_route_untouched():
    case = deepcopy(read_scenario("regular"))
    case["cards"].append(
        {
            "id": "Pulsar", "topic": "space", "floor": 1, "queue": 4,
            "open": 0, "close": 90, "group": "tactile", "rate": 0.8,
        }
    )
    case["trial_push"] = {"exhibit_ids": ["Pulsar"], "limit": 0}
    baseline_ids = [
        stop["exhibit"] for stop in run(deepcopy(read_scenario("regular")))["result"]["journey"]
    ]
    report = run(case)
    assert [stop["exhibit"] for stop in report["result"]["journey"]] == baseline_ids
    deck = report["stages"][3]["data"]["trial_push"]
    assert deck["placed"] == []
    assert deck["deferred"][0]["reason"] == "TRIAL_QUOTA_FILLED"


def test_trial_run_is_deterministic_under_key_reordering():
    case = _revised_case()
    permuted = dict(reversed(list(case.items())))
    assert run(case)["receipt_sha256"] == run(permuted)["receipt_sha256"]
