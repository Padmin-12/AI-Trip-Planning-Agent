import json
import os
from typing import TypedDict, Optional, List, Dict, Any

from dotenv import load_dotenv
load_dotenv()  # reads .env in the project root into os.environ -- must run before genai.Client() below

from langgraph.graph import StateGraph, END
from google import genai
from google.genai import types
from pydantic import ValidationError

from app.weather import fetch_weather_with_retry
from app.rag import retrieve_places
from app.db import save_trip
from app.schemas import Itinerary, ERROR_LLM_GENERATION_FAILED, ERROR_UNKNOWN_DESTINATION
from app.validation import validate_itinerary as run_deterministic_validation, resolve_budget_ceiling

PLACES_PATH = os.path.join(os.path.dirname(__file__), "places_data.json")

with open(PLACES_PATH, "r", encoding="utf-8") as f:
    ALL_PLACES = json.load(f)

MAX_REFINEMENT_ATTEMPTS = 1  # per correction stage -- hard cap to guarantee loop termination


class TripState(TypedDict, total=False):
    destination: str
    num_days: int
    start_date: Optional[str]
    end_date: Optional[str]
    budget_tier: Optional[str]
    target_daily_budget_inr: Optional[int]
    target_total_budget_inr: Optional[int]
    weather_data: Optional[dict]
    places_data: Optional[list]
    itinerary: Optional[dict]
    validation_issues: Optional[list]
    validation_issues_remaining: Optional[list]
    critique_issues: Optional[list]
    current_refinement_stage: Optional[str]  # "validation" or "critique"
    current_issues_to_fix: Optional[list]
    refinement_attempts: int
    error: Optional[dict]  # {"code": str, "message": str}
    trip_id: Optional[int]


# ---- Node 1: fetch_weather ----
def fetch_weather_node(state: TripState) -> TripState:
    weather = fetch_weather_with_retry(
        destination=state["destination"],
        num_days=state.get("num_days", 3),
        start_date=state.get("start_date"),
        end_date=state.get("end_date"),
    )
    updates = {"weather_data": weather}
    if weather and "num_days" in weather:
        updates["num_days"] = weather["num_days"]
        updates["start_date"] = weather.get("start_date")
        updates["end_date"] = weather.get("end_date")
    return {**state, **updates}


# ---- Node 2: fetch_places (ChromaDB RAG Layer) ----
def fetch_places_node(state: TripState) -> TripState:
    dest = state["destination"].strip()
    query_context = "popular attractions, cultural sightseeing, outdoor adventures, scenic highlights, indoor cafes"
    if state.get("weather_data") and any(d.get("is_rainy") for d in state["weather_data"].get("days", [])):
        query_context += ", indoor museums, sheltered entertainment"

    places = retrieve_places(destination=dest, query_text=query_context, limit=10)
    if not places:
        return {
            **state,
            "places_data": [],
            "error": {
                "code": ERROR_UNKNOWN_DESTINATION,
                "message": f"No place data available for '{state['destination']}'. Supported: {', '.join(ALL_PLACES.keys())}.",
            },
        }
    return {**state, "places_data": places}


# ---- Node 3: plan_itinerary (Initial LLM Pass) ----
_client = genai.Client(api_key=os.environ.get("GEMINI_API_KEY", ""))

_MODEL = "gemini-3.6-flash"

_SYSTEM_PROMPT = """You are an expert trip itinerary planner. You will be given a destination,
number of days, start/end dates, daily budget ceiling in INR, weather forecast data, and a list of candidate
places, each with estimated_cost_inr, duration_hrs, and indoor (true/false).

Return JSON matching exactly this shape:
{
  "destination": string,
  "num_days": integer,
  "start_date": string,
  "end_date": string,
  "days": [
    {
      "day": integer,
      "date": string,
      "date_note": string,
      "weather_note": string,
      "activities": [string, ...]
    }
  ]
}

Rules:
- Pacing & Density: For each day, select 2 to 3 well-paced, complementary activities (e.g., Morning exploration, Afternoon museum/culture/lunch, Evening dining/sunset). Total active duration per day should be roughly 4 to 7 hours.
- Distribute candidate places across days so no day is empty, and avoid repeating the exact same activity across different days unless specifically intended.
- Budget Compliance: The sum of estimated_cost_inr for all activities in any given day MUST be <= the daily budget ceiling.
- Strict Weather Safety: If weather_data for a day indicates rain, thunderstorms, or adverse weather (is_rainy: true, precipitation >= 50%, or rain in weather_note), YOU MUST ONLY SCHEDULE indoor: true places for that entire day. Never schedule outdoor activities (beaches, forts, water rafting, open treks) on a rainy day when indoor alternatives exist.
- Use the exact place names as given in the candidate list -- do not invent or hallucinate places not in the provided list.
- For each day, include the exact calendar "date" (YYYY-MM-DD), a readable "date_note" (e.g. "Fri, Oct 30"), and a clear "weather_note".
"""


