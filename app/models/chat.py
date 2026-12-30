"""Domain models for Phase 3 AI Chat, approval-gated actions, and proactive monitors."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ChatMessageRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)


class ActionResolveRequest(BaseModel):
    action_id: str = Field(..., min_length=4, max_length=80)
    approved: bool = Field(...)
