"""Generate fresh API token, VAPID Web Push keys, and security secrets for `.env`."""

from __future__ import annotations

import secrets
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.services.push_service import PushService


def main() -> None:
    keys = PushService.generate_vapid_keypair()
    api_token = secrets.token_urlsafe(32)
    app_secret = secrets.token_hex(32)
    cron_secret = secrets.token_hex(32)

    print("# Paste these into your local .env, Render Env Vars, and GitHub Secrets (NEVER commit!):")
    print(f"API_TOKEN={api_token}")
    print(f"APP_SECRET_KEY={app_secret}")
    print(f"CRON_SECRET={cron_secret}")
    print(f"VAPID_PUBLIC_KEY={keys['public_key']}")
    print(f"VAPID_PRIVATE_KEY={keys['private_key']}")


if __name__ == "__main__":
    main()
