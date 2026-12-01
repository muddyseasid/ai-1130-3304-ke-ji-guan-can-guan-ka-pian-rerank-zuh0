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


POLICY = "开放时段采用左闭右开，始终优先拦截时段与等候超限。"
STAGE = "gallery_timings"


class CardsRow(TypedDict):
    close: StrictInt
    floor: StrictInt
    group: StrictStr
    id: StrictStr
    legacy_observations: NotRequired[StrictInt]
    observations: NotRequired[StrictInt]
    open: StrictInt
    queue: StrictInt
    rate: float
    revision: NotRequired[StrictInt]
    topic: StrictStr


class GalleryTimings(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    cards: list[CardsRow]
    visit_minute: StrictInt
    queue_limit: StrictInt

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if len(self.cards) > 5_000:
            raise ValueError("请用当前馆区的展项列表")
        if any(not row["id"].strip() or not row["group"].strip() for row in self.cards):
            raise ValueError("展项须带卡号和打散分组")
        if any(row.get("revision", 1) < 1 for row in self.cards):
            raise ValueError("展项版次须为正整数")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> GalleryTimings:
    try:
        return GalleryTimings.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = GalleryTimings.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
