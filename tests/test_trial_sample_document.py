import json
from pathlib import Path

from gallery_path.documents import read_file
from gallery_path.receipt import verify
from gallery_path.workflow import run


DATA = Path(__file__).resolve().parents[1] / "sample_data" / "gallery_path_trial.json"


def test_trial_sample_document_publishes_a_guarded_trial_deck():
    document = read_file(DATA)
    report = run(document)

    assert report["completed"] is True
    result = report["result"]
    assert result["decision"] == "PUBLISH_DECK"

    trial_stops = [stop for stop in result["journey"] if stop.get("trial")]
    assert [stop["exhibit"] for stop in trial_stops] == ["Pulsar"]
    assert result["handoff"]["trial_exhibits"] == ["Pulsar"]

    deck = report["stages"][3]["data"]["trial_push"]
    assert deck["placed"] == ["Pulsar"]
    assert deck["deferred"] == []
    # 试推没有让家长多跑楼层，也没有丢掉原导览的兴趣主题。
    assert deck["floor_changes"] == deck["baseline_floor_changes"]
    assert deck["baseline_topics_preserved"] is True


def test_trial_sample_keeps_legacy_interactions_out_of_the_revised_prior():
    report = run(read_file(DATA))
    orbit = next(
        card
        for card in report["stages"][2]["data"]["ranked_cards"]
        if card["id"] == "Orbit"
    )
    assert orbit["revision"] == 2
    assert orbit["support"] == 2
    assert orbit["legacy_observations"] == 40
    expected = (2 * 0.7 + 1.5 * 0.4) / (2 + 1.5)
    assert orbit["posterior"] == round(expected, 6)


def test_trial_sample_receipt_round_trips_against_its_source():
    document = read_file(DATA)
    report = run(document)
    checked = verify(report, document)
    assert checked["valid"] is True
    assert checked["source_match"] is True
    assert checked["damaged_stages"] == []
    # 指纹稳定：同一份单据重算结果一致。
    assert run(read_file(DATA))["receipt_sha256"] == report["receipt_sha256"]
    json.dumps(report, ensure_ascii=False, allow_nan=False)
