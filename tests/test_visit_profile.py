from copy import deepcopy

import pytest
from gallery_path.visit_profile.service import execute, inspect, schema
from gallery_path.visit_profile.contracts import StageInputError


from conftest import value_at


BASE_INPUT = {
    "visits": [
        {"member": "child", "topic": "space", "weight": 4},
        {"member": "adult", "topic": "robotics", "weight": 3},
        {"member": "child", "topic": "sound", "weight": 1},
    ],
    "access_floor": 1,
}


@pytest.fixture
def inputs():
    return deepcopy(BASE_INPUT)


def test_visit_profile_reference(inputs):
    payload = execute(inputs)
    assert value_at(payload, "family_interests.space") == 4
    assert value_at(payload, "visitors") == 2


def test_duplicate_interaction_is_invariant_under_event_order(inputs):
    amendment = {
        "visits": [
            {"member": "child", "topic": "space", "weight": 4},
            {"member": "child", "topic": "space", "weight": 2},
        ]
    }
    inputs.update(amendment)
    payload = execute(inputs)
    assert value_at(payload, "family_interests") == {"space": 4}
    assert value_at(payload, "visitors") == 1


def test_receipt_covers_only_relevant_fields(inputs):
    first = inspect(inputs)
    unrelated = {**inputs, "unused_field_from_other_stage": [8, 3, 1]}
    second = inspect(unrelated)
    assert first == second
    assert first["data"] == execute(inputs)
    assert len(first["input_sha256"]) == 64
    assert len(first["output_sha256"]) == 64
    assert first["stage"] == "visit_profile"


def test_schema_identifies_missing_inputs(inputs):
    del inputs["visits"]
    with pytest.raises(StageInputError) as problem:
        inspect(inputs)
    assert problem.value.fields[0]["field"] == "visits"
    assert "visits" in schema()["required"]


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
