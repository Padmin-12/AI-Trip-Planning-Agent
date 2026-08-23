"""
The agent. 6 nodes, wired as:
fetch_weather -> fetch_places -> plan_itinerary -> validate_itinerary -> critique_itinerary -> save_and_respond

Why a graph and not one big function: each node has its own failure contract
(retry-then-fallback for weather, retry-then-hard-fail for the LLM step,
retry-with-feedback for both the deterministic validator and the AI critic)
and each node is independently testable.

Why two correction stages (validate_itinerary, then critique_itinerary) instead
of one: they check different things for different reasons.
  - validate_itinerary is deterministic code -- no LLM call, free, instant,
    always correct. It catches things with a single right answer: does the
    day count match, is a place repeated, does a day's real cost (computed
    from actual INR figures) exceed the requested budget tier's ceiling.
  - critique_itinerary is an LLM call -- reserved for judgment calls that
    genuinely need reasoning and don't reduce to a rule: does this specific
    activity make sense given the weather, is the day well-balanced.
Don't ask an LLM to do arithmetic a for-loop can do reliably for free, and
don't ask a for-loop to judge whether an outdoor trek is a bad idea in a
thunderstorm.

Each correction stage can trigger at most one refinement pass
(MAX_REFINEMENT_ATTEMPTS), so the graph has a hard termination guarantee --
worst case is 3 total LLM calls (plan, validate-refine, critique-refine),
never an unbounded loop.
"""
import json
import os
from typing import TypedDict, Optional

from dotenv import load_dotenv
load_dotenv()  # reads .env in the project root into os.environ -- must run before genai.Client() below

from langgraph.graph import StateGraph, END
from google import genai
from google.genai import types
from pydantic import ValidationError

from app.weather import fetch_weather_with_retry
from app.db import save_trip
from app.schemas import Itinerary, ERROR_LLM_GENERATION_FAILED, ERROR_UNKNOWN_DESTINATION
from app.validation import validate_itinerary as run_deterministic_validation

PLACES_PATH = os.path.join(os.path.dirname(__file__), "places_data.json")

with open(PLACES_PATH) as f:
    ALL_PLACES = json.load(f)

MAX_REFINEMENT_ATTEMPTS = 1  # per correction stage -- hard cap, see module docstring


class TripState(TypedDict, total=False):
    destination: str
    num_days: int
    budget_tier: str
    weather_data: Optional[dict]
    places_data: Optional[list]
    itinerary: Optional[dict]
    validation_issues: Optional[list]
    validation_issues_remaining: Optional[list]
    critique_issues: Optional[list]
    refinement_attempts: int
    error: Optional[dict]  # {"code": str, "message": str} -- never a raw exception
    trip_id: Optional[int]


# ---- Node 1: fetch_weather ----
def fetch_weather_node(state: TripState) -> TripState:
    weather = fetch_weather_with_retry(state["destination"], state["num_days"])
    # Soft fail by design: no weather is not a reason to kill the trip.
    return {**state, "weather_data": weather}


# ---- Node 2: fetch_places ----
def fetch_places_node(state: TripState) -> TripState:
    key = state["destination"].strip().lower()
    places = ALL_PLACES.get(key)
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


# ---- Node 3: plan_itinerary (the actual LLM call) ----
# Uses Gemini's free tier via Google AI Studio -- no card, no cost.
# Get a key at https://aistudio.google.com/apikey and set GEMINI_API_KEY.
# Model names on the free tier change periodically -- if you get a 404 NOT_FOUND
# error mentioning a model name, that's Google retiring the old one; the error
# message itself tells you the current replacement to swap into _MODEL below.
_client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])

_MODEL = "gemini-3.6-flash"

_SYSTEM_PROMPT = """You are a trip itinerary planner. You will be given a destination,
number of days, budget tier, a weather forecast (may be null), and a list of candidate
places, each with estimated_cost_inr, duration_hrs, and indoor (true/false).

Return JSON matching exactly this shape:
{
  "destination": string,
  "num_days": integer,
  "days": [
    {"day": integer, "date_note": string, "weather_note": string, "activities": [string, ...]}
  ]
}

Rules:
- Distribute places across days so no day is empty and no place is repeated.
- Respect budget_tier: keep each day's total estimated_cost_inr appropriate for the tier
  (low tier should stay modest, high tier can include expensive places freely).
- If weather_data shows rain or storms on a day, strongly prefer indoor: true places that day.
- Use the exact place names as given -- do not invent places not in the provided list.
"""


def _extract_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
    return json.loads(text)


