"""OOP Maastricht University Canvas connector (REST API + ICS feed fallback)."""

from __future__ import annotations

import datetime
import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, ClassVar

from app.models.connector import ConnectorResult
from app.services.connectors.base import BaseConnector


class CanvasUMConnector(BaseConnector):
    source_name = "canvas_um"
    cli_tools_env_file = ".canvas.env"
    default_env: ClassVar[dict[str, str]] = {
        "CANVAS_URL": "https://canvas.maastrichtuniversity.nl",
        "CANVAS_TOKEN": "",
        "CANVAS_ICS_URL": "",
    }

    def load_config(self) -> dict[str, str]:
        cfg = super().load_config()
        cfg["CANVAS_URL"] = cfg["CANVAS_URL"].rstrip("/")
        return cfg

    def is_configured(self) -> bool:
        cfg = self.load_config()
        return bool(cfg.get("CANVAS_TOKEN") or cfg.get("CANVAS_ICS_URL"))

    @staticmethod
    def _api_get(cfg: dict[str, str], path: str, params: dict[str, Any] | None = None) -> Any:
        token = cfg.get("CANVAS_TOKEN")
        if not token:
            raise RuntimeError("CANVAS_TOKEN is not configured.")
        url = f"{cfg['CANVAS_URL']}/api/v1{path}"
        if params:
            pairs: list[tuple[str, str]] = []
            for key, val in params.items():
                if val is None or val == "":
                    continue
                if isinstance(val, list):
                    for item in val:
                        pairs.append((key, str(item)))
                else:
                    pairs.append((key, str(val)))
            if pairs:
                url = f"{url}?{urllib.parse.urlencode(pairs)}"
        safe_url = BaseConnector.validate_http_url(url)
        req = urllib.request.Request(  # noqa: S310
            safe_url,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:  # noqa: S310
                raw = resp.read().decode("utf-8", errors="replace")
                return json.loads(raw) if raw.strip() else []
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Canvas API HTTP {exc.code}: {body[:300]}") from exc

    def _fetch_ics_events(self, ics_url: str, days_ahead: int = 14) -> list[dict[str, Any]]:
        from icalendar import Calendar

        safe_ics_url = self.validate_http_url(ics_url)
        req = urllib.request.Request(safe_ics_url, headers={"User-Agent": "Cortex-Canvas/1.0"})  # noqa: S310
        with urllib.request.urlopen(req, timeout=20) as resp:  # noqa: S310
            cal = Calendar.from_ical(resp.read())

        now = datetime.datetime.now(datetime.UTC)
        end_bound = now + datetime.timedelta(days=max(1, int(days_ahead)))
        items: list[dict[str, Any]] = []
        for comp in cal.walk("VEVENT"):
            dtstart = comp.get("dtstart")
            if dtstart is None:
                continue
            dt = getattr(dtstart, "dt", dtstart)
            if isinstance(dt, datetime.datetime):
                dt_utc = (
                    dt.astimezone(datetime.UTC)
                    if dt.tzinfo
                    else dt.replace(tzinfo=datetime.UTC)
                )
            elif isinstance(dt, datetime.date):
                dt_utc = datetime.datetime(dt.year, dt.month, dt.day, tzinfo=datetime.UTC)
            else:
                continue
            if not (now - datetime.timedelta(days=1) <= dt_utc <= end_bound):
                continue
            items.append(
                {
                    "due_at": dt_utc.isoformat(),
                    "title": str(comp.get("summary", "(no title)")),
                    "course": "",
                    "url": str(comp.get("url", "") or ""),
                    "details": self.strip_html(str(comp.get("description", "") or ""))[:200],
                }
            )
        items.sort(key=lambda x: x["due_at"])
        return items

    def list_courses(self, cfg: dict[str, str] | None = None) -> list[dict[str, Any]]:
        c = cfg or self.load_config()
        if not c.get("CANVAS_TOKEN"):
            return []
        raw = self._api_get(c, "/courses", params={"enrollment_state": "active", "per_page": 50})
        return [
            {
                "id": item.get("id"),
                "course_code": item.get("course_code", ""),
                "name": item.get("name", ""),
            }
            for item in raw
            if item.get("name")
        ]

    def list_upcoming_events(self, days_ahead: int = 14) -> list[dict[str, Any]]:
        cfg = self.load_config()
        if cfg.get("CANVAS_TOKEN"):
            raw = self._api_get(cfg, "/users/self/upcoming_events")
            return [
                {
                    "due_at": it.get("start_at") or (it.get("assignment") or {}).get("due_at") or "",
                    "title": it.get("title") or "(no title)",
                    "course": it.get("context_name") or "",
                    "url": it.get("html_url") or "",
                }
                for it in raw[:30]
            ]
        if cfg.get("CANVAS_ICS_URL"):
            return self._fetch_ics_events(cfg["CANVAS_ICS_URL"], days_ahead=days_ahead)
        return []

    def list_announcements(self, course_ids: list[int | str], limit: int = 10) -> list[dict[str, Any]]:
        cfg = self.load_config()
        if not cfg.get("CANVAS_TOKEN") or not course_ids:
            return []
        codes = [f"course_{cid}" for cid in course_ids]
        raw = self._api_get(
            cfg,
            "/announcements",
            params={"context_codes[]": codes, "per_page": max(1, min(int(limit), 30))},
        )
        return [
            {
                "context_code": a.get("context_code", ""),
                "posted_at": a.get("posted_at", ""),
                "title": a.get("title", ""),
                "excerpt": self.strip_html(a.get("message") or "")[:260],
                "url": a.get("html_url", ""),
            }
            for a in raw
        ]

    def fetch_summary(self, days_ahead: int = 14) -> ConnectorResult:
        cfg = self.load_config()
        if not self.is_configured():
            return ConnectorResult(
                source=self.source_name,
                status="unconfigured",
                data={"courses": [], "upcoming": [], "announcements": []},
            )
        try:
            upcoming = self.list_upcoming_events(days_ahead=days_ahead)
            courses: list[dict[str, Any]] = []
            announcements: list[dict[str, Any]] = []
            if cfg.get("CANVAS_TOKEN"):
                courses = self.list_courses(cfg)
                course_ids = [c["id"] for c in courses if c.get("id")][:10]
                if course_ids:
                    announcements = self.list_announcements(course_ids, limit=8)
            return ConnectorResult(
                source=self.source_name,
                status="ok",
                data={
                    "courses": courses,
                    "upcoming": upcoming[:15],
                    "announcements": announcements[:8],
                },
            )
        except Exception as exc:
            return ConnectorResult(source=self.source_name, status="error", error=str(exc))
