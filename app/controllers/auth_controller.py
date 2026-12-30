"""MVC Authentication Controller (`/api/auth/*`)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app.core.config import Settings, get_settings
from app.core.security import AuthManager
from app.models.auth import LoginRequest


class AuthController:
    def __init__(self, auth: AuthManager) -> None:
        self.auth = auth
        self.router = APIRouter(prefix="/api/auth", tags=["auth"])
        self._register_routes()

    def _register_routes(self) -> None:
        self.router.add_api_route("/me", self.me, methods=["GET"])
        self.router.add_api_route("/login", self.login, methods=["POST"])
        self.router.add_api_route("/demo", self.demo_login, methods=["POST"])
        self.router.add_api_route("/logout", self.logout, methods=["POST"])

    def me(
        self,
        request: Request,
        settings: Settings = Depends(get_settings),
    ) -> dict[str, Any]:
        role = self.auth.get_auth_role(request, settings)
        return {
            "authenticated": role is not None,
            "mode": role,
            "demo_enabled": settings.demo_mode_enabled,
            "auth_configured": bool(settings.effective_api_token),
            "app_name": settings.app_name,
        }

    def login(
        self,
        payload: LoginRequest,
        request: Request,
        response: Response,
        settings: Settings = Depends(get_settings),
    ) -> dict[str, Any]:
        self.auth.check_rate_limit(request)
        candidate = payload.secret_value
        if not candidate or not self.auth.verify_api_token(candidate, settings):
            self.auth.record_failure(request)
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid API token or PIN.",
            )
        self.auth.clear_failures(request)
        token = self.auth.create_session_token(settings, role="owner")
        self.auth.set_session_cookie(response, token, settings, request=request)
        return {"authenticated": True, "mode": "owner"}

    def demo_login(
        self,
        request: Request,
        response: Response,
        settings: Settings = Depends(get_settings),
    ) -> dict[str, Any]:
        if not settings.demo_mode_enabled:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Interactive Demo Mode is disabled on this server.",
            )
        token = self.auth.create_session_token(settings, ttl_seconds=24 * 3600, role="demo")
        self.auth.set_session_cookie(response, token, settings, request=request)
        return {"authenticated": True, "mode": "demo", "demo_token": token}

    def logout(
        self,
        request: Request,
        response: Response,
        settings: Settings = Depends(get_settings),
    ) -> dict[str, bool]:
        self.auth.clear_session_cookie(response, settings, request=request)
        return {"authenticated": False}
