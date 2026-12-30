"""OOP Proactive Change Monitor Service (Phase 3 — pushes ONLY on real changes)."""

from __future__ import annotations

import datetime
import hashlib
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from app.core.config import Settings
from app.core.database import CortexRepository
from app.services.connectors import (
    CanvasUMConnector,
    EnableBankingConnector,
    GitLabUMConnector,
)
from app.services.push_service import PushService

MONITOR_STATE_KEY = "monitor:state"
MONITOR_HISTORY_KEY = "monitor:history"
MAX_SEEN_PER_BUCKET = 150
MAX_HISTORY_ITEMS = 25


class MonitorService:
    """Detects meaningful changes across Canvas, GitLab, and incoming bank credits."""

    def __init__(
        self,
        *,
        canvas: CanvasUMConnector | None = None,
        gitlab: GitLabUMConnector | None = None,
        banking: EnableBankingConnector | None = None,
        push_service: PushService | None = None,
    ) -> None:
        self.canvas = canvas or CanvasUMConnector()
        self.gitlab = gitlab or GitLabUMConnector()
        self.banking = banking or EnableBankingConnector()
        self.push_service = push_service or PushService()

    @staticmethod
    def _fingerprint(*parts: Any) -> str:
        raw = "|".join(str(p or "").strip() for p in parts)
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:16]

    @staticmethod
    def _now_iso() -> str:
        return datetime.datetime.now(datetime.timezone.utc).isoformat()

    def get_status(self, repo: CortexRepository) -> dict[str, Any]:
        state = repo.get_kv(MONITOR_STATE_KEY, default={}) or {}
        history = repo.get_kv(MONITOR_HISTORY_KEY, default=[]) or []
        return {
            "initialized": bool(state.get("initialized")),
            "last_checked_at": state.get("last_checked_at"),
            "tracked_counts": {
                "canvas_announcements": len(state.get("canvas_announcements") or []),
                "canvas_deadlines": len(state.get("canvas_deadlines") or []),
                "gitlab_issues": len(state.get("gitlab_issues") or []),
                "incoming_transfers": len(state.get("incoming_transfers") or []),
            },
            "recent_alerts": history[:10],
        }

    def run_check(
        self,
        repo: CortexRepository,
        settings: Settings,
        *,
        send_push: bool = True,
    ) -> dict[str, Any]:
        with ThreadPoolExecutor(max_workers=3) as pool:
            f_canvas = pool.submit(self.canvas.fetch_summary, 14)
            f_gitlab = pool.submit(self.gitlab.fetch_summary)
            f_bank = pool.submit(self.banking.fetch_summary, 7)

            canvas_res = f_canvas.result().to_dict()
            gitlab_res = f_gitlab.result().to_dict()
            bank_res = f_bank.result().to_dict()

        prev = repo.get_kv(MONITOR_STATE_KEY, default={}) or {}
        initialized = bool(prev.get("initialized"))

        seen_ann = set(prev.get("canvas_announcements") or [])
        seen_due = set(prev.get("canvas_deadlines") or [])
        seen_git = set(prev.get("gitlab_issues") or [])
        seen_inc = set(prev.get("incoming_transfers") or [])

        changes: list[dict[str, str]] = []

        if canvas_res.get("status") == "ok":
            cdata = canvas_res.get("data", {})
            for ann in cdata.get("announcements") or []:
                fp = self._fingerprint("ann", ann.get("context_code"), ann.get("title"), ann.get("posted_at"))
                if fp not in seen_ann:
                    seen_ann.add(fp)
                    if initialized:
                        changes.append(
                            {
                                "source": "canvas_announcement",
                                "title": f"Canvas: {ann.get('title', 'New announcement')}",
                                "detail": (ann.get("excerpt") or "")[:120],
                            }
                        )
            for item in cdata.get("upcoming") or []:
                fp = self._fingerprint("due", item.get("course"), item.get("title"), item.get("due_at"))
                if fp not in seen_due:
                    seen_due.add(fp)
                    if initialized:
                        changes.append(
                            {
                                "source": "canvas_deadline",
                                "title": f"New deadline: {item.get('title', '')}",
                                "detail": str(item.get("due_at", ""))[:16],
                            }
                        )

        if gitlab_res.get("status") == "ok":
            gdata = gitlab_res.get("data", {})
            proj_path = (gdata.get("project") or {}).get("path", "GitLab")
            for iss in gdata.get("open_issues") or []:
                fp = self._fingerprint("git", proj_path, iss.get("iid"))
                if fp not in seen_git:
                    seen_git.add(fp)
                    if initialized:
                        changes.append(
                            {
                                "source": "gitlab_issue",
                                "title": f"GitLab #{iss.get('iid')}: {iss.get('title', '')}",
                                "detail": proj_path,
                            }
                        )

        if bank_res.get("status") == "ok":
            for tx in bank_res.get("data", {}).get("recent_transactions") or []:
                amt = str(tx.get("amount") or "").strip()
                if not amt.startswith("+"):
                    continue
                fp = self._fingerprint("inc", tx.get("bank"), tx.get("date"), amt, tx.get("currency"), tx.get("counterparty"))
                if fp not in seen_inc:
                    seen_inc.add(fp)
                    if initialized:
                        changes.append(
                            {
                                "source": "bank_incoming",
                                "title": f"Incoming transfer: {amt} {tx.get('currency', '')}",
                                "detail": f"{tx.get('counterparty', '')} ({tx.get('bank', '')})",
                            }
                        )

        now = self._now_iso()
        new_state = {
            "initialized": True,
            "last_checked_at": now,
            "canvas_announcements": list(seen_ann)[-MAX_SEEN_PER_BUCKET:],
            "canvas_deadlines": list(seen_due)[-MAX_SEEN_PER_BUCKET:],
            "gitlab_issues": list(seen_git)[-MAX_SEEN_PER_BUCKET:],
            "incoming_transfers": list(seen_inc)[-MAX_SEEN_PER_BUCKET:],
        }
        repo.set_kv(MONITOR_STATE_KEY, new_state)

        push_result = None
        if changes:
            history = list(repo.get_kv(MONITOR_HISTORY_KEY, default=[]) or [])
            history.insert(0, {"detected_at": now, "changes": changes})
            repo.set_kv(MONITOR_HISTORY_KEY, history[:MAX_HISTORY_ITEMS])

            if send_push:
                first = changes[0]
                extra = f" (+{len(changes) - 1} more)" if len(changes) > 1 else ""
                push_title = f"Cortex Alert: {first['title'][:55]}"
                push_body = f"{first['detail']}{extra}".strip() or first["title"]
                push_result = self.push_service.broadcast(
                    repo,
                    settings,
                    title=push_title[:80],
                    body=push_body[:160],
                    url="/",
                    tag="cortex-proactive-alert",
                )

        return {
            "checked_at": now,
            "baseline_initialized": not initialized,
            "changes_count": len(changes),
            "changes": changes,
            "push_sent": bool(push_result and push_result.get("sent", 0) > 0),
            "push_result": push_result,
        }
