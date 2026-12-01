from types import MappingProxyType

from .visit_profile import service as visit_profile
from .gallery_timings import service as gallery_timings
from .engagement_prior import service as engagement_prior
from .deck_diversify import service as deck_diversify
from .route_release import service as route_release
from .documents import read_scenario
from .receipt import seal


STAGES = MappingProxyType(
    {
        "visit_profile": visit_profile,
        "gallery_timings": gallery_timings,
        "engagement_prior": engagement_prior,
        "deck_diversify": deck_diversify,
        "route_release": route_release,
    }
)
REQUIRED_FIELDS = frozenset(
    [
        "access_floor",
        "card_limit",
        "cards",
        "prior_strength",
        "queue_limit",
        "switch_cost",
        "visit_minute",
        "visits",
    ]
)
OPTIONAL_FIELDS = frozenset(["trial_push"])
CASE_FIELDS = REQUIRED_FIELDS | OPTIONAL_FIELDS


class WorkflowError(ValueError):
    def __init__(self, code: str, stage: str | None = None, fields: list | None = None):
        self.code = code
        self.stage = stage
        self.fields = fields or []
        super().__init__(code)

    def as_dict(self) -> dict:
        return {"code": self.code, "stage": self.stage, "fields": self.fields}


def known_fields() -> list[str]:
    return sorted(CASE_FIELDS)


def check_envelope(values: dict) -> None:
    issues = [
        {"field": field, "kind": "missing"}
        for field in sorted(REQUIRED_FIELDS - values.keys())
    ]
    issues.extend(
        {"field": field, "kind": "unexpected"}
        for field in sorted(values.keys() - CASE_FIELDS)
    )
    if issues:
        raise WorkflowError("INVALID_DOCUMENT", fields=issues)


def run(values: dict, *, stop_at: str | None = None) -> dict:
    check_envelope(values)
    if stop_at is not None and stop_at not in STAGES:
        raise WorkflowError("UNKNOWN_STAGE", stop_at)
    current, trail = dict(values), []
    for stage in STAGES:
        step = probe(stage, current)
        trail.append(step)
        current.update(step["data"])
        if stage == stop_at:
            break
    return seal(values, trail, trail[-1]["data"], completed=stage == "route_release")


def probe(name: str, values: dict | None) -> dict:
    module = STAGES.get(name)
    if module is None:
        raise WorkflowError("UNKNOWN_STAGE", name)
    if values is None:
        base = read_scenario("regular")
        for upstream in tuple(STAGES)[: tuple(STAGES).index(name)]:
            base.update(STAGES[upstream].execute(base))
        values = base
    try:
        return module.inspect(values)
    except ValueError as error:
        raise WorkflowError("STAGE_INPUT_REJECTED", name, getattr(error, "fields", [])) from error
