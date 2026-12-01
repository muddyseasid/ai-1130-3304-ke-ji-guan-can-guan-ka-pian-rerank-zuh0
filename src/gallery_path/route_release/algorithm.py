from .contracts import RouteRelease

from .dispatch import handoff


def calculate(request: RouteRelease) -> dict:
    tour_cards = request.tour_cards
    blocked_cards = request.blocked_cards
    starting_floor = request.starting_floor
    left_out = request.left_out
    journey = []
    stop_ids = set()
    last_floor = starting_floor
    for rank, item in enumerate(tour_cards, 1):
        if item["id"] in stop_ids or item["id"] in blocked_cards:
            raise ValueError("ineligible route card")
        stop_ids.add(item["id"])
        levels = abs(item["floor"] - last_floor)
        stop = {
            "position": rank,
            "exhibit": item["id"],
            "floor": item["floor"],
            "stairs_or_lift": levels,
            "utility": item["utility"],
        }
        if item.get("trial"):
            stop["trial"] = True
        journey.append(stop)
        last_floor = item["floor"]
    outcome = {
        "decision": "PUBLISH_DECK" if journey else "SHOW_FLOOR_MAP",
        "journey": journey,
        "changes_of_floor": sum(stop["stairs_or_lift"] for stop in journey),
        "excluded_by_operations": blocked_cards,
        "unfilled": sorted(set(left_out)),
    }
    outcome["handoff"] = handoff(request, outcome)
    return outcome


def review(request: RouteRelease, output: dict) -> dict:
    if not (len(output["journey"]) == len(request.tour_cards)):
        raise ValueError("route_release" + " 结果无法与业务输入对账")
    result = {
        "sequence_floors": len({stop["floor"] for stop in output["journey"]}),
        "floor_transitions": output["changes_of_floor"],
        "excluded_operation_cards": len(output["excluded_by_operations"]),
        "trial_stops": sum(1 for stop in output["journey"] if stop.get("trial")),
    }
    return result
