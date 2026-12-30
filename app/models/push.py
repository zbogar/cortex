"""Web Push subscription and notification payload models."""

from __future__ import annotations

from pydantic import BaseModel, Field


class PushKeys(BaseModel):
    p256dh: str = Field(..., min_length=10)
    auth: str = Field(..., min_length=6)


class PushSubscriptionRequest(BaseModel):
    endpoint: str = Field(..., min_length=10)
    keys: PushKeys


class PushUnsubscribeRequest(BaseModel):
    endpoint: str = Field(..., min_length=10)


class PushTestRequest(BaseModel):
    title: str = Field(default="Cortex Test Notification", max_length=80)
    body: str = Field(
        default="Web Push is working! Your next morning briefing will arrive at 08:30.",
        max_length=180,
    )
    url: str = Field(default="/", max_length=200)
