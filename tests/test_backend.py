import pytest
from datetime import date, timedelta
from app.weather import resolve_trip_dates, get_weather_desc
from app.validation import resolve_budget_ceiling, validate_itinerary, calculate_cost_breakdown


def test_resolve_trip_dates():
    # Test default fallback when no dates provided
    start, end, count = resolve_trip_dates(num_days=3)
    assert count == 3
    assert (end - start).days == 2

    # Test custom start_date and end_date
    start, end, count = resolve_trip_dates(num_days=1, start_date="2026-09-01", end_date="2026-09-05")
    assert start.isoformat() == "2026-09-01"
    assert end.isoformat() == "2026-09-05"
    assert count == 5


def test_get_weather_desc():
    desc, rainy = get_weather_desc(0)
    assert desc == "Clear Sky"
    assert not rainy

    desc, rainy = get_weather_desc(95)
    assert desc == "Thunderstorm"
    assert rainy


def test_resolve_budget_ceiling():
    # Test default medium tier
    assert resolve_budget_ceiling({"budget_tier": "medium"}) == 5000
    assert resolve_budget_ceiling({"budget_tier": "low"}) == 2500
    assert resolve_budget_ceiling({"budget_tier": "high"}) == 12000

    # Test explicit target daily budget
    assert resolve_budget_ceiling({"target_daily_budget_inr": 3500}) == 3500

    # Test total budget divided across days
    assert resolve_budget_ceiling({"target_total_budget_inr": 15000, "num_days": 3}) == 5000


def test_validation_and_cost_breakdown():
    mock_places = [
        {"name": "Baga Beach", "estimated_cost_inr": 200, "duration_hrs": 3, "indoor": False},
        {"name": "Fort Aguada", "estimated_cost_inr": 200, "duration_hrs": 2, "indoor": False},
        {"name": "Casino Royale Cruise", "estimated_cost_inr": 3000, "duration_hrs": 4, "indoor": True},
    ]
    places_lookup = {p["name"]: p for p in mock_places}

    mock_itinerary = {
        "destination": "Goa",
        "num_days": 2,
        "days": [
            {
                "day": 1,
                "date": "2026-08-25",
                "date_note": "Day 1",
                "weather_note": "Sunny",
                "activities": ["Baga Beach", "Fort Aguada"],
            },
            {
                "day": 2,
                "date": "2026-08-26",
                "date_note": "Day 2",
                "weather_note": "Rainy",
                "activities": ["Casino Royale Cruise"],
            },
        ],
    }

    # Validation against ₹2500 ceiling
    request = {"num_days": 2, "target_daily_budget_inr": 2500}
    issues = validate_itinerary(mock_itinerary, request, places_lookup)
    # Day 2 is 3000 > 2500, so it should flag an issue
    assert len(issues) == 1
    assert "exceeds the budget ceiling" in issues[0]

    # Calculate breakdown
    breakdown = calculate_cost_breakdown(mock_itinerary, mock_places, 2500)
    assert breakdown["total_cost_inr"] == 3400
    assert breakdown["total_budget_ceiling_inr"] == 5000
    assert len(breakdown["days"]) == 2
    assert breakdown["days"][0]["total_inr"] == 400
    assert breakdown["days"][0]["over_budget"] is False
    assert breakdown["days"][1]["total_inr"] == 3000
    assert breakdown["days"][1]["over_budget"] is True


def test_api_health_and_app_routes():
    from fastapi.testclient import TestClient
    from app.main import app

    client = TestClient(app)
    health_resp = client.get("/health")
    assert health_resp.status_code == 200
    assert health_resp.json() == {"status": "ok"}

    app_resp = client.get("/app")
    assert app_resp.status_code == 200

