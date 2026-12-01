from .contracts import EngagementPrior
import math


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
        support = card.get("observations", 5)
        if type(support) is not int or support < 0:
            raise ValueError("negative support")
        smoothed = (support * rate + prior_strength * 0.4) / (support + prior_strength)
        score = (
            math.log1p(preference)
            + smoothed * 0.55
            - 0.045 * card["queue"]
            - 0.13 * abs(card["floor"] - starting_floor)
        )
        scored.append(
            {**card, "score": round(score, 6), "posterior": round(smoothed, 6), "support": support}
        )
    scored.sort(key=lambda card: (-card["score"], card["id"]))
    return {"ranked_cards": scored}


def review(request: EngagementPrior, output: dict) -> dict:
    if not (all(0 <= row["posterior"] <= 1 for row in output["ranked_cards"])):
        raise ValueError("engagement_prior" + " 结果无法与业务输入对账")
    result = {
        "scored_exhibits": len(output["ranked_cards"]),
        "no_direct_interactions": sum(row["support"] == 0 for row in output["ranked_cards"]),
        "strongest_affinity": max((row["score"] for row in output["ranked_cards"]), default=None),
    }
    return result
