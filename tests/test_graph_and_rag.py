import pytest
from unittest.mock import patch, MagicMock
from app.rag import retrieve_places, get_places_collection
from app.schemas import Itinerary, DayPlan
from app.graph import (
    trip_graph,
    route_after_validation,
    route_after_critique,
    route_after_refine,
    TripState,
    MAX_REFINEMENT_ATTEMPTS,
)


def test_chromadb_vector_retrieval():
    # Verify collection initializes
    col = get_places_collection()
    assert col.count() > 0

    # Test semantic retrieval for Goa
    goa_places = retrieve_places(destination="Goa", query_text="historic fort and lighthouse overlooking sea", limit=5)
    assert len(goa_places) > 0
    assert all(p["destination"] == "goa" for p in goa_places)
    # Fort Aguada should be present in results
    assert any("Fort Aguada" in p["name"] for p in goa_places)

    # Test retrieval for Manali
    manali_places = retrieve_places(destination="Manali", query_text="peaceful old cafe with warm drinks", limit=5)
    assert len(manali_places) > 0
    assert all(p["destination"] == "manali" for p in manali_places)


def test_conditional_edge_routing_logic():
    # 1. Validation with issues and attempts < MAX -> refine_itinerary
    state_need_refine: TripState = {
        "itinerary": {"destination": "Goa", "num_days": 2, "days": []},
        "current_issues_to_fix": ["day 1 cost exceeds ceiling"],
        "refinement_attempts": 0,
        "current_refinement_stage": "validation",
    }
    assert route_after_validation(state_need_refine) == "refine_itinerary"

    # 2. Validation with issues but attempts >= MAX -> critique_itinerary (no infinite loop)
    state_max_attempts: TripState = {
        "itinerary": {"destination": "Goa", "num_days": 2, "days": []},
        "current_issues_to_fix": ["day 1 cost exceeds ceiling"],
        "refinement_attempts": MAX_REFINEMENT_ATTEMPTS,
        "current_refinement_stage": "validation",
    }
    assert route_after_validation(state_max_attempts) == "critique_itinerary"

    # 3. Validation with no issues -> critique_itinerary
    state_valid: TripState = {
        "itinerary": {"destination": "Goa", "num_days": 2, "days": []},
        "current_issues_to_fix": [],
        "refinement_attempts": 0,
        "current_refinement_stage": "validation",
    }
    assert route_after_validation(state_valid) == "critique_itinerary"

    # 4. Critique routing
    state_critique_issues: TripState = {
        "itinerary": {"destination": "Goa", "num_days": 2, "days": []},
        "current_issues_to_fix": ["Outdoor beach during heavy rain"],
        "refinement_attempts": 0,
        "current_refinement_stage": "critique",
    }
    assert route_after_critique(state_critique_issues) == "refine_itinerary"

    # 5. Refinement return routing
    assert route_after_refine({"current_refinement_stage": "validation"}) == "validate_itinerary"
    assert route_after_refine({"current_refinement_stage": "critique"}) == "critique_itinerary"


def test_pydantic_schema_validation_and_parsing():
    # Valid schema dump
    valid_data = {
        "destination": "Goa",
        "num_days": 1,
        "start_date": "2026-08-26",
        "end_date": "2026-08-26",
        "days": [
            {
                "day": 1,
                "date": "2026-08-26",
                "date_note": "Wed, Aug 26",
                "weather_note": "Clear Sky, 29°C",
                "activities": ["Baga Beach"],
            }
        ],
    }
    itin = Itinerary.model_validate(valid_data)
    assert itin.destination == "Goa"
    assert len(itin.days) == 1
    assert itin.days[0].activities == ["Baga Beach"]

    # Invalid schema missing required field 'days'
    with pytest.raises(Exception):
        Itinerary.model_validate({"destination": "Goa", "num_days": 1})


def test_mock_cyclic_graph_execution():
    mock_llm_plan = {
        "destination": "Goa",
        "num_days": 2,
        "start_date": "2026-08-26",
        "end_date": "2026-08-27",
        "days": [
            {
                "day": 1,
                "date": "2026-08-26",
                "date_note": "Day 1",
                "weather_note": "Clear Sky, 30°C",
                "activities": ["Baga Beach", "Fort Aguada"],
            },
            {
                "day": 2,
                "date": "2026-08-27",
                "date_note": "Day 2",
                "weather_note": "Partly Cloudy, 28°C",
                "activities": ["Casino Royale Cruise"],
            },
        ],
    }

    mock_critique_response = {"valid": True}

    with patch("app.graph._call_llm", return_value=mock_llm_plan), \
         patch("app.graph._call_critique", return_value=mock_critique_response):

        initial_state = {
            "destination": "Goa",
            "num_days": 2,
            "start_date": "2026-08-26",
            "end_date": "2026-08-27",
            "budget_tier": "medium",
            "target_daily_budget_inr": 5000,
        }

        final_state = trip_graph.invoke(initial_state)

        assert final_state.get("itinerary") is not None
        assert final_state["itinerary"]["destination"] == "Goa"
        assert len(final_state["itinerary"]["days"]) == 2
        assert final_state.get("trip_id") is not None
        assert final_state.get("error") is None
