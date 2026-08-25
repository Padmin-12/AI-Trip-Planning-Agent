"""
Deterministic validation for a generated itinerary. No LLM calls here on purpose:
these are all checks with a single correct answer (duplicate detection, day-count
matching, arithmetic against a budget ceiling), so ordinary code gives a reliable,
free, instant answer. The LLM critic (see graph.py) is reserved for judgment calls
that genuinely need reasoning -- e.g. "does this activity make sense given the
weather" -- which don't reduce to a rule.
"""
from typing import Dict, List, Any, Optional

# Default per-day spend ceilings in INR per budget tier if not explicitly specified.
# Representing realistic daily activity budgets.
BUDGET_CEILINGS_INR = {
    "low": 2500,       # Budget tier: ₹1,500 - ₹2,500 / day
    "medium": 5000,    # Medium tier: ₹3,500 - ₹5,000 / day
    "high": 12000,     # Luxury tier: ₹8,000 - ₹12,000+ / day
}


def resolve_budget_ceiling(request: dict) -> int:
    """Calculates the active daily budget ceiling in INR."""
    if request.get("target_daily_budget_inr"):
        return max(int(request["target_daily_budget_inr"]), 500)

    if request.get("target_total_budget_inr") and request.get("num_days"):
        num_days = max(int(request["num_days"]), 1)
        return max(int(request["target_total_budget_inr"]) // num_days, 500)

    tier = str(request.get("budget_tier", "medium")).lower()
    return BUDGET_CEILINGS_INR.get(tier, BUDGET_CEILINGS_INR["medium"])


def validate_itinerary(itinerary: dict, request: dict, places_lookup: Dict[str, dict]) -> List[str]:
    """Returns a list of concrete, specific issues. Empty list means valid."""
    issues: List[str] = []

    req_days = request.get("num_days")
    itin_days = itinerary.get("num_days") or len(itinerary.get("days", []))

    if req_days and itin_days != req_days:
        issues.append(f"itinerary has {itin_days} days but {req_days} were requested")

    ceiling = resolve_budget_ceiling(request)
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
                f"day {day_num}: estimated cost ₹{day_cost} exceeds the budget ceiling of ₹{ceiling}/day"
            )

    return issues


def calculate_cost_breakdown(itinerary: dict, places_data: list, daily_ceiling: int) -> Dict[str, Any]:
    """Computes detailed full-trip cost breakdown (Stay + Meals + Transport + Activities)."""
    places_lookup = {p["name"]: p for p in places_data}

    breakdown = []
    total_trip_cost = 0
    total_activities_cost = 0
    total_stay_cost = 0
    total_food_cost = 0
    total_transport_cost = 0
    num_days = len(itinerary.get("days", []))

    # Realistic daily baseline allocations based on daily ceiling
    # Stay: ~45%, Meals: ~22%, Transport: ~13%, leaving ~20% for curated activities
    stay_per_day = int(daily_ceiling * 0.45)
    food_per_day = int(daily_ceiling * 0.22)
    transport_per_day = int(daily_ceiling * 0.13)

    for day in itinerary.get("days", []):
        items = []
        day_activities_cost = 0
        for activity in day.get("activities", []):
            place = places_lookup.get(activity)
            cost = place.get("estimated_cost_inr", 0) if place else 0
            duration = place.get("duration_hrs", 2) if place else 2
            indoor = place.get("indoor", False) if place else False

            items.append({
                "name": activity,
                "cost_inr": cost,
                "duration_hrs": duration,
                "indoor": indoor,
            })
            day_activities_cost += cost

        day_total = stay_per_day + food_per_day + transport_per_day + day_activities_cost
        total_trip_cost += day_total
        total_activities_cost += day_activities_cost
        total_stay_cost += stay_per_day
        total_food_cost += food_per_day
        total_transport_cost += transport_per_day

        breakdown.append({
            "day": day.get("day"),
            "date": day.get("date"),
            "date_note": day.get("date_note", ""),
            "weather_note": day.get("weather_note", ""),
            "items": items,
            "stay_cost_inr": stay_per_day,
            "food_cost_inr": food_per_day,
            "transport_cost_inr": transport_per_day,
            "activities_cost_inr": day_activities_cost,
            "total_inr": day_total,
            "budget_ceiling_inr": daily_ceiling,
            "over_budget": day_total > daily_ceiling,
            "savings_inr": max(0, daily_ceiling - day_total),
        })

    total_budget = daily_ceiling * max(num_days, 1)
    return {
        "days": breakdown,
        "total_cost_inr": total_trip_cost,
        "total_activities_cost_inr": total_activities_cost,
        "total_stay_cost_inr": total_stay_cost,
        "total_food_cost_inr": total_food_cost,
        "total_transport_cost_inr": total_transport_cost,
        "total_budget_ceiling_inr": total_budget,
        "daily_average_cost_inr": round(total_trip_cost / max(num_days, 1), 0),
        "is_within_budget": total_trip_cost <= total_budget,
        "overall_savings_inr": max(0, total_budget - total_trip_cost),
    }

