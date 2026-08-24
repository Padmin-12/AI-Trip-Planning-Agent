from dotenv import load_dotenv
load_dotenv()

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles
import os

from app.db import init_db, get_trip
from app.graph import trip_graph, replan_itinerary_with_delta
from app.schemas import (
    TripRequest,
    BudgetAdjustRequest,
    ERROR_INVALID_REQUEST,
    ERROR_TRIP_NOT_FOUND,
)
from app.validation import resolve_budget_ceiling, calculate_cost_breakdown

from contextlib import asynccontextmanager

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(title="Trip Planning Agent", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


def error_body(code: str, message: str) -> dict:
    """Standard error contract: {"success": false, "error": {"code", "message"}}."""
    return {"success": False, "error": {"code": code, "message": message}}




@app.exception_handler(HTTPException)
async def http_exception_handler(request: Request, exc: HTTPException):
    code = exc.detail.get("code") if isinstance(exc.detail, dict) else "ERROR"
    message = exc.detail.get("message") if isinstance(exc.detail, dict) else str(exc.detail)
    return JSONResponse(status_code=exc.status_code, content=error_body(code, message))


@app.post("/plan-trip")
def plan_trip(req: TripRequest):
    req_dict = req.model_dump()
    num_days = req.num_days or 3
    if num_days < 1 or num_days > 14:
        raise HTTPException(
            status_code=422,
            detail={"code": ERROR_INVALID_REQUEST, "message": "num_days must be between 1 and 14"},
        )

    initial_state = {
        "destination": req.destination,
        "num_days": num_days,
        "start_date": req.start_date,
        "end_date": req.end_date,
        "budget_tier": req.budget_tier or "medium",
        "target_daily_budget_inr": req.target_daily_budget_inr,
        "target_total_budget_inr": req.target_total_budget_inr,
    }
    final_state = trip_graph.invoke(initial_state)

    if final_state.get("itinerary") is None:
        err = final_state.get("error") or {"code": "UNKNOWN_ERROR", "message": "itinerary generation failed"}
        status = 400 if err.get("code") == "UNKNOWN_DESTINATION" else 500
        raise HTTPException(status_code=status, detail=err)

    daily_ceiling = resolve_budget_ceiling(final_state)
    places = final_state.get("places_data", [])
    cost_summary = calculate_cost_breakdown(final_state["itinerary"], places, daily_ceiling)

    return {
        "success": True,
        "trip_id": final_state.get("trip_id"),
        "itinerary": final_state["itinerary"],
        "weather_data": final_state.get("weather_data"),
        "cost_summary": cost_summary,
        "daily_budget_ceiling_inr": daily_ceiling,
        "places_data": places,
        "weather_used": final_state.get("weather_data") is not None,
        "validation_issues_found_and_fixed": final_state.get("validation_issues", []),
        "validation_issues_still_present": final_state.get("validation_issues_remaining", []),
        "critique_issues_found_and_fixed": final_state.get("critique_issues", []),
    }


@app.post("/adjust-budget")
def adjust_budget(req: BudgetAdjustRequest):
    try:
        result = replan_itinerary_with_delta(
            destination=req.destination,
            num_days=req.num_days,
            start_date=req.start_date,
            end_date=req.end_date,
            current_itinerary=req.itinerary,
            current_daily_budget_inr=req.current_daily_budget_inr,
            delta_inr=req.adjustment_delta_inr,
            weather_data=req.weather_data,
        )
        places = result["places_data"]
        new_ceiling = result["new_daily_budget_inr"]
        cost_summary = calculate_cost_breakdown(result["itinerary"], places, new_ceiling)

        return {
            "success": True,
            "itinerary": result["itinerary"],
            "cost_summary": cost_summary,
            "daily_budget_ceiling_inr": new_ceiling,
            "adjustment_delta_inr": req.adjustment_delta_inr,
            "validation_issues_still_present": result.get("validation_issues", []),
        }
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail={"code": "REPLAN_FAILED", "message": f"Budget adjustment failed: {str(e)}"},
        )


@app.get("/trips/{trip_id}")
def get_trip_by_id(trip_id: int):
    trip = get_trip(trip_id)
    if trip is None:
        raise HTTPException(
            status_code=404,
            detail={"code": ERROR_TRIP_NOT_FOUND, "message": f"No trip found with id {trip_id}"},
        )
    return {"success": True, **trip}


@app.get("/health")
def health():
    return {"status": "ok"}


_DIST_PATH = os.path.join(os.path.dirname(__file__), "..", "frontend", "dist")
_LEGACY_FRONTEND_PATH = os.path.join(os.path.dirname(__file__), "..", "frontend", "index.html")


# Serve compiled modern React frontend if dist exists, or fallback to index.html
if os.path.exists(_DIST_PATH):
    app.mount("/assets", StaticFiles(directory=os.path.join(_DIST_PATH, "assets")), name="assets")

    @app.get("/app")
    @app.get("/app/{full_path:path}")
    def serve_react_app(full_path: str = ""):
        index_file = os.path.join(_DIST_PATH, "index.html")
        return FileResponse(index_file)

    @app.get("/")
    def root():
        index_file = os.path.join(_DIST_PATH, "index.html")
        return FileResponse(index_file)
else:
    @app.get("/app")
    @app.get("/")
    def serve_frontend():
        return FileResponse(_LEGACY_FRONTEND_PATH)