def _call_llm(state: TripState, strict: bool = False) -> dict:
    user_payload = {
        "destination": state["destination"],
        "num_days": state["num_days"],
        "budget_tier": state["budget_tier"],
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
    """Calls the LLM, then structurally validates the result against the
    Itinerary Pydantic schema -- catches wrong shape (missing field, wrong
    type), not just invalid JSON syntax. Retries once, strict, on either
    failure mode before giving up."""
    for strict in (False, True):
        try:
            raw = _call_llm(state, strict=strict)
            validated = Itinerary.model_validate(raw)  # raises ValidationError on wrong shape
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


# ---- Node 4: validate_itinerary (deterministic, no LLM) ----
def validate_itinerary_node(state: TripState) -> TripState:
    if state.get("itinerary") is None:
        return state  # plan_itinerary already failed

    places_lookup = {p["name"]: p for p in state.get("places_data", [])}
    request = {"num_days": state["num_days"], "budget_tier": state["budget_tier"]}

    issues = run_deterministic_validation(state["itinerary"], request, places_lookup)
    if not issues:
        return {**state, "validation_issues": []}

    if state.get("refinement_attempts", 0) >= MAX_REFINEMENT_ATTEMPTS:
        # Hit the cap -- ship what we have with the issues disclosed, don't loop.
        return {**state, "validation_issues": issues}

    try:
        refined = _call_llm_with_feedback(state, issues)
        Itinerary.model_validate(refined)  # re-check shape after refinement too

        # Don't trust the refinement blindly -- an LLM fixing one flagged issue
        # is not guaranteed to fix all of them, or to avoid introducing a new
        # one. Re-run the same free, deterministic check against the refined
        # output before deciding what actually got fixed.
        remaining_issues = run_deterministic_validation(refined, request, places_lookup)

        return {
            **state,
            "itinerary": refined,
            "validation_issues": issues,           # what was originally found
            "validation_issues_remaining": remaining_issues,  # honestly, what's still wrong after one attempt
            "refinement_attempts": state.get("refinement_attempts", 0) + 1,
        }
    except Exception:
        # Refinement attempt failed -- ship the original, disclose the issues.
        return {**state, "validation_issues": issues, "validation_issues_remaining": issues}


def _call_llm_with_feedback(state: TripState, issues: list) -> dict:
    user_payload = {
        "destination": state["destination"],
        "num_days": state["num_days"],
        "budget_tier": state["budget_tier"],
        "weather_data": state.get("weather_data"),
        "places": state.get("places_data", []),
        "previous_attempt": state["itinerary"],
        "issues_to_fix": issues,
    }
    system = _SYSTEM_PROMPT + "\n\nA review pass found problems in your previous attempt. Fix exactly the listed issues while keeping the rest of the itinerary intact where it was already correct."
    resp = _client.models.generate_content(
        model=_MODEL,
        contents=json.dumps(user_payload),
        config=types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
        ),
    )
    return _extract_json(resp.text)


# ---- Node 5: critique_itinerary (AI reflection -- semantic checks only) ----
# Deliberately narrow scope: duplicate places and budget-ceiling math are
# already caught deterministically in validate_itinerary_node. This node is
# reserved for judgment calls a for-loop can't make.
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
        "budget_tier": state["budget_tier"],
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
    if state.get("itinerary") is None:
        return state

    try:
        critique = _call_critique(state)
    except Exception:
        return {**state, "critique_issues": ["critique step failed to run"]}

    if critique.get("valid", True):
        return {**state, "critique_issues": []}

    issues = critique.get("issues", [])
    if state.get("refinement_attempts", 0) >= MAX_REFINEMENT_ATTEMPTS:
        return {**state, "critique_issues": issues}

    try:
        refined = _call_llm_with_feedback(state, issues)
        Itinerary.model_validate(refined)
        return {
            **state,
            "itinerary": refined,
            "critique_issues": issues,
            "refinement_attempts": state.get("refinement_attempts", 0) + 1,
        }
    except Exception:
        return {**state, "critique_issues": issues}


# ---- Node 6: save_and_respond ----
def save_and_respond_node(state: TripState) -> TripState:
    if state.get("itinerary") is None:
        return state  # error already set upstream, propagates to API as clean error
    trip_id = save_trip(
        state["destination"], state["num_days"], state["budget_tier"], state["itinerary"]
    )
    return {**state, "trip_id": trip_id}


def build_graph():
    graph = StateGraph(TripState)
    graph.add_node("fetch_weather", fetch_weather_node)
    graph.add_node("fetch_places", fetch_places_node)
    graph.add_node("plan_itinerary", plan_itinerary_node)
    graph.add_node("validate_itinerary", validate_itinerary_node)
    graph.add_node("critique_itinerary", critique_itinerary_node)
    graph.add_node("save_and_respond", save_and_respond_node)

    graph.set_entry_point("fetch_weather")
    graph.add_edge("fetch_weather", "fetch_places")
    graph.add_edge("fetch_places", "plan_itinerary")
    graph.add_edge("plan_itinerary", "validate_itinerary")
    graph.add_edge("validate_itinerary", "critique_itinerary")
    graph.add_edge("critique_itinerary", "save_and_respond")
    graph.add_edge("save_and_respond", END)

    return graph.compile()


trip_graph = build_graph()