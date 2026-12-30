"""OOP Morning Briefing aggregator & Gemini Flash summarizer service."""

from __future__ import annotations

import datetime
import json
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import Any
from zoneinfo import ZoneInfo

from app.core.config import Settings
from app.core.database import CortexRepository
from app.services.connectors import (
    BaseConnector,
    CanvasUMConnector,
    EnableBankingConnector,
    GitLabUMConnector,
    ICloudCalendarConnector,
    MailSyncConnector,
)


class BriefingService:
    """Orchestrates parallel connector sweeps, AI summarization, and briefing persistence."""

    def __init__(self, connectors: list[BaseConnector] | None = None) -> None:
        self.connectors: list[BaseConnector] = connectors or [
            ICloudCalendarConnector(),
            CanvasUMConnector(),
            GitLabUMConnector(),
            MailSyncConnector(),
            EnableBankingConnector(),
        ]

    @staticmethod
    def _now_local(tz_name: str) -> datetime.datetime:
        try:
            tz = ZoneInfo(tz_name)
        except Exception:
            tz = datetime.timezone.utc
        return datetime.datetime.now(tz)

    def collect_all_sources(self) -> dict[str, dict[str, Any]]:
        results: dict[str, dict[str, Any]] = {}
        with ThreadPoolExecutor(max_workers=max(1, len(self.connectors))) as pool:
            futures = {pool.submit(conn.fetch_summary): conn.source_name for conn in self.connectors}
            for fut in as_completed(futures):
                name = futures[fut]
                try:
                    results[name] = fut.result().to_dict()
                except Exception as exc:
                    results[name] = {"source": name, "status": "error", "data": {}, "error": str(exc)}
        return results

    @staticmethod
    def _build_fallback_summary(
        snapshot: dict[str, dict[str, Any]],
        local_now: datetime.datetime,
    ) -> tuple[str, str, str]:
        date_label = local_now.strftime("%Y-%m-%d")
        title = f"Morning Briefing — {date_label}"

        cal = snapshot.get("icloud_calendar", {})
        canvas = snapshot.get("canvas_um", {})
        gitlab = snapshot.get("gitlab_um", {})
        mail = snapshot.get("mail_sync", {})
        bank = snapshot.get("banking_eb", {})

        sections: list[str] = []
        push_parts: list[str] = []

        if cal.get("status") == "ok":
            today_ev = cal.get("data", {}).get("today_events", [])
            upcoming_ev = cal.get("data", {}).get("events", [])
            push_parts.append(f"Calendar: {len(today_ev)} today")
            lines = ["### Calendar (iCloud)"]
            if today_ev:
                for e in today_ev[:5]:
                    lines.append(
                        f"- **{e.get('start', '')[11:16] or 'All day'}** — {e.get('summary')} ({e.get('calendar')})"
                    )
            elif upcoming_ev:
                lines.append("- No events scheduled today. Upcoming:")
                for e in upcoming_ev[:3]:
                    lines.append(f"  - {e.get('start', '')[:16]} — {e.get('summary')}")
            else:
                lines.append("- No upcoming events in the next 7 days.")
            sections.append("\n".join(lines))

        uni_lines: list[str] = []
        if canvas.get("status") == "ok":
            up = canvas.get("data", {}).get("upcoming", [])
            ann = canvas.get("data", {}).get("announcements", [])
            push_parts.append(f"Canvas: {len(up)} due")
            uni_lines.append("### University (UM Canvas & GitLab)")
            if up:
                for item in up[:4]:
                    uni_lines.append(
                        f"- **Deadline:** {item.get('title')} ({str(item.get('due_at', ''))[:16]})"
                    )
            else:
                uni_lines.append("- No urgent Canvas deadlines in the next 14 days.")
            if ann:
                uni_lines.append(f"- Latest announcement: *{ann[0].get('title')}*")

        if gitlab.get("status") == "ok":
            issues = gitlab.get("data", {}).get("open_issues", [])
            if not uni_lines:
                uni_lines.append("### University (GitLab)")
            uni_lines.append(f"- **Open GitLab issues:** {len(issues)}")
            for iss in issues[:3]:
                uni_lines.append(f"  - #{iss.get('iid')} {iss.get('title')}")
        if uni_lines:
            sections.append("\n".join(uni_lines))

        if mail.get("status") == "ok":
            mdata = mail.get("data", {})
            total_unread = mdata.get("total_unread", 0)
            push_parts.append(f"Mail: {total_unread} unread")
            lines = [f"### Mail ({total_unread} unread)"]
            for bucket_label, key in (
                ("Maastricht", "gmail_maastricht_unread"),
                ("Gmail", "gmail_inbox_unread"),
                ("Yahoo", "yahoo_unread"),
            ):
                for m in (mdata.get(key) or [])[:3]:
                    lines.append(
                        f"- [{bucket_label}] **{m.get('subject') or '(no subject)'}** — {m.get('from', '')}"
                    )
            if total_unread == 0:
                lines.append("- Inbox zero — no unread emails.")
            sections.append("\n".join(lines))

        if bank.get("status") == "ok":
            accs = bank.get("data", {}).get("accounts", [])
            lines = ["### Finances (Read-Only)"]
            for acc in accs[:5]:
                bals = acc.get("balances") or []
                if bals:
                    b0 = bals[0]
                    lines.append(f"- **{acc.get('bank')}**: {b0.get('amount')} {b0.get('currency')}")
            if len(lines) > 1:
                sections.append("\n".join(lines))

        if not sections:
            sections.append(
                "### No Data Sources Connected Yet\n"
                "- Configure your credentials in `.env` (or GitHub Secrets) to connect iCloud, Canvas, GitLab, Mail, or Enable Banking.\n"
                "- The Cortex PWA, authentication, and iOS Web Push are already fully operational."
            )
            push_body = "Cortex is ready! Connect your data sources in .env for your full morning briefing."
        else:
            push_body = " • ".join(push_parts[:3]) or "Your morning briefing is ready."

        return title, "\n\n".join(sections), push_body[:160]

    def summarize_with_gemini(
        self,
        snapshot: dict[str, dict[str, Any]],
        settings: Settings,
        local_now: datetime.datetime,
    ) -> tuple[str, str, str, str]:
        fallback_title, fallback_md, fallback_push = self._build_fallback_summary(
            snapshot, local_now
        )
        if not settings.gemini_api_key:
            return fallback_title, fallback_md, fallback_push, "deterministic-fallback"

        try:
            from google import genai
            from google.genai import types
        except ImportError:
            return fallback_title, fallback_md, fallback_push, "deterministic-fallback"

        prompt = (
            "You are Cortex, a concise, proactive personal AI assistant. "
            f"Current local date and time: {local_now.strftime('%Y-%m-%d %H:%M %Z')}.\n"
            "Write a clear, structured, friendly morning briefing in English based strictly on the JSON data snapshot below.\n"
            "Rules:\n"
            "1. Only report facts present in the data; never fabricate events, deadlines, emails, or amounts.\n"
            "2. Briefly skip or omit any source whose status is 'unconfigured'.\n"
            "3. Return STRICTLY a JSON object with exactly these 3 fields:\n"
            '   {"title": "short title (max 45 chars)", "summary_markdown": "concise Markdown summary with sections (### Calendar, ### University, ### Mail, ### Finances)", "push_body": "1-2 sentence iOS push preview, max 150 chars"}\n\n'
            f"DATA SNAPSHOT:\n{json.dumps(snapshot, ensure_ascii=False)[:24000]}"
        )

        try:
            client = genai.Client(api_key=settings.gemini_api_key)
            resp = client.models.generate_content(
                model=settings.gemini_model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    temperature=0.3,
                ),
            )
            parsed = json.loads((resp.text or "").strip())
            return (
                str(parsed.get("title") or fallback_title).strip()[:80],
                str(parsed.get("summary_markdown") or fallback_md).strip(),
                str(parsed.get("push_body") or fallback_push).strip()[:160],
                settings.gemini_model,
            )
        except Exception:
            return fallback_title, fallback_md, fallback_push, "deterministic-fallback"

    def generate_and_save(
        self, repository: CortexRepository, settings: Settings
    ) -> dict[str, Any]:
        local_now = self._now_local(settings.app_timezone)
        snapshot = self.collect_all_sources()
        title, summary_md, push_body, model_used = self.summarize_with_gemini(
            snapshot, settings, local_now
        )
        generated_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
        date_key = local_now.strftime("%Y-%m-%d")

        briefing_id = repository.save_briefing(
            date_key=date_key,
            generated_at=generated_at,
            title=title,
            summary_markdown=summary_md,
            push_body=push_body,
            payload=snapshot,
            model_used=model_used,
        )
        return {
            "id": briefing_id,
            "date_key": date_key,
            "generated_at": generated_at,
            "title": title,
            "summary_markdown": summary_md,
            "push_body": push_body,
            "payload": snapshot,
            "model_used": model_used,
        }
