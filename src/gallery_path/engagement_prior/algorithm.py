from .contracts import EngagementPrior
import math


HOUSE_PRIOR_MEAN = 0.4
DEFAULT_SUPPORT = 5


def current_support(card) -> int:
    """展项改版后，旧版互动只作证据留存在 legacy_observations，不充作新版样本。

    未改版展项沿用“未登记样本按 5 条馆内样本处理”的旧约定；改版展项没有当版
    本互动时支持度为 0，先验整体回退到馆内均值，避免旧互动把推荐排序带偏。
    """
    revision = card.get("revision", 1)
    if revision > 1:
        # 改版卡没有“默认 5 条样本”的待遇：未登记当版互动即支持度 0。
        support = card["observations"] if "observations" in card else 0
    else:
        support = card.get("observations", DEFAULT_SUPPORT)
    if type(support) is not int or support < 0:
        raise ValueError("negative support")
    return support


def calculate(request: EngagementPrior) -> dict:
    admitted_cards = request.admitted_cards
    family_interests = request.family_interests
    starting_floor = request.starting_floor
    prior_strength = request.prior_strength
    if prior_strength <= 0:
        raise ValueError("positive prior strength required")
    scored = []
    for card in admitted_cards:
        rate = card["rate"]
        if not math.isfinite(rate) or not 0 <= rate <= 1:
            raise ValueError("invalid rate")
        preference = family_interests.get(card["topic"], 0)
        if preference < 0:
            raise ValueError("invalid affinity")
        revision = card.get("revision", 1)
        legacy = card.get("legacy_observations", 0)
        if type(legacy) is not int or legacy < 0:
            raise ValueError("negative legacy support")
        support = current_support(card)
        smoothed = (support * rate + prior_strength * HOUSE_PRIOR_MEAN) / (
            support + prior_strength
        )
        score = (
            math.log1p(preference)
            + smoothed * 0.55
            - 0.045 * card["queue"]
            - 0.13 * abs(card["floor"] - starting_floor)
        )
        scored.append(
            {
                **card,
                "score": round(score, 6),
                "posterior": round(smoothed, 6),
                "support": support,
                "revision": revision,
                "legacy_observations": legacy,
            }
        )
    scored.sort(key=lambda card: (-card["score"], card["id"]))
    return {"ranked_cards": scored}


def review(request: EngagementPrior, output: dict) -> dict:
    if not (all(0 <= row["posterior"] <= 1 for row in output["ranked_cards"])):
        raise ValueError("engagement_prior" + " 结果无法与业务输入对账")
    revised = [row for row in output["ranked_cards"] if row["revision"] > 1]
    result = {
        "scored_exhibits": len(output["ranked_cards"]),
        "no_direct_interactions": sum(row["support"] == 0 for row in output["ranked_cards"]),
        "strongest_affinity": max((row["score"] for row in output["ranked_cards"]), default=None),
        "revised_exhibits": len(revised),
        "revised_without_new_samples": sum(row["support"] == 0 for row in revised),
        "quarantined_legacy_samples": sum(row["legacy_observations"] for row in revised),
    }
    return result
