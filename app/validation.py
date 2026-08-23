"""
Deterministic validation for a generated itinerary. No LLM calls here on purpose:
these are all checks with a single correct answer (duplicate detection, day-count
matching, arithmetic against a budget ceiling), so ordinary code gives a reliable,
free, instant answer. The LLM critic (see graph.py) is reserved for judgment calls
that genuinely need reasoning -- e.g. "does this activity make sense given the
weather" -- which don't reduce to a rule.
"""
from typing import Dict, List

# Rough per-day spend ceiling in INR per budget tier. Deliberately simple --
# the goal is to catch a real tier violation (a "low" budget day that's
# actually expensive), not to model real trip economics precisely.
BUDGET_CEILING_INR = {
    "low": 1500,
    "medium": 3500,
    "high": 10000,
}


def validate_itinerary(itinerary: dict, request: dict, places_lookup: Dict[str, dict]) -> List[str]:
    """Returns a list of concrete, specific issues. Empty list means valid."""
    issues: List[str] = []

    if itinerary.get("num_days") != request["num_days"]:
        issues.append(
            f"itinerary has {itinerary.get('num_days')} days but {request['num_days']} were requested"
        )

    ceiling = BUDGET_CEILING_INR.get(request["budget_tier"], BUDGET_CEILING_INR["medium"])
    seen_places = set()

    for day in itinerary.get("days", []):
        day_num = day.get("day")
        day_cost = 0
        activities = day.get("activities", [])

        if not activities:
            issues.append(f"day {day_num} has no activities")

        for activity in activities:
            place = places_lookup.get(activity)
            if place is None:
                issues.append(f"day {day_num}: '{activity}' is not a known place for this destination")
                continue
            if activity in seen_places:
                issues.append(f"'{activity}' is scheduled on more than one day")
            seen_places.add(activity)
            day_cost += place.get("estimated_cost_inr", 0)

        if day_cost > ceiling:
            issues.append(
                f"day {day_num}: estimated cost \u20b9{day_cost} exceeds the "
                f"{request['budget_tier']} budget ceiling of \u20b9{ceiling}/day"
            )

    return issues
