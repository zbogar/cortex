"""OOP Interactive Dashboard aggregation & action service (Phase 2)."""

from __future__ import annotations

import base64
import datetime
import hashlib
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from app.models.dashboard import CalendarEventCreateRequest, PaymentQRRequest
from app.services.connectors import (
    CanvasUMConnector,
    EnableBankingConnector,
    GitLabUMConnector,
    ICloudCalendarConnector,
    MailSyncConnector,
)

CALENDAR_PALETTE = (
    "#38bdf8",
    "#a78bfa",
    "#34d399",
    "#fbbf24",
    "#f472b6",
    "#fb7185",
    "#60a5fa",
    "#2dd4bf",
)


class DashboardService:
    """Aggregates live Calendar, University Radar, and Read-Only Finance cards."""

    def __init__(
        self,
        *,
        icloud: ICloudCalendarConnector | None = None,
        canvas: CanvasUMConnector | None = None,
        gitlab: GitLabUMConnector | None = None,
        mail: MailSyncConnector | None = None,
        banking: EnableBankingConnector | None = None,
    ) -> None:
        self.icloud = icloud or ICloudCalendarConnector()
        self.canvas = canvas or CanvasUMConnector()
        self.gitlab = gitlab or GitLabUMConnector()
        self.mail = mail or MailSyncConnector()
        self.banking = banking or EnableBankingConnector()

    @staticmethod
    def color_for_calendar(name: str) -> str:
        digest = hashlib.sha256((name or "default").lower().encode("utf-8")).digest()
        return CALENDAR_PALETTE[digest[0] % len(CALENDAR_PALETTE)]

    @staticmethod
    def _compute_weekly_spending(transactions: list[dict[str, Any]]) -> dict[str, float]:
        totals: dict[str, float] = {}
        for tx in transactions:
            raw_amt = str(tx.get("amount") or "").strip()
            if not raw_amt.startswith("-"):
                continue
            curr = str(tx.get("currency") or "EUR").upper()
            try:
                val = abs(float(raw_amt))
            except ValueError:
                continue
            totals[curr] = round(totals.get(curr, 0.0) + val, 2)
        return totals

    def list_calendars(self) -> list[dict[str, str]]:
        if not self.icloud.is_configured():
            return []
        cals = self.icloud.list_calendars()
        return [
            {
                "name": c.get("name", "(unnamed)"),
                "color": self.color_for_calendar(c.get("name", "")),
            }
            for c in cals
        ]

    def get_overview(
        self,
        *,
        days_ahead: int = 7,
        bank_days_back: int = 7,
    ) -> dict[str, Any]:
        with ThreadPoolExecutor(max_workers=6) as pool:
            f_cal = pool.submit(self.icloud.fetch_summary, days_ahead)
            f_cal_list = pool.submit(self.list_calendars)
            f_canvas = pool.submit(self.canvas.fetch_summary, 14)
            f_gitlab = pool.submit(self.gitlab.fetch_summary)
            f_mail = pool.submit(self.mail.fetch_summary, 8)
            f_bank = pool.submit(self.banking.fetch_summary, bank_days_back)

            cal_res = f_cal.result().to_dict()
            try:
                calendars = f_cal_list.result()
            except Exception:
                calendars = []
            canvas_res = f_canvas.result().to_dict()
            gitlab_res = f_gitlab.result().to_dict()
            mail_res = f_mail.result().to_dict()
            bank_res = f_bank.result().to_dict()

        cal_events = list(cal_res.get("data", {}).get("events") or [])
        for ev in cal_events:
            ev["color"] = self.color_for_calendar(ev.get("calendar", ""))

        today_events = list(cal_res.get("data", {}).get("today_events") or [])
        for ev in today_events:
            ev["color"] = self.color_for_calendar(ev.get("calendar", ""))

        if not calendars and cal_events:
            seen: dict[str, str] = {}
            for ev in cal_events:
                cname = ev.get("calendar", "")
                if cname and cname not in seen:
                    seen[cname] = self.color_for_calendar(cname)
            calendars = [{"name": n, "color": col} for n, col in seen.items()]

        mail_data = mail_res.get("data", {})
        bank_data = bank_res.get("data", {})
        txs = list(bank_data.get("recent_transactions") or [])
        bank_cfg = self.banking.load_config()

        return {
            "generated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "calendar": {
                "status": cal_res.get("status"),
                "error": cal_res.get("error", ""),
                "calendars": calendars,
                "today_events": today_events,
                "upcoming_events": cal_events,
            },
            "university": {
                "canvas": {
                    "status": canvas_res.get("status"),
                    "error": canvas_res.get("error", ""),
                    "courses": canvas_res.get("data", {}).get("courses", []),
                    "upcoming": canvas_res.get("data", {}).get("upcoming", []),
                    "announcements": canvas_res.get("data", {}).get("announcements", []),
                },
                "gitlab": {
                    "status": gitlab_res.get("status"),
                    "error": gitlab_res.get("error", ""),
                    "project": gitlab_res.get("data", {}).get("project"),
                    "open_issues": gitlab_res.get("data", {}).get("open_issues", []),
                },
                "mail": {
                    "status": mail_res.get("status"),
                    "error": mail_res.get("error", ""),
                    "total_unread": mail_data.get("total_unread", 0),
                    "maastricht_unread": mail_data.get("gmail_maastricht_unread", []),
                    "gmail_unread": mail_data.get("gmail_inbox_unread", []),
                    "yahoo_unread": mail_data.get("yahoo_unread", []),
                },
            },
            "finances": {
                "status": bank_res.get("status"),
                "error": bank_res.get("error", ""),
                "read_only": True,
                "accounts": bank_data.get("accounts", []),
                "recent_transactions": txs,
                "weekly_spending": self._compute_weekly_spending(txs),
                "revolut_tag": bank_cfg.get("REVOLUT_TAG", "bogarz"),
                "sepa_ready": bool(
                    bank_cfg.get("DEFAULT_NAME") and bank_cfg.get("DEFAULT_EUR_IBAN")
                ),
            },
        }

    def create_calendar_event(self, req: CalendarEventCreateRequest) -> dict[str, Any]:
        if not req.confirmed:
            raise ValueError(
                "Explicit user confirmation (confirmed=true) is required to create a calendar event."
            )
        if req.all_day:
            d_start = datetime.date.fromisoformat(req.start_iso[:10])
            d_end = datetime.date.fromisoformat(req.end_iso[:10])
            if d_end < d_start:
                raise ValueError("End date must be on or after start date.")
        else:
            dt_start = datetime.datetime.fromisoformat(req.start_iso)
            dt_end = datetime.datetime.fromisoformat(req.end_iso)
            if dt_end <= dt_start:
                raise ValueError("End time must be after start time.")

        created = self.icloud.create_event(
            summary=req.summary.strip(),
            start_iso=req.start_iso.strip(),
            end_iso=req.end_iso.strip(),
            calendar_name=req.calendar_name.strip(),
            location=req.location.strip(),
            description=req.description.strip(),
            all_day=req.all_day,
        )
        created["color"] = self.color_for_calendar(created.get("calendar", ""))
        return created

    def generate_payment_qr(self, req: PaymentQRRequest) -> dict[str, Any]:
        if req.mode == "sepa":
            if req.currency != "EUR":
                raise ValueError("SEPA EPC QR codes only support EUR.")
            payload = self.banking.build_sepa_qr_payload(
                amount=req.amount,
                reference=req.note,
            )
            url = ""
        else:
            url = self.banking.create_revolut_link(
                amount=req.amount,
                currency=req.currency,
                note=req.note,
            )
            payload = url

        png_bytes = self.banking.build_qr_png_bytes(payload)
        b64 = base64.b64encode(png_bytes).decode("ascii")
        return {
            "mode": req.mode,
            "amount": req.amount,
            "currency": req.currency,
            "note": req.note,
            "url": url,
            "payload": payload,
            "qr_data_url": f"data:image/png;base64,{b64}",
        }
