from copy import deepcopy

import pytest
from gallery_path.engagement_prior.service import execute, inspect, schema
from gallery_path.engagement_prior.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {
    "admitted_cards": [
        {
            "close": 90,
            "floor": 1,
            "group": "immersive",
            "id": "Dome",
            "open": 0,
            "queue": 8,
            "rate": 0.5,
            "topic": "space",
        },
        {
            "close": 90,
            "floor": 1,
            "group": "interactive",
            "id": "Hands",
            "open": 20,
            "queue": 2,
            "rate": 0.5,
            "topic": "robotics",
        },
        {
            "close": 60,
            "floor": 2,
            "group": "immersive",
            "id": "Orbit",
            "open": 0,
            "queue": 5,
            "rate": 0.7,
            "topic": "space",
        },
        {
            "close": 90,
            "floor": 2,
            "group": "audio",
            "id": "Wave",
            "open": 0,
            "queue": 3,
            "rate": 0.25,
            "topic": "sound",
        },
    ],
    "family_interests": {"robotics": 3.0, "sound": 1.0, "space": 4.0},
    "starting_floor": 1,
    "prior_strength": 1.5,
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_engagement_prior_reference(inputs):
    payload = execute(inputs)
    assert value_at(payload, "ranked_cards.0.id") == "Orbit"
    assert value_at(payload, "ranked_cards.0.posterior") == 0.630769


def test_unsupported_rate_reverts_to_the_gallery_prior(inputs):
    amendment = {
        "admitted_cards": [
            {"id": "cold", "topic": "space", "floor": 1, "queue": 0, "rate": 1, "observations": 0}
        ]
    }
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "ranked_cards.0.posterior") == 0.4
    assert value_at(payload, "ranked_cards.0.support") == 0


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "engagement_prior"


def test_schema_identifies_missing_inputs(inputs):
    del inputs["admitted_cards"]
    with pytest.raises(StageInputError) as problem:
        inspect(inputs)
    assert problem.value.fields[0]["field"] == "admitted_cards"
    assert "admitted_cards" in schema()["required"]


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
