"""MVC Interactive Dashboard Controller (`/api/dashboard/*`, Phase 2)."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.security import AuthManager
from app.models.dashboard import CalendarEventCreateRequest, PaymentQRRequest
from app.services.dashboard_service import DashboardService


class DashboardController:
    def __init__(
        self,
        *,
        auth: AuthManager,
        dashboard_service: DashboardService,
    ) -> None:
        self.auth = auth
        self.dashboard_service = dashboard_service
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
        days_ahead: int = Query(default=7, ge=1, le=30),
        bank_days_back: int = Query(default=7, ge=1, le=30),
    ) -> dict[str, Any]:
        return self.dashboard_service.get_overview(
            days_ahead=days_ahead,
            bank_days_back=bank_days_back,
        )

    def calendars(self) -> dict[str, Any]:
        return {"calendars": self.dashboard_service.list_calendars()}

    def create_event(self, payload: CalendarEventCreateRequest) -> dict[str, Any]:
        try:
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

    def payment_qr(self, payload: PaymentQRRequest) -> dict[str, Any]:
        try:
            return self.dashboard_service.generate_payment_qr(payload)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc
