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


POLICY = "将兴趣和展项互动先验分开，低支持混入馆内均值，距离与等待消耗单独入分。"
STAGE = "engagement_prior"


class AdmittedCardsRow(TypedDict):
    close: NotRequired[StrictInt]
    floor: StrictInt
    group: NotRequired[StrictStr]
    id: StrictStr
    legacy_observations: NotRequired[StrictInt]
    observations: NotRequired[StrictInt]
    open: NotRequired[StrictInt]
    queue: StrictInt
    rate: float
    revision: NotRequired[StrictInt]
    topic: StrictStr


class EngagementPrior(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    admitted_cards: list[AdmittedCardsRow]
    family_interests: dict[str, JsonValue]
    starting_floor: StrictInt
    prior_strength: float

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if any(weight > 100 for weight in self.family_interests.values()):
            raise ValueError("聚合偏好值超出馆方允许范围")
        if self.prior_strength > 100:
            raise ValueError("平滑强度超出展项样本范围")
        if any(card.get("revision", 1) < 1 for card in self.admitted_cards):
            raise ValueError("展项版次须为正整数")
        if any(card.get("legacy_observations", 0) < 0 for card in self.admitted_cards):
            raise ValueError("历史互动样本不能为负")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> EngagementPrior:
    try:
        return EngagementPrior.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = EngagementPrior.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
