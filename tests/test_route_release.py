from copy import deepcopy

import pytest
from gallery_path.route_release.service import execute, inspect, schema
from gallery_path.route_release.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {
    "tour_cards": [
        {"id": "Hands", "floor": 1, "group": "interactive", "utility": 1.558602},
        {"id": "Dome", "floor": 1, "group": "immersive", "utility": 1.511746},
        {"id": "Wave", "floor": 2, "group": "audio", "utility": 0.184686},
    ],
    "blocked_cards": {"Laser": ["QUEUE_LIMIT"]},
    "starting_floor": 1,
    "left_out": ["Orbit"],
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_route_release_reference(inputs):
    payload = execute(inputs)
    assert value_at(payload, "decision") == "PUBLISH_DECK"
    assert value_at(payload, "changes_of_floor") == 1
    assert value_at(payload, "journey.2.exhibit") == "Wave"


def test_empty_eligibility_has_a_business_fallback(inputs):
    amendment = {"tour_cards": []}
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "decision") == "SHOW_FLOOR_MAP"
    assert value_at(payload, "journey") == []
    assert value_at(payload, "changes_of_floor") == 0


def test_operations_exclusion_survives_ranking(inputs):
    amendment = {"blocked_cards": {"Laser": ["QUEUE_LIMIT", "OUTSIDE_VISIT_WINDOW"]}}
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "excluded_by_operations.Laser") == [
        "QUEUE_LIMIT",
        "OUTSIDE_VISIT_WINDOW",
    ]


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "route_release"


def test_schema_identifies_missing_inputs(inputs):
    del inputs["tour_cards"]
    with pytest.raises(StageInputError) as problem:
        inspect(inputs)
    assert problem.value.fields[0]["field"] == "tour_cards"
    assert "tour_cards" in schema()["required"]


def test_stage_observations_are_present_and_stable(inputs):
    stage_record = inspect(inputs)
    assert stage_record["observations"]
    assert stage_record["observations"] == inspect(inputs)["observations"]


def test_stage_never_mutates_the_request(inputs):
    pristine = deepcopy(inputs)
    first = execute(inputs)
    second = execute(inputs)
    assert inputs == pristine
    assert first == second
    assert first is not second
