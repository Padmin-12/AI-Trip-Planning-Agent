from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from pydantic import BaseModel
import os

from app.db import init_db, get_trip
from app.graph import trip_graph
from app.schemas import ERROR_INVALID_REQUEST, ERROR_TRIP_NOT_FOUND
from app.validation import BUDGET_CEILING_INR

app = FastAPI(title="Trip Planning Agent")

# Dev-only: allows the standalone frontend (opened as a local file, or served
# from a different port/domain) to call this API. Tighten allow_origins to
# your real frontend URL before/if this ever needs to be production-hardened.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class TripRequest(BaseModel):
    destination: str
    num_days: int
    budget_tier: str  # "low", "medium", "high"


def error_body(code: str, message: str) -> dict:
    """Standard error contract: {"success": false, "error": {"code", "message"}}.
    Never expose a raw exception or traceback to the client."""
    return {"success": False, "error": {"code": code, "message": message}}


def build_cost_breakdown(itinerary: dict, places_data: list, budget_tier: str) -> list:
    """Attaches the real estimated_cost_inr to each activity and totals each
    day, so the frontend can show actual numbers next to each place instead
    of the person only seeing a lump-sum figure in a correction message."""
    places_lookup = {p["name"]: p for p in places_data}
    ceiling = BUDGET_CEILING_INR.get(budget_tier, BUDGET_CEILING_INR["medium"])

    breakdown = []
    for day in itinerary.get("days", []):
        items = []
        total = 0
        for activity in day.get("activities", []):
            place = places_lookup.get(activity)
            cost = place.get("estimated_cost_inr", 0) if place else 0
            items.append({"name": activity, "cost_inr": cost})
            total += cost
        breakdown.append({
            "day": day.get("day"),
            "items": items,
            "total_inr": total,
            "budget_ceiling_inr": ceiling,
            "over_budget": total > ceiling,
        })
    return breakdown


@app.on_event("startup")
def on_startup():
    init_db()


@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    # Normalizes every HTTPException (422, 404, 500, ...) into the same
    # structured shape instead of FastAPI's default {"detail": "..."}.
    code = exc.detail.get("code") if isinstance(exc.detail, dict) else "ERROR"
    message = exc.detail.get("message") if isinstance(exc.detail, dict) else str(exc.detail)
    return JSONResponse(status_code=exc.status_code, content=error_body(code, message))


@app.post("/plan-trip")
def plan_trip(req: TripRequest):
    if req.budget_tier not in ("low", "medium", "high"):
        raise HTTPException(
            status_code=422,
            detail={"code": ERROR_INVALID_REQUEST, "message": "budget_tier must be low, medium, or high"},
        )
    if req.num_days < 1 or req.num_days > 14:
        raise HTTPException(
            status_code=422,
            detail={"code": ERROR_INVALID_REQUEST, "message": "num_days must be between 1 and 14"},
        )

    initial_state = {
        "destination": req.destination,
        "num_days": req.num_days,
        "budget_tier": req.budget_tier,
    }
    final_state = trip_graph.invoke(initial_state)

    if final_state.get("itinerary") is None:
        err = final_state.get("error") or {"code": "UNKNOWN_ERROR", "message": "itinerary generation failed"}
        # Unknown-destination errors are a client mistake (400), everything else is a server-side failure (500).
        status = 400 if err["code"] == "UNKNOWN_DESTINATION" else 500
        raise HTTPException(status_code=status, detail=err)

    return {
        "success": True,
        "trip_id": final_state.get("trip_id"),
        "itinerary": final_state["itinerary"],
        "cost_breakdown": build_cost_breakdown(
            final_state["itinerary"], final_state.get("places_data", []), req.budget_tier
        ),
        "weather_used": final_state.get("weather_data") is not None,
        "validation_issues_found_and_fixed": final_state.get("validation_issues", []),
        "validation_issues_still_present": final_state.get("validation_issues_remaining", []),
        "critique_issues_found_and_fixed": final_state.get("critique_issues", []),
    }


@app.get("/trips/{trip_id}")
def get_trip_by_id(trip_id: int):
    trip = get_trip(trip_id)
    if trip is None:
        raise HTTPException(
            status_code=404,
            detail={"code": ERROR_TRIP_NOT_FOUND, "message": f"No trip found with id {trip_id}"},
        )
    return {"success": True, **trip}


@app.get("/")
def health():
    return {"status": "ok"}


# Serves the demo UI at /app so the frontend is reachable from the live URL
# itself, not just by opening the HTML file locally. Kept separate from "/"
# on purpose -- "/" stays a plain health check, already relied on by
# Render's own uptime monitoring and by earlier testing.
_FRONTEND_PATH = os.path.join(os.path.dirname(__file__), "..", "frontend", "index.html")


@app.get("/app")
def serve_frontend():
    return FileResponse(_FRONTEND_PATH)