"""Cortex ASGI Application Factory (OOP MVC Bootstrap)."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.controllers import (
    AuthController,
    BriefingController,
    ChatController,
    DashboardController,
    PushController,
    SystemController,
    ViewController,
)
from app.core.config import Settings, get_settings
from app.core.database import CortexRepository
from app.core.security import AuthManager, auth_manager
from app.services.briefing_service import BriefingService
from app.services.chat_service import ChatService
from app.services.dashboard_service import DashboardService
from app.services.monitor_service import MonitorService
from app.services.push_service import PushService

VIEWS_DIR = Path(__file__).resolve().parent / "views"


class CortexApplication:
    """Assembles core dependencies, services, and MVC controllers into a FastAPI app."""

    def __init__(
        self,
        *,
        auth: AuthManager | None = None,
        briefing_service: BriefingService | None = None,
        chat_service: ChatService | None = None,
        dashboard_service: DashboardService | None = None,
        monitor_service: MonitorService | None = None,
        push_service: PushService | None = None,
        views_dir: Path = VIEWS_DIR,
    ) -> None:
        self.auth = auth or auth_manager
        self.briefing_service = briefing_service or BriefingService()
        self.chat_service = chat_service or ChatService()
        self.dashboard_service = dashboard_service or DashboardService()
        self.push_service = push_service or PushService()
        self.monitor_service = monitor_service or MonitorService(push_service=self.push_service)
        self.views_dir = views_dir

    @staticmethod
    def repository_for(settings: Settings) -> CortexRepository:
        return CortexRepository.from_config(
            db_path=settings.database_path,
            database_url=settings.database_url,
        )

    def build(self) -> FastAPI:
        settings_boot = get_settings()
        fastapi_app = FastAPI(
            title="Cortex — Personal AI App",
            version="0.3.0",
            docs_url=None,
            redoc_url=None,
        )

        # Cross-origin support for split Vercel/Cloudflare Pages + Render hosting
        if settings_boot.cors_origins:
            fastapi_app.add_middleware(
                CORSMiddleware,
                allow_origins=list(settings_boot.cors_origins),
                allow_credentials=True,
                allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
                allow_headers=["Authorization", "Content-Type", "X-Cron-Secret"],
            )
        else:
            fastapi_app.add_middleware(
                CORSMiddleware,
                allow_origins=["*"],
                allow_credentials=False,
                allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
                allow_headers=["Authorization", "Content-Type", "X-Cron-Secret"],
            )

        controllers = [
            SystemController(auth=self.auth, repo_dep=self.repository_for),
            AuthController(auth=self.auth),
            BriefingController(
                auth=self.auth,
                repo_dep=self.repository_for,
                briefing_service=self.briefing_service,
                push_service=self.push_service,
            ),
            DashboardController(
                auth=self.auth,
                dashboard_service=self.dashboard_service,
            ),
            ChatController(
                auth=self.auth,
                repo_dep=self.repository_for,
                chat_service=self.chat_service,
                monitor_service=self.monitor_service,
            ),
            PushController(
                auth=self.auth,
                repo_dep=self.repository_for,
                push_service=self.push_service,
            ),
            ViewController(views_dir=self.views_dir),
        ]
        for controller in controllers:
            fastapi_app.include_router(controller.router)

        return fastapi_app


def create_app() -> FastAPI:
    return CortexApplication().build()


app = create_app()
