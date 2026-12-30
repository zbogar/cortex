"""24/7 Morning Briefing runner for GitHub Actions cron & CLI execution.

Supports two modes:
  --mode trigger     Wakes up Render Free backend (cold-start retry on /healthz)
                     and calls POST {APP_BASE_URL}/api/cron/briefing with retries.
  --mode standalone  Runs connectors + Gemini Flash directly (using DATABASE_URL
                     Postgres or local SQLite) and sends Web Push notifications.
  --mode auto        Uses 'trigger' if APP_BASE_URL is set, else 'standalone'.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import get_settings
from app.core.database import CortexRepository
from app.services.briefing_service import BriefingService
from app.services.push_service import PushService

TRANSIENT_HTTP_CODES = {408, 429, 500, 502, 503, 504}


def _validate_target_url(url: str) -> str:
    parsed = urllib.parse.urlparse(url.strip())
    if parsed.scheme not in ("https", "http") or not parsed.netloc:
        raise ValueError(f"Invalid target URL scheme: {parsed.scheme or 'missing'}")
    return url.strip()


def wake_backend(
    base_url: str,
    *,
    max_attempts: int = 6,
    timeout_seconds: int = 30,
    retry_delay_seconds: float = 10.0,
) -> bool:
    """Poll /healthz to wake a sleeping Render Free instance (~30-60s cold start)."""
    health_url = _validate_target_url(base_url.rstrip("/") + "/healthz")
    for attempt in range(1, max_attempts + 1):
        req = urllib.request.Request(health_url, headers={"Accept": "application/json"}, method="GET")  # noqa: S310
        try:
            with urllib.request.urlopen(req, timeout=timeout_seconds) as resp:  # noqa: S310
                if 200 <= resp.status < 300:
                    print(f"[wakeup] {health_url} responded HTTP {resp.status} (attempt {attempt}/{max_attempts})", file=sys.stderr)
                    return True
        except Exception as exc:
            print(
                f"[wakeup] attempt {attempt}/{max_attempts} failed ({exc}); retrying in {retry_delay_seconds}s...",
                file=sys.stderr,
            )
            if attempt < max_attempts:
                time.sleep(retry_delay_seconds)
    return False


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
    """Wake Render Free server and trigger /api/cron/briefing with cold-start retries."""
    wake_backend(
        base_url,
        max_attempts=wake_attempts,
        timeout_seconds=30,
        retry_delay_seconds=wake_delay,
    )

    url = _validate_target_url(
        base_url.rstrip("/")
        + f"/api/cron/briefing?send_push={'true' if send_push else 'false'}"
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
                print(
                    f"[trigger] HTTP {exc.code} on attempt {attempt}/{trigger_attempts}; retrying in {trigger_retry_delay}s...",
                    file=sys.stderr,
                )
                last_err = RuntimeError(f"Cron trigger HTTP {exc.code}: {body[:400]}")
                time.sleep(trigger_retry_delay)
                continue
            raise RuntimeError(f"Cron trigger HTTP {exc.code}: {body[:400]}") from exc
        except Exception as exc:
            last_err = exc
            if attempt < trigger_attempts:
                print(
                    f"[trigger] network/timeout error on attempt {attempt}/{trigger_attempts} ({exc}); retrying in {trigger_retry_delay}s...",
                    file=sys.stderr,
                )
                time.sleep(trigger_retry_delay)
                continue
            raise RuntimeError(f"Cron trigger failed after {trigger_attempts} attempts: {exc}") from exc

    raise RuntimeError(f"Cron trigger failed: {last_err}")


def _parse_extra_subscriptions() -> list[dict[str, Any]]:
    raw = os.environ.get("PUSH_SUBSCRIPTION_JSON", "").strip()
    if not raw:
        return []
    parsed = json.loads(raw)
    if isinstance(parsed, dict) and parsed.get("endpoint"):
        return [parsed]
    if isinstance(parsed, list):
        return [s for s in parsed if isinstance(s, dict) and s.get("endpoint")]
    return []


def run_standalone(send_push: bool) -> dict[str, Any]:
    settings = get_settings()
    repo = CortexRepository.from_config(
        db_path=settings.database_path,
        database_url=settings.database_url,
    )
    briefing_service = BriefingService()
    push_service = PushService()
    briefing = briefing_service.generate_and_save(repo, settings)

    push_result = None
    if send_push:
        extra = _parse_extra_subscriptions()
        push_result = push_service.broadcast(
            repo,
            settings,
            title=briefing["title"],
            body=briefing["push_body"],
            url="/",
            tag=f"cortex-briefing-{briefing['date_key']}",
            extra_subscriptions=extra,
        )

    return {
        "mode": "standalone",
        "storage_backend": repo.backend_type,
        "briefing_id": briefing["id"],
        "date_key": briefing["date_key"],
        "title": briefing["title"],
        "model_used": briefing["model_used"],
        "push_result": push_result,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Cortex Morning Briefing job.")
    parser.add_argument(
        "--mode",
        choices=["auto", "trigger", "standalone"],
        default="auto",
        help="Execution mode (default: auto).",
    )
    parser.add_argument(
        "--no-push",
        action="store_true",
        help="Generate briefing without sending Web Push notifications.",
    )
    args = parser.parse_args()

    base_url = os.environ.get("APP_BASE_URL", "").strip()
    bearer_secret = (
        os.environ.get("CRON_SECRET", "").strip()
        or os.environ.get("API_TOKEN", "").strip()
    )
    mode = args.mode
    if mode == "auto":
        mode = "trigger" if base_url else "standalone"

    if mode == "trigger":
        if not base_url:
            raise SystemExit("APP_BASE_URL is required for --mode trigger.")
        result = run_trigger(base_url, bearer_secret, send_push=not args.no_push)
    else:
        result = run_standalone(send_push=not args.no_push)

    # Redact briefing content and push endpoint details for public GitHub Actions logs
    push_res = result.get("push_result") or {}
    safe_summary = {
        "briefing_id": result.get("briefing_id"),
        "date_key": result.get("date_key"),
        "model_used": result.get("model_used"),
        "storage_backend": result.get("storage_backend"),
        "push_sent": push_res.get("sent", 0) if isinstance(push_res, dict) else 0,
    }
    print(json.dumps(safe_summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
