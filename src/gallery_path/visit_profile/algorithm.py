from .contracts import VisitProfile
from collections import defaultdict


def calculate(request: VisitProfile) -> dict:
    visits = request.visits
    access_floor = request.access_floor
    if access_floor < 0:
        raise ValueError("invalid floor")
    preferences = {}
    for trace in visits:
        label = trace["topic"].strip().casefold()
        identity = trace["member"].strip()
        weight = trace["weight"]
        if not label or not identity or type(weight) not in (int, float) or not 0 <= weight <= 10:
            raise ValueError("preference signal")
        key = (identity, label)
        preferences[key] = max(weight, preferences.get(key, 0))
    interest = defaultdict(float)
    for (_, label), weight in sorted(preferences.items()):
        interest[label] += weight
    return {
        "family_interests": dict(interest),
        "starting_floor": access_floor,
        "visitors": len({member for member, _ in preferences}),
    }


def review(request: VisitProfile, output: dict) -> dict:
    if not (len(output["family_interests"]) <= len(request.visits)):
        raise ValueError("visit_profile" + " 结果无法与业务输入对账")
    result = {
        "household_members": output["visitors"],
        "researched_topics": len(output["family_interests"]),
        "recognized_preference_mass": sum(output["family_interests"].values()),
    }
    signals = {}
    for trace in request.visits:
        member = trace["member"].strip()
        signals.setdefault(member, set()).add(trace["topic"].strip().casefold())
    result["active_topics_by_family_member"] = {
        key: len(labels) for key, labels in sorted(signals.items())
    }
    result["household_topic_disagreement"] = (
        len({tuple(sorted(bucket)) for bucket in signals.values()}) > 1
    )
    return result
