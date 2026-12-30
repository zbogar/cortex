"""Proactive Change Monitor runner for GitHub Actions hourly cron & CLI execution."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import get_settings
from app.core.database import CortexRepository
from app.services.monitor_service import MonitorService
from scripts.run_briefing_job import TRANSIENT_HTTP_CODES, _validate_target_url, wake_backend


def run_trigger(
    base_url: str,
    bearer_secret: str,
    send_push: bool,
    *,
    wake_attempts: int = 6,
    wake_delay: float = 10.0,
    trigger_attempts: int = 3,
    trigger_timeout: int = 120,
    trigger_retry_delay: float = 15.0,
) -> dict[str, Any]:
    wake_backend(
        base_url,
        max_attempts=wake_attempts,
        timeout_seconds=30,
        retry_delay_seconds=wake_delay,
    )
    url = _validate_target_url(
        base_url.rstrip("/") + f"/api/cron/monitor?send_push={'true' if send_push else 'false'}"
    )
    headers = {"Accept": "application/json", "Content-Type": "application/json"}
    if bearer_secret:
        headers["Authorization"] = f"Bearer {bearer_secret}"

    last_err: Exception | None = None
    for attempt in range(1, trigger_attempts + 1):
        req = urllib.request.Request(url, data=b"{}", headers=headers, method="POST")  # noqa: S310
        try:
            with urllib.request.urlopen(req, timeout=trigger_timeout) as resp:  # noqa: S310
                raw = resp.read().decode("utf-8", errors="replace")
                return json.loads(raw) if raw.strip() else {"status": resp.status}
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            if exc.code in TRANSIENT_HTTP_CODES and attempt < trigger_attempts:
                last_err = RuntimeError(f"Monitor trigger HTTP {exc.code}: {body[:300]}")
                time.sleep(trigger_retry_delay)
                continue
            raise RuntimeError(f"Monitor trigger HTTP {exc.code}: {body[:300]}") from exc
        except Exception as exc:
            last_err = exc
            if attempt < trigger_attempts:
                time.sleep(trigger_retry_delay)
                continue
            raise RuntimeError(f"Monitor trigger failed: {exc}") from exc

    raise RuntimeError(f"Monitor trigger failed: {last_err}")


def run_standalone(send_push: bool) -> dict[str, Any]:
    settings = get_settings()
    repo = CortexRepository.from_config(
        db_path=settings.database_path,
        database_url=settings.database_url,
    )
    service = MonitorService()
    return service.run_check(repo, settings, send_push=send_push)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Cortex Proactive Change Monitor.")
    parser.add_argument("--mode", choices=["auto", "trigger", "standalone"], default="auto")
    parser.add_argument("--no-push", action="store_true")
    args = parser.parse_args()

    base_url = os.environ.get("APP_BASE_URL", "").strip()
    bearer_secret = (
        os.environ.get("CRON_SECRET", "").strip()
        or os.environ.get("API_TOKEN", "").strip()
    )
    mode = "trigger" if (args.mode == "auto" and base_url) else (
        "standalone" if args.mode == "auto" else args.mode
    )

    result = (
        run_trigger(base_url, bearer_secret, send_push=not args.no_push)
        if mode == "trigger"
        else run_standalone(send_push=not args.no_push)
    )
    # Redact sensitive alert details so public GitHub Actions logs only expose aggregate counts
    safe_summary = {
        "checked_at": result.get("checked_at"),
        "baseline_initialized": result.get("baseline_initialized"),
        "changes_count": result.get("changes_count", 0),
        "push_sent": result.get("push_sent", False),
    }
    print(json.dumps(safe_summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
