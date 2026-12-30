"""OOP VAPID Web Push delivery service (iOS 16.4+ Safari PWA & desktop browsers)."""

from __future__ import annotations

import base64
import json
from typing import Any

from cryptography.hazmat.primitives.asymmetric import ec

from app.core.config import Settings
from app.core.database import CortexRepository


class PushService:
    """Manages VAPID key generation and Web Push broadcasting with stale endpoint cleanup."""

    @staticmethod
    def _b64url_encode(raw: bytes) -> str:
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")

    @classmethod
    def generate_vapid_keypair(cls) -> dict[str, str]:
        private_key = ec.generate_private_key(ec.SECP256R1())
        private_raw = private_key.private_numbers().private_value.to_bytes(32, byteorder="big")
        pub_nums = private_key.public_key().public_numbers()
        public_raw = (
            b"\x04"
            + pub_nums.x.to_bytes(32, byteorder="big")
            + pub_nums.y.to_bytes(32, byteorder="big")
        )
        return {
            "public_key": cls._b64url_encode(public_raw),
            "private_key": cls._b64url_encode(private_raw),
        }

    @staticmethod
    def normalize_private_key(raw_key: str) -> str:
        cleaned = (raw_key or "").strip()
        if "\\n" in cleaned and "BEGIN" in cleaned:
            cleaned = cleaned.replace("\\n", "\n")
        return cleaned

    def send_single(
        self,
        subscription: dict[str, Any],
        payload: dict[str, Any],
        *,
        vapid_private_key: str,
        vapid_subject: str,
        ttl: int = 3600,
    ) -> tuple[bool, int | None, str]:
        if not vapid_private_key:
            return False, None, "VAPID_PRIVATE_KEY is not configured."
        try:
            from pywebpush import WebPushException, webpush
        except ImportError as exc:
            return False, None, f"pywebpush is not installed: {exc}"

        sub_info = {
            "endpoint": subscription["endpoint"],
            "keys": {
                "p256dh": subscription["keys"]["p256dh"],
                "auth": subscription["keys"]["auth"],
            },
        }
        try:
            resp = webpush(
                subscription_info=sub_info,
                data=json.dumps(payload, ensure_ascii=False),
                vapid_private_key=self.normalize_private_key(vapid_private_key),
                vapid_claims={"sub": vapid_subject or "mailto:you@example.com"},
                ttl=ttl,
            )
            return True, getattr(resp, "status_code", 201), "ok"
        except WebPushException as exc:
            status_code = getattr(getattr(exc, "response", None), "status_code", None)
            return False, status_code, str(exc)
        except Exception as exc:
            return False, None, str(exc)

    def broadcast(
        self,
        repository: CortexRepository,
        settings: Settings,
        *,
        title: str,
        body: str,
        url: str = "/",
        tag: str = "cortex-briefing",
        extra_subscriptions: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        subscriptions = repository.list_subscriptions()
        seen_endpoints = {s["endpoint"] for s in subscriptions}
        for extra in extra_subscriptions or []:
            ep = extra.get("endpoint")
            if ep and ep not in seen_endpoints:
                subscriptions.append(extra)
                seen_endpoints.add(ep)

        if not subscriptions:
            return {
                "sent": 0,
                "failed": 0,
                "removed": 0,
                "total": 0,
                "errors": ["No registered push devices found."],
            }

        payload = {"title": title, "body": body, "url": url, "tag": tag}
        sent = failed = removed = 0
        errors: list[str] = []

        for sub in subscriptions:
            ok, status_code, detail = self.send_single(
                sub,
                payload,
                vapid_private_key=settings.vapid_private_key,
                vapid_subject=settings.vapid_subject,
            )
            if ok:
                sent += 1
            else:
                failed += 1
                if status_code in (404, 410) and repository.delete_subscription(sub["endpoint"]):
                    removed += 1
                errors.append(f"HTTP {status_code or '?'}: {detail[:180]}")

        return {
            "sent": sent,
            "failed": failed,
            "removed": removed,
            "total": len(subscriptions),
            "errors": errors,
        }
