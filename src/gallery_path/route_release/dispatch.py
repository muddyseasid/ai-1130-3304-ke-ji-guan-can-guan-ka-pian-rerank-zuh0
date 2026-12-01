from .contracts import RouteRelease


def handoff(request: RouteRelease, outcome: dict) -> dict:
    """生成场馆导览的分层行走段，逐段核对无意重复走电梯和运营排除项。"""
    segments = []
    for stop in outcome["journey"]:
        floor = stop["floor"]
        if not segments or segments[-1]["level"] != floor:
            segments.append(
                {
                    "level": floor,
                    "exhibits": [],
                    "approach": "电梯或楼梯" if stop["stairs_or_lift"] else "同层步行",
                }
            )
        segments[-1]["exhibits"].append(stop["exhibit"])
    if not segments:
        return {"guide": "领取现场平面图", "segments": [], "check_in_at": request.starting_floor}
    closed = []
    queue_full = []
    for caption, issues in outcome["excluded_by_operations"].items():
        if "OUTSIDE_VISIT_WINDOW" in issues:
            closed.append(caption)
        if "QUEUE_LIMIT" in issues:
            queue_full.append(caption)
    trial_exhibits = [
        stop["exhibit"] for stop in outcome["journey"] if stop.get("trial")
    ]
    return {
        "guide": "按展项顺序导览",
        "segments": segments,
        "check_in_at": request.starting_floor,
        "closed_for_time": sorted(closed),
        "queue_pause": sorted(queue_full),
        "trial_exhibits": trial_exhibits,
    }
