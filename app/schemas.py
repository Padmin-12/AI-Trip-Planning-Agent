"""
Structural validation for LLM output, and the response contract for the API.

Why Pydantic here specifically: JSON-mode from the LLM guarantees syntactically
valid JSON, not the *shape* we asked for. A model can return valid JSON that's
missing a field, has the wrong type, or nests things differently. Pydantic
catches that deterministically, in milliseconds, with zero extra LLM calls --
so it runs before the (slower, costlier) deterministic business-rule validator
and the AI critic.
"""
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field


class DayPlan(BaseModel):
    day: int
    date: Optional[str] = None
    date_note: str = ""
    weather_note: str = ""
    activities: List[str] = Field(default_factory=list)


class Itinerary(BaseModel):
    destination: str
    num_days: int
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    days: List[DayPlan]
    total_estimated_cost_inr: Optional[int] = None


class TripRequest(BaseModel):
    destination: str
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    num_days: Optional[int] = 3
    budget_tier: Optional[str] = "medium"  # "low", "medium", "high", "custom"
    target_daily_budget_inr: Optional[int] = None
    target_total_budget_inr: Optional[int] = None


class BudgetAdjustRequest(BaseModel):
    destination: str
    num_days: int
    start_date: Optional[str] = None
    end_date: Optional[str] = None
    itinerary: dict
    current_daily_budget_inr: int
    adjustment_delta_inr: int  # e.g. +500, +1000, -500, -1000
    weather_data: Optional[Dict[str, Any]] = None


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    success: bool = False
    error: ErrorDetail


# Standard error codes used across the API
ERROR_UNKNOWN_DESTINATION = "UNKNOWN_DESTINATION"
ERROR_INVALID_REQUEST = "INVALID_REQUEST"
ERROR_LLM_GENERATION_FAILED = "LLM_GENERATION_FAILED"
ERROR_TRIP_NOT_FOUND = "TRIP_NOT_FOUND"

