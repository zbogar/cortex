"""MVC Web Push Controller (`/api/push/*`)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.core.config import Settings, get_settings
from app.core.database import CortexRepository
from app.core.security import AuthManager
from app.models.push import PushSubscriptionRequest, PushTestRequest, PushUnsubscribeRequest
from app.services.push_service import PushService


class PushController:
    def __init__(
        self,
        *,
        auth: AuthManager,
        repo_dep: Callable[..., CortexRepository],
        push_service: PushService,
    ) -> None:
        self.auth = auth
        self.repo_dep = repo_dep
        self.push_service = push_service
        self.router = APIRouter(
            prefix="/api/push",
            tags=["push"],
            dependencies=[Depends(self.auth.require_owner)],
        )
        self._register_routes()

    def _register_routes(self) -> None:
        self.router.add_api_route("/vapid-public-key", self.vapid_public_key, methods=["GET"])
        self.router.add_api_route("/subscribe", self.subscribe, methods=["POST"])
        self.router.add_api_route("/unsubscribe", self.unsubscribe, methods=["POST"])
        self.router.add_api_route("/test", self.send_test, methods=["POST"])

    def vapid_public_key(
        self, settings: Settings = Depends(get_settings)
    ) -> dict[str, Any]:
        return {
            "public_key": settings.vapid_public_key,
            "configured": bool(settings.vapid_public_key and settings.vapid_private_key),
        }

    def subscribe(
        self,
        payload: PushSubscriptionRequest,
        request: Request,
        settings: Settings = Depends(get_settings),
    ) -> dict[str, Any]:
        repo = self.repo_dep(settings)
        saved = repo.upsert_subscription(
            endpoint=payload.endpoint,
            p256dh=payload.keys.p256dh,
            auth=payload.keys.auth,
            user_agent=request.headers.get("user-agent", ""),
        )
        return {
            "subscribed": True,
            "devices_count": repo.count_subscriptions(),
            "updated_at": saved["updated_at"],
        }

    def unsubscribe(
        self,
        payload: PushUnsubscribeRequest,
        settings: Settings = Depends(get_settings),
    ) -> dict[str, Any]:
        repo = self.repo_dep(settings)
        removed = repo.delete_subscription(payload.endpoint)
        return {"removed": removed, "devices_count": repo.count_subscriptions()}

    def send_test(
        self,
        payload: PushTestRequest = PushTestRequest(),
        settings: Settings = Depends(get_settings),
    ) -> dict[str, Any]:
        if not settings.vapid_public_key or not settings.vapid_private_key:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="VAPID keys are not configured (.env: VAPID_PUBLIC_KEY, VAPID_PRIVATE_KEY).",
            )
        repo = self.repo_dep(settings)
        return self.push_service.broadcast(
            repo,
            settings,
            title=payload.title,
            body=payload.body,
            url=payload.url,
            tag="cortex-test",
        )
