"""Web Push subscription and notification payload models."""

from __future__ import annotations

import ipaddress
import urllib.parse

from pydantic import BaseModel, Field, field_validator


def _validate_push_endpoint(value: str) -> str:
    cleaned = value.strip()
    parsed = urllib.parse.urlparse(cleaned)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError("Push subscription endpoint must be a valid https:// URL.")
    host = parsed.hostname.lower().rstrip(".")
    if host in ("localhost", "ip6-localhost") or host.endswith((".local", ".internal")):
        raise ValueError("Push subscription endpoint cannot target local/internal hosts.")
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        return cleaned
    if (
        ip.is_private
        or ip.is_loopback
        or ip.is_link_local
        or ip.is_multicast
        or ip.is_reserved
        or ip.is_unspecified
    ):
        raise ValueError("Push subscription endpoint cannot target private or loopback IPs.")
    return cleaned


class PushKeys(BaseModel):
    p256dh: str = Field(..., min_length=10)
    auth: str = Field(..., min_length=6)


class PushSubscriptionRequest(BaseModel):
    endpoint: str = Field(..., min_length=10, max_length=2048)
    keys: PushKeys

    @field_validator("endpoint")
    @classmethod
    def check_endpoint(cls, value: str) -> str:
        return _validate_push_endpoint(value)


class PushUnsubscribeRequest(BaseModel):
    endpoint: str = Field(..., min_length=10, max_length=2048)

    @field_validator("endpoint")
    @classmethod
    def check_endpoint(cls, value: str) -> str:
        return _validate_push_endpoint(value)


class PushTestRequest(BaseModel):
    title: str = Field(default="Cortex Test Notification", max_length=80)
    body: str = Field(
        default="Web Push is working! Your next morning briefing will arrive at 08:30.",
        max_length=180,
    )
    url: str = Field(default="/", max_length=200)

    @field_validator("url")
    @classmethod
    def check_url(cls, value: str) -> str:
        cleaned = value.strip()
        if cleaned.startswith("/") and not cleaned.startswith("//"):
            return cleaned
        parsed = urllib.parse.urlparse(cleaned)
        if parsed.scheme == "https" and parsed.netloc:
            return cleaned
        raise ValueError("Notification URL must be a relative path starting with '/' or an https:// URL.")
