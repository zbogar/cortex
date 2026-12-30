"""OOP iCloud Calendar (CalDAV) connector."""

from __future__ import annotations

import datetime
import uuid
from typing import Any, ClassVar

from app.models.connector import ConnectorResult
from app.services.connectors.base import BaseConnector


class ICloudCalendarConnector(BaseConnector):
    source_name = "icloud_calendar"
    cli_tools_env_file = ".icloud.env"
    default_env: ClassVar[dict[str, str]] = {
        "ICLOUD_URL": "https://caldav.icloud.com",
        "ICLOUD_EMAIL": "",
        "ICLOUD_APP_PASSWORD": "",
    }

    def is_configured(self) -> bool:
        cfg = self.load_config()
        return bool(cfg.get("ICLOUD_EMAIL") and cfg.get("ICLOUD_APP_PASSWORD"))

    def _get_principal(self, cfg: dict[str, str]):
        import caldav

        client = caldav.DAVClient(
            url=cfg["ICLOUD_URL"],
            username=cfg["ICLOUD_EMAIL"],
            password=cfg["ICLOUD_APP_PASSWORD"],
        )
        return client.principal()

    @staticmethod
    def _fmt_dt(val: Any) -> str:
        if val is None:
            return ""
        dt = getattr(val, "dt", val)
        if isinstance(dt, (datetime.datetime, datetime.date)):
            return dt.isoformat()
        return str(dt)

    def _parse_event(self, ev: Any, cal_name: str) -> list[dict[str, Any]]:
        from icalendar import Calendar

        cal = Calendar.from_ical(ev.data)
        items: list[dict[str, Any]] = []
        for comp in cal.walk("VEVENT"):
            dtstart = comp.get("dtstart")
            dtend = comp.get("dtend")
            all_day = False
            sort_key = ""
            if dtstart is not None:
                dt = getattr(dtstart, "dt", dtstart)
                if isinstance(dt, datetime.datetime):
                    sort_key = (
                        dt.astimezone(datetime.UTC).isoformat()
                        if dt.tzinfo
                        else dt.isoformat()
                    )
                elif isinstance(dt, datetime.date):
                    all_day = True
                    sort_key = dt.isoformat() + "T00:00:00+00:00"
            items.append(
                {
                    "sort_key": sort_key,
                    "calendar": cal_name,
                    "uid": str(comp.get("uid", "")),
                    "summary": str(comp.get("summary", "(no title)")),
                    "start": self._fmt_dt(dtstart),
                    "end": self._fmt_dt(dtend),
                    "all_day": all_day,
                    "location": str(comp.get("location", "") or ""),
                    "description": str(comp.get("description", "") or "")[:240],
                }
            )
        return items

    def list_calendars(self) -> list[dict[str, str]]:
        cfg = self.load_config()
        if not (cfg.get("ICLOUD_EMAIL") and cfg.get("ICLOUD_APP_PASSWORD")):
            return []
        principal = self._get_principal(cfg)
        return [{"name": c.name or "(unnamed)", "url": str(c.url)} for c in principal.calendars()]

    def list_events(
        self, days_ahead: int = 7, days_back: int = 0, calendar_name: str = ""
    ) -> list[dict[str, Any]]:
        cfg = self.load_config()
        if not (cfg.get("ICLOUD_EMAIL") and cfg.get("ICLOUD_APP_PASSWORD")):
            return []
        principal = self._get_principal(cfg)
        now = datetime.datetime.now(datetime.UTC)
        start = now - datetime.timedelta(days=max(0, int(days_back)))
        end = now + datetime.timedelta(days=max(1, int(days_ahead)))

        cals = principal.calendars()
        if calendar_name:
            needle = calendar_name.lower()
            cals = [c for c in cals if needle in (c.name or "").lower()]

        all_items: list[dict[str, Any]] = []
        for cal in cals:
            cname = cal.name or "(unnamed)"
            try:
                evs = cal.search(start=start, end=end, event=True, expand=True)
            except Exception:
                try:
                    evs = cal.date_search(start=start, end=end, expand=True)
                except Exception:
                    continue
            for ev in evs:
                try:
                    all_items.extend(self._parse_event(ev, cname))
                except Exception:
                    continue

        all_items.sort(key=lambda x: x["sort_key"])
        return all_items

    def create_event(
        self,
        *,
        summary: str,
        start_iso: str,
        end_iso: str,
        calendar_name: str = "",
        location: str = "",
        description: str = "",
        all_day: bool = False,
    ) -> dict[str, str]:
        """Explicit user-approved write helper (never invoked automatically by cron)."""
        from icalendar import Calendar, Event

        cfg = self.load_config()
        if not (cfg.get("ICLOUD_EMAIL") and cfg.get("ICLOUD_APP_PASSWORD")):
            raise RuntimeError("iCloud Calendar credentials are not configured.")

        principal = self._get_principal(cfg)
        cals = principal.calendars()
        if not cals:
            raise RuntimeError("No iCloud calendars found.")

        target = cals[0]
        if calendar_name:
            needle = calendar_name.lower()
            matched = next((c for c in cals if needle in (c.name or "").lower()), None)
            if matched is None:
                raise ValueError(f"Calendar '{calendar_name}' not found.")
            target = matched

        cal = Calendar()
        cal.add("prodid", "-//Cortex Personal AI App//EN")
        cal.add("version", "2.0")

        ev = Event()
        ev_uid = str(uuid.uuid4())
        ev.add("uid", ev_uid)
        ev.add("summary", summary)
        ev.add("dtstamp", datetime.datetime.now(datetime.UTC))

        if all_day:
            ev.add("dtstart", datetime.date.fromisoformat(start_iso[:10]))
            ev.add("dtend", datetime.date.fromisoformat(end_iso[:10]))
        else:
            dt_start = datetime.datetime.fromisoformat(start_iso)
            dt_end = datetime.datetime.fromisoformat(end_iso)
            if dt_start.tzinfo is None:
                dt_start = dt_start.astimezone()
            if dt_end.tzinfo is None:
                dt_end = dt_end.astimezone()
            ev.add("dtstart", dt_start)
            ev.add("dtend", dt_end)

        if location:
            ev.add("location", location)
        if description:
            ev.add("description", description)

        cal.add_component(ev)
        target.save_event(cal.to_ical().decode("utf-8"))
        return {
            "uid": ev_uid,
            "calendar": target.name or "",
            "summary": summary,
            "start": start_iso,
            "end": end_iso,
        }

    def fetch_summary(self, days_ahead: int = 7) -> ConnectorResult:
        if not self.is_configured():
            return ConnectorResult(
                source=self.source_name,
                status="unconfigured",
                data={"events": [], "today_count": 0},
            )
        try:
            events = self.list_events(days_ahead=days_ahead, days_back=0)
            today_prefix = datetime.date.today().isoformat()
            today_events = [e for e in events if e.get("start", "").startswith(today_prefix)]
            return ConnectorResult(
                source=self.source_name,
                status="ok",
                data={
                    "events": events[:30],
                    "today_events": today_events,
                    "today_count": len(today_events),
                    "upcoming_count": len(events),
                },
            )
        except Exception as exc:
            return ConnectorResult(source=self.source_name, status="error", error=str(exc))
