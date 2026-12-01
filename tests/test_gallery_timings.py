from copy import deepcopy

import pytest
from gallery_path.gallery_timings.service import execute, inspect, schema
from gallery_path.gallery_timings.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {
    "cards": [
        {
            "id": "Dome",
            "topic": "space",
            "floor": 1,
            "queue": 8,
            "open": 0,
            "close": 90,
            "group": "immersive",
            "rate": 0.5,
        },
        {
            "id": "Orbit",
            "topic": "space",
            "floor": 2,
            "queue": 5,
            "open": 0,
            "close": 60,
            "group": "immersive",
            "rate": 0.7,
        },
        {
            "id": "Hands",
            "topic": "robotics",
            "floor": 1,
            "queue": 2,
            "open": 20,
            "close": 90,
            "group": "interactive",
            "rate": 0.5,
        },
        {
            "id": "Wave",
            "topic": "sound",
            "floor": 2,
            "queue": 3,
            "open": 0,
            "close": 90,
            "group": "audio",
            "rate": 0.25,
        },
        {
            "id": "Laser",
            "topic": "space",
            "floor": 1,
            "queue": 15,
            "open": 0,
            "close": 90,
            "group": "interactive",
            "rate": 0.9,
        },
    ],
    "visit_minute": 30,
    "queue_limit": 12,
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_gallery_timings_reference(inputs):
    payload = execute(inputs)
    assert value_at(payload, "admitted_cards.1.id") == "Hands"
    assert value_at(payload, "blocked_cards.Laser") == ["QUEUE_LIMIT"]


def test_exhibit_is_closed_at_the_right_boundary(inputs):
    amendment = {"visit_minute": 60}
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "blocked_cards.Orbit") == ["OUTSIDE_VISIT_WINDOW"]


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "gallery_timings"


def test_schema_identifies_missing_inputs(inputs):
    del inputs["cards"]
    with pytest.raises(StageInputError) as problem:
        inspect(inputs)
    assert problem.value.fields[0]["field"] == "cards"
    assert "cards" in schema()["required"]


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