def _extract_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
    return json.loads(text)


def _call_llm(state: TripState, strict: bool = False) -> dict:
    daily_ceiling = resolve_budget_ceiling(state)
    user_payload = {
        "destination": state["destination"],
        "num_days": state.get("num_days", 3),
        "start_date": state.get("start_date"),
        "end_date": state.get("end_date"),
        "daily_budget_ceiling_inr": daily_ceiling,
        "weather_data": state.get("weather_data"),
        "places": state.get("places_data", []),
    }
    system = _SYSTEM_PROMPT
    if strict:
        system += "\n\nSTRICT MODE: Your previous response failed to parse as valid JSON matching the required shape. Return ONLY the raw JSON object, starting with { and ending with }. Nothing else."

    resp = _client.models.generate_content(
        model=_MODEL,
        contents=json.dumps(user_payload),
        config=types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
        ),
    )
    return _extract_json(resp.text)


def plan_itinerary_node(state: TripState) -> TripState:
    if state.get("error"):
        return state

    last_err = None
    for strict in (False, True):
        try:
            raw = _call_llm(state, strict=strict)
            validated = Itinerary.model_validate(raw)
            return {**state, "itinerary": validated.model_dump()}
        except (json.JSONDecodeError, ValidationError, Exception) as err:
            last_err = err
            continue

    return {
        **state,
        "itinerary": None,
        "error": {
            "code": ERROR_LLM_GENERATION_FAILED,
            "message": f"Model failed to produce a valid itinerary after retry: {last_err}",
        },
    }


# ---- Node 4: validate_itinerary (Deterministic Arithmetic & Duplicate Check) ----
def validate_itinerary_node(state: TripState) -> TripState:
    if state.get("itinerary") is None or state.get("error") is not None:
        return state

    places_lookup = {p["name"]: p for p in state.get("places_data", [])}
    issues = run_deterministic_validation(state["itinerary"], state, places_lookup)

    if not issues:
        return {
            **state,
            "validation_issues": [],
            "validation_issues_remaining": [],
            "current_refinement_stage": "validation",
            "current_issues_to_fix": [],
        }

    is_post_refinement = state.get("refinement_attempts", 0) > 0
    return {
        **state,
        "validation_issues": state.get("validation_issues") or issues,
        "validation_issues_remaining": issues if is_post_refinement else [],
        "current_refinement_stage": "validation",
        "current_issues_to_fix": issues,
    }


# ---- Node 5: refine_itinerary (Targeted Reflection Pass) ----
def _call_llm_with_feedback(state: TripState, issues: list) -> dict:
    daily_ceiling = resolve_budget_ceiling(state)
    user_payload = {
        "destination": state["destination"],
        "num_days": state.get("num_days", 3),
        "start_date": state.get("start_date"),
        "end_date": state.get("end_date"),
        "daily_budget_ceiling_inr": daily_ceiling,
        "weather_data": state.get("weather_data"),
        "places": state.get("places_data", []),
        "previous_attempt": state["itinerary"],
        "issues_to_fix": issues,
    }
    system = _SYSTEM_PROMPT + "\n\nCRITICAL REVIEW FEEDBACK: A QA review detected issues in your previous attempt. You MUST resolve all listed issues (e.g. replacing outdoor activities on rainy days with indoor candidates, fixing budget overages, ensuring balanced 2-3 activities per day) while preserving the valid parts."
    resp = _client.models.generate_content(
        model=_MODEL,
        contents=json.dumps(user_payload),
        config=types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
        ),
    )
    return _extract_json(resp.text)



