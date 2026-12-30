"""MVC Interactive Dashboard Controller (`/api/dashboard/*`, Phase 2)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status

from app.core.config import Settings, get_settings
from app.core.security import AuthManager
from app.models.dashboard import CalendarEventCreateRequest, PaymentQRRequest
from app.services.dashboard_service import DashboardService
from app.services.demo_service import DemoService


class DashboardController:
    def __init__(
        self,
        *,
        auth: AuthManager,
        dashboard_service: DashboardService,
        demo_service: DemoService | None = None,
    ) -> None:
        self.auth = auth
        self.dashboard_service = dashboard_service
        self.demo_service = demo_service or DemoService()
        self.router = APIRouter(
            prefix="/api/dashboard",
            tags=["dashboard"],
            dependencies=[Depends(self.auth.require_auth)],
        )
        self._register_routes()

    def _register_routes(self) -> None:
        self.router.add_api_route("/overview", self.overview, methods=["GET"])
        self.router.add_api_route("/calendars", self.calendars, methods=["GET"])
        self.router.add_api_route("/calendar/events", self.create_event, methods=["POST"])
        self.router.add_api_route("/payment-qr", self.payment_qr, methods=["POST"])

    def overview(
        self,
        request: Request,
        days_ahead: int = Query(default=7, ge=1, le=30),
        bank_days_back: int = Query(default=7, ge=1, le=30),
        settings: Settings = Depends(get_settings),
    ) -> dict[str, Any]:
        if self.auth.get_auth_role(request, settings) == "demo":
            return self.demo_service.get_dashboard_overview()
        return self.dashboard_service.get_overview(
            days_ahead=days_ahead,
            bank_days_back=bank_days_back,
        )

    def calendars(
        self,
        request: Request,
        settings: Settings = Depends(get_settings),
    ) -> dict[str, Any]:
        if self.auth.get_auth_role(request, settings) == "demo":
            return {"calendars": self.demo_service.list_calendars()}
        return {"calendars": self.dashboard_service.list_calendars()}

    def create_event(
        self,
        payload: CalendarEventCreateRequest,
        request: Request,
        settings: Settings = Depends(get_settings),
    ) -> dict[str, Any]:
        try:
            if self.auth.get_auth_role(request, settings) == "demo":
                created = self.demo_service.simulate_calendar_create(payload)
                return {"created": True, "simulated": True, "event": created}
            created = self.dashboard_service.create_calendar_event(payload)
            return {"created": True, "event": created}
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
        except RuntimeError as exc:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail=str(exc),
            ) from exc

    def payment_qr(
        self,
        payload: PaymentQRRequest,
        request: Request,
        settings: Settings = Depends(get_settings),
    ) -> dict[str, Any]:
        try:
            if self.auth.get_auth_role(request, settings) == "demo":
                return self.demo_service.generate_demo_payment_qr(payload)
            return self.dashboard_service.generate_payment_qr(payload)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
