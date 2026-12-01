from copy import deepcopy

import pytest
from gallery_path.deck_diversify.service import execute, inspect, schema
from gallery_path.deck_diversify.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {
    "ranked_cards": [
        {
            "close": 60,
            "floor": 2,
            "group": "immersive",
            "id": "Orbit",
            "open": 0,
            "queue": 5,
            "rate": 0.7,
            "topic": "space",
            "score": 1.601361,
            "posterior": 0.630769,
            "support": 5,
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
            "score": 1.558602,
            "posterior": 0.476923,
            "support": 5,
        },
        {
            "close": 90,
            "floor": 1,
            "group": "immersive",
            "id": "Dome",
            "open": 0,
            "queue": 8,
            "rate": 0.5,
            "topic": "space",
            "score": 1.511746,
            "posterior": 0.476923,
            "support": 5,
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
            "score": 0.584686,
            "posterior": 0.284615,
            "support": 5,
        },
    ],
    "starting_floor": 1,
    "card_limit": 3,
    "switch_cost": 0.4,
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_deck_diversify_reference(inputs):
    payload = execute(inputs)
    assert value_at(payload, "tour_cards.0.id") == "Hands"
    assert value_at(payload, "tour_cards.1.id") == "Dome"
    assert value_at(payload, "tour_cards.2.id") == "Wave"


def test_unknown_cards_cannot_change_the_relevance_of_first_card(inputs):
    amendment = {"card_limit": 1}
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "tour_cards.0.id") == "Hands"
    assert value_at(payload, "left_out") == ["Dome", "Orbit", "Wave"]


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "deck_diversify"


def test_schema_identifies_missing_inputs(inputs):
    del inputs["ranked_cards"]
    with pytest.raises(StageInputError) as problem:
        inspect(inputs)
    assert problem.value.fields[0]["field"] == "ranked_cards"
    assert "ranked_cards" in schema()["required"]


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