def refine_itinerary_node(state: TripState) -> TripState:
    issues = state.get("current_issues_to_fix") or []
    if not issues:
        return state

    try:
        refined = _call_llm_with_feedback(state, issues)
        validated = Itinerary.model_validate(refined)
        return {
            **state,
            "itinerary": validated.model_dump(),
            "refinement_attempts": state.get("refinement_attempts", 0) + 1,
        }
    except Exception:
        return {
            **state,
            "refinement_attempts": state.get("refinement_attempts", 0) + 1,
        }


# ---- Node 6: critique_itinerary (AI Semantic Reflection) ----
_CRITIQUE_SYSTEM_PROMPT = """You are a QA reviewer for a trip itinerary. Deterministic
checks (duplicate places, budget math, day count) have already run and passed --
do not re-check those. Only flag genuine judgment-call problems:

- An outdoor activity scheduled on a day with heavy rain, storms, or extreme weather
  when an indoor alternative was available in the provided places list.
- A day that is clearly unbalanced (e.g. one place for 1 hour vs another day packed
  with 10+ hours of activities), given each place's duration_hrs.
- A day's activities that don't make sense together (e.g. contradictory pacing).

Return ONLY JSON: {"valid": true} if there are no real problems, or
{"valid": false, "issues": ["specific issue 1", ...]} if there are.
Do not invent nitpicks. If nothing genuinely violates the above, return valid: true.
"""


def _call_critique(state: TripState) -> dict:
    payload = {
        "destination": state["destination"],
        "budget_tier": state.get("budget_tier"),
        "weather_data": state.get("weather_data"),
        "places_available": state.get("places_data", []),
        "generated_itinerary": state["itinerary"],
    }
    resp = _client.models.generate_content(
        model=_MODEL,
        contents=json.dumps(payload),
        config=types.GenerateContentConfig(
            system_instruction=_CRITIQUE_SYSTEM_PROMPT,
            response_mime_type="application/json",
        ),
    )
    return _extract_json(resp.text)


def critique_itinerary_node(state: TripState) -> TripState:
    if state.get("itinerary") is None or state.get("error") is not None:
        return state

    try:
        critique = _call_critique(state)
    except Exception:
        return {
            **state,
            "critique_issues": ["critique step failed to run"],
            "current_refinement_stage": "critique",
            "current_issues_to_fix": [],
        }

    if critique.get("valid", True):
        return {
            **state,
            "critique_issues": [],
            "current_refinement_stage": "critique",
            "current_issues_to_fix": [],
        }

    issues = critique.get("issues", [])
    return {
        **state,
        "critique_issues": issues,
        "current_refinement_stage": "critique",
        "current_issues_to_fix": issues,
    }


# ---- Node 7: save_and_respond ----
def save_and_respond_node(state: TripState) -> TripState:
    if state.get("itinerary") is None:
        return state
    trip_id = save_trip(
        state["destination"], state["num_days"], str(state.get("budget_tier", "medium")), state["itinerary"]
    )
    return {**state, "trip_id": trip_id}


# ---- Conditional Routing Functions ----
def route_after_validation(state: TripState) -> str:
    if state.get("error") is not None or state.get("itinerary") is None:
        return "save_and_respond"

    issues = state.get("current_issues_to_fix", [])
    attempts = state.get("refinement_attempts", 0)

    if issues and attempts < MAX_REFINEMENT_ATTEMPTS:
        return "refine_itinerary"
    return "critique_itinerary"


def route_after_critique(state: TripState) -> str:
    if state.get("error") is not None or state.get("itinerary") is None:
        return "save_and_respond"

    issues = state.get("current_issues_to_fix", [])
    attempts = state.get("refinement_attempts", 0)

    if issues and attempts < MAX_REFINEMENT_ATTEMPTS:
        return "refine_itinerary"
    return "save_and_respond"


def route_after_refine(state: TripState) -> str:
    stage = state.get("current_refinement_stage")
    if stage == "validation":
        return "validate_itinerary"
    elif stage == "critique":
        return "critique_itinerary"
    return "save_and_respond"


