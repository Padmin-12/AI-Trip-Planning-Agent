"""
Structural validation for LLM output, and the response contract for the API.

Why Pydantic here specifically: JSON-mode from the LLM guarantees syntactically
valid JSON, not the *shape* we asked for. A model can return valid JSON that's
missing a field, has the wrong type, or nests things differently. Pydantic
catches that deterministically, in milliseconds, with zero extra LLM calls --
so it runs before the (slower, costlier) deterministic business-rule validator
and the AI critic.
"""
from typing import List, Optional
from pydantic import BaseModel, Field


class DayPlan(BaseModel):
    day: int
    date_note: str = ""
    weather_note: str = ""
    activities: List[str] = Field(default_factory=list)


class Itinerary(BaseModel):
    destination: str
    num_days: int
    days: List[DayPlan]


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    success: bool = False
    error: ErrorDetail


# Standard error codes used across the API -- keeps client-side error handling
# based on a stable code, not on parsing a free-text message.
ERROR_UNKNOWN_DESTINATION = "UNKNOWN_DESTINATION"
ERROR_INVALID_REQUEST = "INVALID_REQUEST"
ERROR_LLM_GENERATION_FAILED = "LLM_GENERATION_FAILED"
ERROR_TRIP_NOT_FOUND = "TRIP_NOT_FOUND"
