"""Isolated Read-Only Demo Service for DACS portfolio previews (zero live data access)."""

from __future__ import annotations

import base64
import datetime
import re
import uuid
from typing import Any

from app.models.dashboard import CalendarEventCreateRequest, PaymentQRRequest
from app.services.connectors.enable_banking import EnableBankingConnector


class DemoService:
    """Serves realistic sanitized DACS portfolio data without touching live DB or connectors."""

    DEMO_REVOLUT_TAG = "cortex-demo"
    DEMO_ACTION_ID = "demo-cal-01"

    @staticmethod
    def _now_utc() -> datetime.datetime:
        return datetime.datetime.now(datetime.UTC)

    def get_status(self) -> dict[str, Any]:
        return {
            "app_name": "Cortex",
            "timezone": "Europe/Amsterdam",
            "storage_backend": "demo",
            "demo_mode": True,
            "vapid_configured": True,
            "gemini_configured": True,
            "gemini_model": "demo-sandbox",
            "push_devices": 1,
            "revolut_tag": self.DEMO_REVOLUT_TAG,
            "connectors": {
                "icloud_calendar": True,
                "canvas_um": True,
                "gitlab_um": True,
                "yahoo_mail": True,
                "gmail_maastricht": True,
                "banking_eb": True,
            },
        }

    def get_briefing(self) -> dict[str, Any]:
        now = self._now_utc()
        date_key = now.strftime("%Y-%m-%d")
        pretty = now.strftime("%b %d")
        return {
            "id": 1,
            "date_key": date_key,
            "generated_at": now.isoformat(),
            "title": f"Morning Briefing — {pretty} (Demo)",
            "model_used": "demo-sandbox",
            "push_body": "2 classes today, 1 Canvas deadline tomorrow, 2 open GitLab issues.",
            "summary_markdown": (
                "### Today's Schedule\n"
                "- **10:00** — DACS Algorithms & Data Structures Lecture (UNS40 Room C0.2)\n"
                "- **14:00** — Project 1-1 Sprint Sync (Tapijn Room 2.04)\n"
                "- **18:30** — Evening Run — Maas River\n\n"
                "### University Radar\n"
                "- **Canvas Due Tomorrow:** Linear Algebra — Problem Set 6\n"
                "- **GitLab (`project-1-1`):** 2 open issues — `#14 Optimize A* heuristic`, `#18 Add CI coverage gate`\n"
                "- **Maastricht Mail:** 1 unread — *Exam Room Schedule Published*\n\n"
                "### Read-Only Finances (Demo)\n"
                "- 7-day spend: **€48.20** across 5 sample transactions.\n"
                "- *(Interactive Read-Only Demo Mode — zero real accounts or credentials are accessed.)*"
            ),
            "payload": {},
        }

    def list_calendars(self) -> list[dict[str, str]]:
        return [
            {"name": "University", "color": "#38bdf8"},
            {"name": "Project 1-1", "color": "#a78bfa"},
            {"name": "Personal", "color": "#34d399"},
        ]

    def get_dashboard_overview(self) -> dict[str, Any]:
        now = self._now_utc()
        today = now.strftime("%Y-%m-%d")
        tomorrow = (now + datetime.timedelta(days=1)).strftime("%Y-%m-%d")
        yesterday = (now - datetime.timedelta(days=1)).strftime("%Y-%m-%d")
        two_days = (now - datetime.timedelta(days=2)).strftime("%Y-%m-%d")

        events = [
            {
                "summary": "DACS Algorithms Lecture",
                "start": f"{today}T10:00:00+01:00",
                "end": f"{today}T12:00:00+01:00",
                "calendar": "University",
                "location": "UNS40 Room C0.2",
                "all_day": False,
                "color": "#38bdf8",
            },
            {
                "summary": "Project 1-1 Sprint Sync",
                "start": f"{today}T14:00:00+01:00",
                "end": f"{today}T15:30:00+01:00",
                "calendar": "Project 1-1",
                "location": "Tapijn Room 2.04",
                "all_day": False,
                "color": "#a78bfa",
            },
            {
                "summary": "Evening Run — Maas River",
                "start": f"{today}T18:30:00+01:00",
                "end": f"{today}T19:30:00+01:00",
                "calendar": "Personal",
                "location": "Maastricht",
                "all_day": False,
                "color": "#34d399",
            },
            {
                "summary": "Linear Algebra Tutorial",
                "start": f"{tomorrow}T11:00:00+01:00",
                "end": f"{tomorrow}T13:00:00+01:00",
                "calendar": "University",
                "location": "UNS40 Room B1.06",
                "all_day": False,
                "color": "#38bdf8",
            },
        ]

        return {
            "generated_at": now.isoformat(),
            "demo_mode": True,
            "calendar": {
                "status": "ok",
                "error": "",
                "calendars": self.list_calendars(),
                "today_events": events[:3],
                "upcoming_events": events,
            },
            "university": {
                "canvas": {
                    "status": "ok",
                    "error": "",
                    "courses": [
                        {"id": 101, "course_code": "KEN1300", "name": "Project 1-1"},
                        {"id": 102, "course_code": "KEN1520", "name": "Objects in Programming"},
                    ],
                    "upcoming": [
                        {
                            "title": "Linear Algebra — Problem Set 6",
                            "due_at": f"{tomorrow}T23:59:00+01:00",
                            "course": "DACS Linear Algebra",
                            "url": "https://canvas.maastrichtuniversity.nl/",
                        },
                        {
                            "title": "Objects in Programming — JavaFX Lab",
                            "due_at": f"{(now + datetime.timedelta(days=4)).strftime('%Y-%m-%d')}T17:00:00+01:00",
                            "course": "KEN1520",
                            "url": "https://canvas.maastrichtuniversity.nl/",
                        },
                    ],
                    "announcements": [
                        {
                            "title": "Exam Room Assignments Posted",
                            "excerpt": "Check your assigned exam hall in the UM Student Portal before Monday morning.",
                            "url": "https://canvas.maastrichtuniversity.nl/",
                        }
                    ],
                },
                "gitlab": {
                    "status": "ok",
                    "error": "",
                    "project": {
                        "path": "group-number1/project-1-1",
                        "web_url": "https://gitlab.maastrichtuniversity.nl/",
                    },
                    "open_issues": [
                        {
                            "iid": 14,
                            "title": "Optimize A* heuristic benchmark",
                            "labels": ["performance", "ai"],
                            "web_url": "https://gitlab.maastrichtuniversity.nl/",
                        },
                        {
                            "iid": 18,
                            "title": "Add automated coverage gate to CI",
                            "labels": ["testing"],
                            "web_url": "https://gitlab.maastrichtuniversity.nl/",
                        },
                    ],
                },
                "mail": {
                    "status": "ok",
                    "error": "",
                    "total_unread": 2,
                    "maastricht_unread": [
                        {"subject": "Exam Room Schedule Published", "from": "UM Student Services"}
                    ],
                    "gmail_unread": [],
                    "yahoo_unread": [
                        {"subject": "GitHub Student Pack Application Received", "from": "GitHub Education"}
                    ],
                },
            },
            "finances": {
                "status": "ok",
                "error": "",
                "read_only": True,
                "accounts": [
                    {
                        "bank": "ING NL (Demo)",
                        "iban": "NL00 •••• •••• 0142",
                        "balances": [{"amount": "642.80", "currency": "EUR"}],
                    },
                    {
                        "bank": "Revolut (Demo)",
                        "iban": "LT00 •••• •••• 8821",
                        "balances": [{"amount": "125.40", "currency": "EUR"}],
                    },
                ],
                "recent_transactions": [
                    {
                        "date": yesterday,
                        "bank": "ING NL",
                        "amount": "-14.60",
                        "currency": "EUR",
                        "counterparty": "Albert Heijn Maastricht",
                        "note": "Groceries",
                    },
                    {
                        "date": two_days,
                        "bank": "Revolut",
                        "amount": "+20.00",
                        "currency": "EUR",
                        "counterparty": "Split Dinner (Friend)",
                        "note": "Dinner split",
                    },
                ],
                "weekly_spending": {"EUR": 48.2},
                "revolut_tag": self.DEMO_REVOLUT_TAG,
                "sepa_ready": True,
            },
        }

    def simulate_calendar_create(self, req: CalendarEventCreateRequest) -> dict[str, Any]:
        if not req.confirmed:
            raise ValueError(
                "Explicit user confirmation (confirmed=true) is required to create a calendar event."
            )
        return {
            "uid": f"demo-{uuid.uuid4().hex[:8]}",
            "calendar": req.calendar_name.strip() or "University (Demo)",
            "summary": f"{req.summary.strip()} [Simulated]",
            "start": req.start_iso.strip(),
            "end": req.end_iso.strip(),
            "color": "#38bdf8",
            "simulated": True,
        }

    def generate_demo_payment_qr(self, req: PaymentQRRequest) -> dict[str, Any]:
        if req.mode == "sepa":
            if req.currency != "EUR":
                raise ValueError("SEPA EPC QR codes only support EUR.")
            payload = "\n".join(
                [
                    "BCD",
                    "002",
                    "1",
                    "SCT",
                    "INGBNL2A",
                    "Cortex Demo Portfolio",
                    "NL91ABNA0417164300",
                    f"EUR{req.amount:.2f}",
                    "",
                    "",
                    (req.note or "Demo").strip()[:140],
                ]
            )
            url = ""
        else:
            amt_str = (
                f"{req.amount:.2f}".rstrip("0").rstrip(".")
                if req.amount != int(req.amount)
                else str(int(req.amount))
            )
            url = f"https://revolut.me/{self.DEMO_REVOLUT_TAG}/{req.currency.lower()}{amt_str}"
            if req.note.strip():
                clean = re.sub(r"\s+", "_", req.note.strip())
                url += f"/{clean}"
            payload = url

        png = EnableBankingConnector.build_qr_png_bytes(payload)
        b64 = base64.b64encode(png).decode("ascii")
        return {
            "mode": req.mode,
            "amount": req.amount,
            "currency": req.currency,
            "note": req.note,
            "url": url,
            "payload": payload,
            "qr_data_url": f"data:image/png;base64,{b64}",
            "demo_mode": True,
        }

    def get_chat_history(self) -> dict[str, Any]:
        now = self._now_utc()
        tomorrow = (now + datetime.timedelta(days=1)).strftime("%Y-%m-%d")
        return {
            "messages": [
                {
                    "id": "demo-m1",
                    "role": "user",
                    "content": "Schedule a 90-minute DACS Exam Prep block tomorrow at 10:00 in my University calendar.",
                    "created_at": now.isoformat(),
                },
                {
                    "id": "demo-m2",
                    "role": "assistant",
                    "content": (
                        "I checked your demo calendar — **10:00-11:30 tomorrow** is free.\n\n"
                        "I queued **DACS Exam Prep** for your review. Tap **Approve** below to test the "
                        "server-side approval gate (simulated in Demo Mode — nothing is written to real iCloud)."
                    ),
                    "model_used": "demo-sandbox",
                    "tools_used": ["get_calendar_events", "propose_calendar_event"],
                    "created_at": now.isoformat(),
                },
            ],
            "pending_actions": [
                {
                    "action_id": self.DEMO_ACTION_ID,
                    "type": "create_calendar_event",
                    "summary": f'Create demo event "DACS Exam Prep" ({tomorrow}T10:00 → {tomorrow}T11:30) in University',
                    "created_at": now.isoformat(),
                }
            ],
        }

    def send_demo_chat_message(self, message: str) -> dict[str, Any]:
        now = self._now_utc().isoformat()
        low = message.lower()
        tools_used: list[str] = []
        proposed: list[dict[str, Any]] = []

        if any(k in low for k in ("calendar", "schedule", "event", "today", "tomorrow")):
            tools_used.append("get_calendar_events")
            reply = (
                "**Demo Calendar Events:**\n"
                "- **10:00** — DACS Algorithms Lecture (University)\n"
                "- **14:00** — Project 1-1 Sprint Sync (Project 1-1)\n"
                "- **18:30** — Evening Run — Maas River (Personal)"
            )
        elif any(k in low for k in ("canvas", "deadline", "university", "gitlab", "issue", "dacs")):
            tools_used.append("get_university_updates")
            reply = (
                "**Demo University Radar:**\n"
                "- Canvas due tomorrow: **Linear Algebra — Problem Set 6**\n"
                "- Open GitLab issues (`project-1-1`): **#14 Optimize A* heuristic**, **#18 Add CI coverage gate**"
            )
        elif any(k in low for k in ("revolut", "payment", "link")):
            tools_used.append("create_payment_link")
            m_amt = re.search(r"(\d+(?:[.,]\d{1,2})?)", message)
            amt = m_amt.group(1).replace(",", ".") if m_amt else "10"
            reply = f"Demo payment link for **{amt} EUR**: `https://revolut.me/{self.DEMO_REVOLUT_TAG}/eur{amt}`"
        elif any(k in low for k in ("bank", "balance", "money", "spend", "finances")):
            tools_used.append("get_bank_summary")
            reply = (
                "**Demo Bank Balances (Strictly Read-Only):**\n"
                "- **ING NL (Demo):** 642.80 EUR\n"
                "- **Revolut (Demo):** 125.40 EUR\n"
                "- 7-day sample spending: **48.20 EUR**"
            )
        else:
            reply = (
                "You are exploring **Cortex Interactive Demo Mode** (sanitized DACS portfolio data). "
                "Try asking about your **calendar**, **Canvas / GitLab**, **bank balances**, or a **€10 Revolut link**."
            )

        assistant_msg = {
            "id": f"demo-{uuid.uuid4().hex[:8]}",
            "role": "assistant",
            "content": reply,
            "model_used": "demo-sandbox",
            "tools_used": tools_used,
            "proposed_actions": proposed,
            "created_at": now,
        }
        return {
            "reply": assistant_msg,
            "proposed_actions": proposed,
            "pending_actions": [],
            "demo_mode": True,
        }

    def resolve_demo_action(self, action_id: str, approved: bool) -> dict[str, Any]:
        status_text = "executed" if approved else "rejected"
        msg = (
            "Approved & simulated calendar creation in Demo Mode (no real iCloud account modified)."
            if approved
            else "Rejected demo calendar proposal."
        )
        return {
            "action_id": action_id,
            "status": status_text,
            "message": msg,
            "result": {"simulated": True} if approved else None,
            "pending_actions": [],
            "demo_mode": True,
        }

    def get_monitor_status(self) -> dict[str, Any]:
        now = self._now_utc()
        return {
            "initialized": True,
            "last_checked_at": now.isoformat(),
            "tracked_counts": {
                "canvas_announcements": 8,
                "canvas_deadlines": 4,
                "gitlab_issues": 2,
                "incoming_transfers": 3,
            },
            "recent_alerts": [
                {
                    "detected_at": (now - datetime.timedelta(hours=1)).isoformat(),
                    "changes": [
                        {
                            "source": "canvas_announcement",
                            "title": "Exam Room Assignments Posted",
                            "detail": "Demo proactive alert",
                        }
                    ],
                }
            ],
            "demo_mode": True,
        }

    def run_demo_monitor(self) -> dict[str, Any]:
        return {
            "checked_at": self._now_utc().isoformat(),
            "baseline_initialized": False,
            "changes_count": 0,
            "changes": [],
            "push_sent": False,
            "push_result": None,
            "demo_mode": True,
        }
