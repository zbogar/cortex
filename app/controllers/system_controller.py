"""MVC System & Health Controller (`/healthz`, `/api/status`)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Depends, Request

from app.core.config import Settings, get_settings
from app.core.database import CortexRepository
from app.core.security import AuthManager
from app.services.connectors import (
    CanvasUMConnector,
    EnableBankingConnector,
    GitLabUMConnector,
    ICloudCalendarConnector,
    MailSyncConnector,
)
from app.services.demo_service import DemoService


class SystemController:
    def __init__(
        self,
        *,
        auth: AuthManager,
        repo_dep: Callable[..., CortexRepository],
        demo_service: DemoService | None = None,
    ) -> None:
        self.auth = auth
        self.repo_dep = repo_dep
        self.demo_service = demo_service or DemoService()
        self.icloud = ICloudCalendarConnector()
        self.canvas = CanvasUMConnector()
        self.gitlab = GitLabUMConnector()
        self.mail = MailSyncConnector()
        self.banking = EnableBankingConnector()
        self.router = APIRouter(tags=["system"])
        self._register_routes()

    def _register_routes(self) -> None:
        self.router.add_api_route("/healthz", self.healthz, methods=["GET"])
        self.router.add_api_route(
            "/api/status",
            self.status,
            methods=["GET"],
            dependencies=[Depends(self.auth.require_auth)],
        )

    def healthz(self, settings: Settings = Depends(get_settings)) -> dict[str, str]:
        return {
            "status": "ok",
            "app": settings.app_name,
            "storage": "postgres" if settings.uses_postgres else "sqlite",
        }

    def status(
        self,
        request: Request,
        settings: Settings = Depends(get_settings),
    ) -> dict[str, Any]:
        if self.auth.get_auth_role(request, settings) == "demo":
            return self.demo_service.get_status()
        repo = self.repo_dep(settings)
        return {
            "app_name": settings.app_name,
            "timezone": settings.app_timezone,
            "storage_backend": repo.backend_type,
            "demo_mode": False,
            "vapid_configured": bool(settings.vapid_public_key and settings.vapid_private_key),
            "gemini_configured": bool(settings.gemini_api_key),
            "gemini_model": settings.gemini_model,
            "push_devices": repo.count_subscriptions(),
            "revolut_tag": self.banking.load_config().get("REVOLUT_TAG", ""),
            "connectors": {
                "icloud_calendar": self.icloud.is_configured(),
                "canvas_um": self.canvas.is_configured(),
                "gitlab_um": self.gitlab.is_configured(),
                "yahoo_mail": self.mail.is_yahoo_configured(),
                "gmail_maastricht": self.mail.is_gmail_configured(),
                "banking_eb": self.banking.is_configured(),
            },
        }
