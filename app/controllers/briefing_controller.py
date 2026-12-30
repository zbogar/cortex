"""MVC Briefing & Cron Controller (`/api/briefing/*`, `/api/cron/briefing`)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Depends, Query, Request

from app.core.config import Settings, get_settings
from app.core.database import CortexRepository
from app.core.security import AuthManager
from app.services.briefing_service import BriefingService
from app.services.demo_service import DemoService
from app.services.push_service import PushService


class BriefingController:
    def __init__(
        self,
        *,
        auth: AuthManager,
        repo_dep: Callable[..., CortexRepository],
        briefing_service: BriefingService,
        push_service: PushService,
        demo_service: DemoService | None = None,
    ) -> None:
        self.auth = auth
        self.repo_dep = repo_dep
        self.briefing_service = briefing_service
        self.push_service = push_service
        self.demo_service = demo_service or DemoService()
        self.router = APIRouter(tags=["briefing"])
        self._register_routes()

    def _register_routes(self) -> None:
        self.router.add_api_route(
            "/api/briefing",
            self.get_latest,
            methods=["GET"],
            dependencies=[Depends(self.auth.require_auth)],
        )
        self.router.add_api_route(
            "/api/briefing/refresh",
            self.refresh,
            methods=["POST"],
            dependencies=[Depends(self.auth.require_auth)],
        )
        self.router.add_api_route(
            "/api/briefing/history",
            self.history,
            methods=["GET"],
            dependencies=[Depends(self.auth.require_auth)],
        )
        self.router.add_api_route(
            "/api/cron/briefing",
            self.cron_run,
            methods=["POST"],
            dependencies=[Depends(self.auth.require_cron_or_auth)],
        )

    def get_latest(
        self,
        request: Request,
        auto_generate: bool = Query(default=False),
        settings: Settings = Depends(get_settings),
    ) -> dict[str, Any]:
        if self.auth.get_auth_role(request, settings) == "demo":
            return {"briefing": self.demo_service.get_briefing(), "has_briefing": True}
        repo = self.repo_dep(settings)
        latest = repo.get_latest_briefing()
        if latest is None and auto_generate:
            latest = self.briefing_service.generate_and_save(repo, settings)
        return {"briefing": latest, "has_briefing": latest is not None}

    def refresh(
        self,
        request: Request,
        notify: bool = Query(default=False),
        settings: Settings = Depends(get_settings),
    ) -> dict[str, Any]:
        if self.auth.get_auth_role(request, settings) == "demo":
            return {"briefing": self.demo_service.get_briefing(), "push_result": None}
        repo = self.repo_dep(settings)
        briefing = self.briefing_service.generate_and_save(repo, settings)
        push_result = None
        if notify:
            push_result = self.push_service.broadcast(
                repo,
                settings,
                title=briefing["title"],
                body=briefing["push_body"],
                url="/",
                tag="cortex-morning-briefing",
            )
        return {"briefing": briefing, "push_result": push_result}

    def history(
        self,
        request: Request,
        limit: int = Query(default=7, ge=1, le=30),
        settings: Settings = Depends(get_settings),
    ) -> dict[str, Any]:
        if self.auth.get_auth_role(request, settings) == "demo":
            return {"items": [self.demo_service.get_briefing()]}
        repo = self.repo_dep(settings)
        return {"items": repo.list_recent_briefings(limit=limit)}

    def cron_run(
        self,
        send_push: bool = Query(default=True),
        settings: Settings = Depends(get_settings),
    ) -> dict[str, Any]:
        repo = self.repo_dep(settings)
        briefing = self.briefing_service.generate_and_save(repo, settings)
        push_result = None
        if send_push:
            push_result = self.push_service.broadcast(
                repo,
                settings,
                title=briefing["title"],
                body=briefing["push_body"],
                url="/",
                tag=f"cortex-briefing-{briefing['date_key']}",
            )
        return {
            "briefing_id": briefing["id"],
            "date_key": briefing["date_key"],
            "title": briefing["title"],
            "model_used": briefing["model_used"],
            "storage_backend": repo.backend_type,
            "push_result": push_result,
        }
