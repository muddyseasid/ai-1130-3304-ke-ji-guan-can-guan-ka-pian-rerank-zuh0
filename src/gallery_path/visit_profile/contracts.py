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


POLICY = "同一成员的同主题重复信号取最大权重后按全家合并，消除重复埋点偏差。"
STAGE = "visit_profile"


class VisitsRow(TypedDict):
    member: StrictStr
    topic: StrictStr
    weight: StrictInt


class VisitProfile(BaseModel):
    model_config = ConfigDict(extra="ignore", strict=True, allow_inf_nan=False)

    visits: list[VisitsRow]
    access_floor: StrictInt

    @model_validator(mode="after")
    def check_business_contract(self) -> Self:
        if len(self.visits) > 250:
            raise ValueError("家庭偏好单超出最大信号范围")
        if self.access_floor > 50:
            raise ValueError("馆内楼层超出导览范围")
        return self


class StageInputError(ValueError):
    def __init__(self, fields: list[dict[str, str]]):
        self.stage = STAGE
        self.fields = fields
        super().__init__(f"{STAGE} 输入无效：" + "、".join(field["field"] for field in fields))


def decode(values: Mapping) -> VisitProfile:
    try:
        return VisitProfile.model_validate(values)
    except ValidationError as error:
        issues = []
        for failure in error.errors(include_input=False, include_context=False, include_url=False):
            key = ".".join(str(piece) for piece in failure["loc"])
            issues.append({"field": key, "kind": failure["type"]})
        raise StageInputError(issues) from error


def inventory() -> dict:
    model = VisitProfile.model_json_schema()
    return dict(
        stage=STAGE,
        policy=POLICY,
        fields=model["properties"],
        required=model["required"],
        definitions=model.get("$defs", {}),
    )
