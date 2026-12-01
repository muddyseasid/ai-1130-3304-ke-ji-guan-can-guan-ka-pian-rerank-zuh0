from collections.abc import Mapping
from typing import Self

from pydantic import (
    BaseModel,
    ConfigDict,
    JsonValue,
    StrictBool,
    StrictInt,
    StrictStr,
    ValidationError,
    model_validator,
)


from typing_extensions import NotRequired, TypedDict


POLICY = "为导览卡形成动线与拦截凭据，空集明确回退到现场路线图。"
STAGE = "route_release"


class TourCardsRow(TypedDict):
    floor: StrictInt
    group: StrictStr
    id: StrictStr
    trial: NotRequired[StrictBool]
    utility: float


class RouteRelease(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    tour_cards: list[TourCardsRow]
    blocked_cards: dict[str, JsonValue]
    starting_floor: StrictInt
    left_out: list[StrictStr]

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if any(not row["id"] for row in self.tour_cards):
            raise ValueError("签发卡组中有缺编号的展项")
        if set(self.left_out) & {row["id"] for row in self.tour_cards}:
            raise ValueError("候补卡不能出现在签发路线")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> RouteRelease:
    try:
        return RouteRelease.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = RouteRelease.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
