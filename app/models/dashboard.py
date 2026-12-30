"""Domain models for Phase 2 Interactive Dashboard endpoints."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class CalendarEventCreateRequest(BaseModel):
    summary: str = Field(..., min_length=1, max_length=160)
    start_iso: str = Field(..., min_length=10, max_length=40)
    end_iso: str = Field(..., min_length=10, max_length=40)
    calendar_name: str = Field(default="", max_length=100)
    location: str = Field(default="", max_length=160)
    description: str = Field(default="", max_length=500)
    all_day: bool = Field(default=False)
    confirmed: bool = Field(
        default=False,
        description="Explicit user confirmation flag required for external write actions.",
    )


class PaymentQRRequest(BaseModel):
    amount: float = Field(..., gt=0, le=1000000)
    currency: Literal["EUR", "HUF", "USD", "GBP"] = Field(default="EUR")
    note: str = Field(default="", max_length=100)
    mode: Literal["revolut", "sepa"] = Field(default="revolut")
