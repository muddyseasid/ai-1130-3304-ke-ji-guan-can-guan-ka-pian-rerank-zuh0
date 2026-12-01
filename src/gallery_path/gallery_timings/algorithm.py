from .contracts import GalleryTimings


def calculate(request: GalleryTimings) -> dict:
    cards = request.cards
    visit_minute = request.visit_minute
    queue_limit = request.queue_limit
    if visit_minute < 0 or queue_limit < 0:
        raise ValueError("invalid visit window")
    ready = []
    blocked = {}
    seen = set()
    for card in sorted(cards, key=lambda row: row["id"]):
        if card["id"] in seen:
            raise ValueError("duplicate exhibit")
        seen.add(card["id"])
        opens, closes = card["open"], card["close"]
        wait = card["queue"]
        if min(opens, wait, card["floor"]) < 0 or closes <= opens:
            raise ValueError("invalid schedule")
        exclusions = []
        if not opens <= visit_minute < closes:
            exclusions.append("OUTSIDE_VISIT_WINDOW")
        if wait > queue_limit:
            exclusions.append("QUEUE_LIMIT")
        if exclusions:
            blocked[card["id"]] = exclusions
        else:
            ready.append(card)
    return {"admitted_cards": ready, "blocked_cards": blocked}


def review(request: GalleryTimings, output: dict) -> dict:
    if not (len(request.cards) == len(output["admitted_cards"]) + len(output["blocked_cards"])):
        raise ValueError("gallery_timings" + " 结果无法与业务输入对账")
    result = {
        "exhibits_open": len(output["admitted_cards"]),
        "queue_limit_blocks": sum(
            "QUEUE_LIMIT" in flags for flags in output["blocked_cards"].values()
        ),
        "outside_time_blocks": sum(
            "OUTSIDE_VISIT_WINDOW" in flags for flags in output["blocked_cards"].values()
        ),
    }
    return result
