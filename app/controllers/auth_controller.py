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
        self.router.add_api_route("/logout", self.logout, methods=["POST"])

    def me(
        self,
        request: Request,
        settings: Settings = Depends(get_settings),
    ) -> dict[str, Any]:
        return {
            "authenticated": self.auth.is_authenticated(request, settings),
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
        token = self.auth.create_session_token(settings)
        self.auth.set_session_cookie(response, token, settings, request=request)
        return {"authenticated": True}

    def logout(
        self,
        request: Request,
        response: Response,
        settings: Settings = Depends(get_settings),
    ) -> dict[str, bool]:
        self.auth.clear_session_cookie(response, settings, request=request)
        return {"authenticated": False}
