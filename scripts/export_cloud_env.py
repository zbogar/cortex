"""Export merged local `.env` + `CLI_TOOLS_DIR` secrets into a gitignored `.env.cloud.local`
ready for Render's "Add from .env" bulk paste (NEVER commit the output file!)."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.core.config import ConfigLoader
from app.services.connectors import (
    CanvasUMConnector,
    EnableBankingConnector,
    GitLabUMConnector,
    ICloudCalendarConnector,
    MailSyncConnector,
)


def build_cloud_env() -> dict[str, str]:
    ConfigLoader.bootstrap_dotenv()
    out: dict[str, str] = {
        "APP_NAME": os.environ.get("APP_NAME", "Cortex"),
        "APP_TIMEZONE": os.environ.get("APP_TIMEZONE", "Europe/Amsterdam"),
        "COOKIE_SECURE": "true",
        "API_TOKEN": os.environ.get("API_TOKEN", ""),
        "APP_SECRET_KEY": os.environ.get("APP_SECRET_KEY", ""),
        "CRON_SECRET": os.environ.get("CRON_SECRET", ""),
        "CORS_ORIGINS": "",
        "DATABASE_URL": os.environ.get("DATABASE_URL", ""),
        "VAPID_PUBLIC_KEY": os.environ.get("VAPID_PUBLIC_KEY", ""),
        "VAPID_PRIVATE_KEY": os.environ.get("VAPID_PRIVATE_KEY", ""),
        "VAPID_SUBJECT": os.environ.get("VAPID_SUBJECT", "mailto:you@example.com"),
        "GEMINI_API_KEY": os.environ.get("GEMINI_API_KEY", ""),
        "GEMINI_MODEL": os.environ.get("GEMINI_MODEL", "gemini-2.5-flash"),
    }

    for conn in (
        ICloudCalendarConnector(),
        CanvasUMConnector(),
        GitLabUMConnector(),
        MailSyncConnector(),
    ):
        for k, v in conn.load_config().items():
            if v:
                out[k] = v

    eb = EnableBankingConnector()
    eb_cfg = eb.load_config()
    for k in (
        "ENABLE_BANKING_APP_ID",
        "REVOLUT_TAG",
        "DEFAULT_NAME",
        "DEFAULT_EUR_IBAN",
        "DEFAULT_EUR_BIC",
        "DEFAULT_HUF_IBAN",
        "DEFAULT_HUF_BIC",
    ):
        if eb_cfg.get(k):
            out[k] = eb_cfg[k]

    pem_bytes = eb._load_private_key_bytes(eb_cfg)
    if pem_bytes:
        out["ENABLE_BANKING_PRIVATE_KEY_PEM"] = pem_bytes.decode("utf-8").strip().replace("\r\n", "\n").replace("\n", "\\n")

    sessions = eb.load_sessions(eb_cfg)
    if sessions:
        out["ENABLE_BANKING_SESSIONS_JSON"] = json.dumps(
            {"accounts": sessions}, ensure_ascii=False, separators=(",", ":")
        )

    return out


def main() -> None:
    target = PROJECT_ROOT / ".env.cloud.local"
    merged = build_cloud_env()
    lines = [
        "# Generated for Render 'Add from .env' — GITIGNORED, NEVER COMMIT!",
        "# Fill in DATABASE_URL (Neon/Supabase) and optional GEMINI_API_KEY before pasting.",
    ]
    for key, val in merged.items():
        if any(ch in val for ch in (" ", "#", '"')) or key == "ENABLE_BANKING_SESSIONS_JSON":
            escaped = val.replace("\\", "\\\\").replace('"', '\\"')
            lines.append(f'{key}="{escaped}"')
        else:
            lines.append(f"{key}={val}")
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    present = [k for k, v in merged.items() if v]
    missing = [k for k, v in merged.items() if not v]
    print(f"Wrote {target.name} ({len(present)} populated keys, {len(missing)} empty placeholders).")
    print("Empty keys to fill in cloud:", ", ".join(missing))


if __name__ == "__main__":
    main()
