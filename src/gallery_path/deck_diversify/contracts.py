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


POLICY = "贪心重排在每次选卡时重算楼层变更成本，强制打散连续同类展项。"
STAGE = "deck_diversify"


class RankedCardsRow(TypedDict):
    close: StrictInt
    floor: StrictInt
    group: StrictStr
    id: StrictStr
    legacy_observations: NotRequired[StrictInt]
    observations: NotRequired[StrictInt]
    open: StrictInt
    posterior: float
    queue: StrictInt
    rate: float
    revision: NotRequired[StrictInt]
    score: float
    support: StrictInt
    topic: StrictStr


class TrialPushRequest(TypedDict):
    exhibit_ids: list[StrictStr]
    limit: NotRequired[StrictInt]


class DeckDiversify(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    ranked_cards: list[RankedCardsRow]
    starting_floor: StrictInt
    card_limit: StrictInt
    switch_cost: float
    trial_push: TrialPushRequest | None = None

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if any(not card["group"].strip() for card in self.ranked_cards):
            raise ValueError("重排卡不能缺少展项分组")
        if self.starting_floor < 0:
            raise ValueError("导览起点楼层无法定位")
        request = self.trial_push
        if request is not None:
            ids = request["exhibit_ids"]
            if not ids or any(not isinstance(identity, str) or not identity for identity in ids):
                raise ValueError("试推展项编号不能为空")
            if len(ids) != len(set(ids)):
                raise ValueError("试推展项编号不能重复")
            limit = request.get("limit", len(ids))
            if not isinstance(limit, int) or limit < 0 or limit > len(ids):
                raise ValueError("试推名额须介于 0 与试推展项数之间")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> DeckDiversify:
    try:
        return DeckDiversify.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = DeckDiversify.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