def build_graph():
    graph = StateGraph(TripState)
    graph.add_node("fetch_weather", fetch_weather_node)
    graph.add_node("fetch_places", fetch_places_node)
    graph.add_node("plan_itinerary", plan_itinerary_node)
    graph.add_node("validate_itinerary", validate_itinerary_node)
    graph.add_node("refine_itinerary", refine_itinerary_node)
    graph.add_node("critique_itinerary", critique_itinerary_node)
    graph.add_node("save_and_respond", save_and_respond_node)

    graph.set_entry_point("fetch_weather")
    graph.add_edge("fetch_weather", "fetch_places")
    graph.add_edge("fetch_places", "plan_itinerary")
    graph.add_edge("plan_itinerary", "validate_itinerary")

    # Conditional cyclic edge from validation
    graph.add_conditional_edges(
        "validate_itinerary",
        route_after_validation,
        {
            "refine_itinerary": "refine_itinerary",
            "critique_itinerary": "critique_itinerary",
            "save_and_respond": "save_and_respond",
        }
    )

    # Conditional cyclic edge from critique
    graph.add_conditional_edges(
        "critique_itinerary",
        route_after_critique,
        {
            "refine_itinerary": "refine_itinerary",
            "save_and_respond": "save_and_respond",
        }
    )

    # Cyclic return edge from refine_itinerary
    graph.add_conditional_edges(
        "refine_itinerary",
        route_after_refine,
        {
            "validate_itinerary": "validate_itinerary",
            "critique_itinerary": "critique_itinerary",
            "save_and_respond": "save_and_respond",
        }
    )

    graph.add_edge("save_and_respond", END)

    return graph.compile()


trip_graph = build_graph()


def replan_itinerary_with_delta(
    destination: str,
    num_days: int,
    start_date: Optional[str],
    end_date: Optional[str],
    current_itinerary: dict,
    current_daily_budget_inr: int,
    delta_inr: int,
    weather_data: Optional[dict] = None,
) -> Dict[str, Any]:
    """Agentic re-planning loop triggered when the user adjusts their budget (+/- ₹X)."""
    dest = destination.strip()
    places = retrieve_places(destination=dest, limit=10)
    places_lookup = {p["name"]: p for p in places}

    new_daily_ceiling = max(current_daily_budget_inr + delta_inr, 500)

    replan_prompt = f"""You are adjusting an existing travel itinerary based on a user's budget change.
Original daily budget: ₹{current_daily_budget_inr}
Adjustment: {'+' if delta_inr > 0 else ''}₹{delta_inr}
New target daily budget ceiling: ₹{new_daily_ceiling}

Candidate Places available (from Vector Knowledge Base):
{json.dumps(places, indent=2)}

Previous Itinerary:
{json.dumps(current_itinerary, indent=2)}

Weather info:
{json.dumps(weather_data, indent=2) if weather_data else "null"}

Task:
- Modify the activity choices across each day so the total cost of each day stays within ₹{new_daily_ceiling}.
- If the budget increased (+₹{delta_inr}), swap in richer, premium, or more engaging activities where possible.
- If the budget decreased (-₹{abs(delta_inr)}), swap in budget-friendly or free alternatives.
- Preserve unchanged days or good pairings if they already fit the new budget.
- Return ONLY valid JSON matching the exact Itinerary schema.
"""

    resp = _client.models.generate_content(
        model=_MODEL,
        contents=replan_prompt,
        config=types.GenerateContentConfig(
            system_instruction=_SYSTEM_PROMPT,
            response_mime_type="application/json",
        ),
    )
    raw = _extract_json(resp.text)
    validated = Itinerary.model_validate(raw)

    validation_state = {
        "num_days": num_days,
        "target_daily_budget_inr": new_daily_ceiling,
    }
    issues = run_deterministic_validation(validated.model_dump(), validation_state, places_lookup)

    return {
        "itinerary": validated.model_dump(),
        "new_daily_budget_inr": new_daily_ceiling,
        "delta_inr": delta_inr,
        "validation_issues": issues,
        "places_data": places,
    }