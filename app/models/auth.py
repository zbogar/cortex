"""Authentication request/response models."""

from __future__ import annotations

from pydantic import BaseModel, Field


class LoginRequest(BaseModel):
    token: str | None = Field(default=None, max_length=256)
    pin: str | None = Field(default=None, max_length=256)

    @property
    def secret_value(self) -> str:
        return (self.token or self.pin or "").strip()
