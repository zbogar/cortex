"""MVC AI Chat & Proactive Monitor Controller (`/api/chat/*`, `/api/monitors/*`, `/api/cron/monitor`)."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.core.config import Settings, get_settings
from app.core.database import CortexRepository
from app.core.security import AuthManager
from app.models.chat import ActionResolveRequest, ChatMessageRequest
from app.services.chat_service import ChatService
from app.services.demo_service import DemoService
from app.services.monitor_service import MonitorService


class ChatController:
    def __init__(
        self,
        *,
        auth: AuthManager,
        repo_dep: Callable[..., CortexRepository],
        chat_service: ChatService,
        monitor_service: MonitorService,
        demo_service: DemoService | None = None,
    ) -> None:
        self.auth = auth
        self.repo_dep = repo_dep
        self.chat_service = chat_service
        self.monitor_service = monitor_service
        self.demo_service = demo_service or DemoService()
        self.router = APIRouter(tags=["chat-monitors"])
        self._register_routes()

    def _register_routes(self) -> None:
        self.router.add_api_route(
            "/api/chat/history",
            self.get_history,
            methods=["GET"],
            dependencies=[Depends(self.auth.require_auth)],
        )
        self.router.add_api_route(
            "/api/chat/history",
            self.clear_history,
            methods=["DELETE"],
            dependencies=[Depends(self.auth.require_auth)],
        )
        self.router.add_api_route(
            "/api/chat/message",
            self.send_message,
            methods=["POST"],
            dependencies=[Depends(self.auth.require_auth)],
        )
        self.router.add_api_route(
            "/api/chat/actions/resolve",
            self.resolve_action,
            methods=["POST"],
            dependencies=[Depends(self.auth.require_auth)],
        )
        self.router.add_api_route(
            "/api/monitors/status",
            self.monitor_status,
            methods=["GET"],
            dependencies=[Depends(self.auth.require_auth)],
        )
        self.router.add_api_route(
            "/api/monitors/run",
            self.monitor_run,
            methods=["POST"],
            dependencies=[Depends(self.auth.require_auth)],
        )
        self.router.add_api_route(
            "/api/cron/monitor",
            self.cron_monitor,
            methods=["POST"],
            dependencies=[Depends(self.auth.require_cron_or_auth)],
        )

    def get_history(
        self,
        request: Request,
        settings: Settings = Depends(get_settings),
    ) -> dict[str, Any]:
        if self.auth.get_auth_role(request, settings) == "demo":
            return self.demo_service.get_chat_history()
        repo = self.repo_dep(settings)
        return self.chat_service.get_history(repo)

    def clear_history(
        self,
        request: Request,
        settings: Settings = Depends(get_settings),
    ) -> dict[str, bool]:
        if self.auth.get_auth_role(request, settings) == "demo":
            return {"cleared": True}
        repo = self.repo_dep(settings)
        self.chat_service.clear_history(repo)
        return {"cleared": True}

    def send_message(
        self,
        payload: ChatMessageRequest,
        request: Request,
        settings: Settings = Depends(get_settings),
    ) -> dict[str, Any]:
        if self.auth.get_auth_role(request, settings) == "demo":
            return self.demo_service.send_demo_chat_message(payload.message)
        repo = self.repo_dep(settings)
        return self.chat_service.send_message(repo, settings, payload.message)

    def resolve_action(
        self,
        payload: ActionResolveRequest,
        request: Request,
        settings: Settings = Depends(get_settings),
    ) -> dict[str, Any]:
        if self.auth.get_auth_role(request, settings) == "demo":
            return self.demo_service.resolve_demo_action(payload.action_id, payload.approved)
        repo = self.repo_dep(settings)
        try:
            return self.chat_service.resolve_action(repo, payload.action_id, payload.approved)
        except KeyError as exc:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
        except (ValueError, RuntimeError) as exc:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc

    def monitor_status(
        self,
        request: Request,
        settings: Settings = Depends(get_settings),
    ) -> dict[str, Any]:
        if self.auth.get_auth_role(request, settings) == "demo":
            return self.demo_service.get_monitor_status()
        repo = self.repo_dep(settings)
        return self.monitor_service.get_status(repo)

    def monitor_run(
        self,
        request: Request,
        send_push: bool = Query(default=False),
        settings: Settings = Depends(get_settings),
    ) -> dict[str, Any]:
        if self.auth.get_auth_role(request, settings) == "demo":
            return self.demo_service.run_demo_monitor()
        repo = self.repo_dep(settings)
        return self.monitor_service.run_check(repo, settings, send_push=send_push)

    def cron_monitor(
        self,
        send_push: bool = Query(default=True),
        settings: Settings = Depends(get_settings),
    ) -> dict[str, Any]:
        repo = self.repo_dep(settings)
        return self.monitor_service.run_check(repo, settings, send_push=send_push)
