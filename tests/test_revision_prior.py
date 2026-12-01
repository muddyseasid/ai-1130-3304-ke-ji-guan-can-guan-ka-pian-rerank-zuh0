import pytest
from gallery_path.engagement_prior.service import execute, inspect
from gallery_path.engagement_prior.contracts import StageInputError

from conftest import value_at


BASE_CARD = {
    "close": 90,
    "floor": 1,
    "group": "interactive",
    "id": "Orbit",
    "open": 0,
    "queue": 5,
    "rate": 0.7,
    "topic": "space",
}


def _input(card):
    return {
        "admitted_cards": [card],
        "family_interests": {"space": 4.0},
        "starting_floor": 1,
        "prior_strength": 1.5,
    }


def test_legacy_interactions_are_quarantined_for_a_revised_exhibit():
    # 改版卡：40 条旧互动只能留在 legacy_observations，当版仅 2 条样本。
    revised = {
        **BASE_CARD,
        "revision": 2,
        "observations": 2,
        "legacy_observations": 40,
    }
    payload = execute(_input(revised))
    row = value_at(payload, "ranked_cards.0")
    expected = (2 * 0.7 + 1.5 * 0.4) / (2 + 1.5)
    assert row["support"] == 2
    assert row["legacy_observations"] == 40
    assert row["posterior"] == round(expected, 6)
    # 若错误地把 40 条旧互动当样本，后验会被抬到约 0.69。
    assert row["posterior"] < 0.6


def test_revised_exhibit_without_new_samples_falls_back_to_house_mean():
    revised = {"id": "Nova", **{k: v for k, v in BASE_CARD.items() if k != "id"},
               "revision": 3, "legacy_observations": 25}
    payload = execute(_input(revised))
    row = value_at(payload, "ranked_cards.0")
    assert row["support"] == 0
    assert row["posterior"] == 0.4
    assert row["revision"] == 3
    assert row["legacy_observations"] == 25


def test_unrevised_cards_keep_the_default_support_convention():
    payload = execute(_input(dict(BASE_CARD)))
    row = value_at(payload, "ranked_cards.0")
    assert row["revision"] == 1
    assert row["support"] == 5
    assert row["legacy_observations"] == 0


def test_explicit_zero_observations_on_a_revised_card_is_honored():
    revised = {**BASE_CARD, "revision": 2, "observations": 0,
               "legacy_observations": 12}
    payload = execute(_input(revised))
    row = value_at(payload, "ranked_cards.0")
    assert row["support"] == 0
    assert row["posterior"] == 0.4


def test_negative_legacy_samples_are_rejected():
    revised = {**BASE_CARD, "revision": 2, "legacy_observations": -1}
    with pytest.raises(StageInputError):
        inspect(_input(revised))


def test_revision_observations_report_quarantined_sample_mass():
    revised = {**BASE_CARD, "revision": 2, "observations": 3,
               "legacy_observations": 40}
    record = inspect(_input(revised))
    observations = record["observations"]
    assert observations["revised_exhibits"] == 1
    assert observations["quarantined_legacy_samples"] == 40
    assert observations["revised_without_new_samples"] == 0
