"""Centralized OOP configuration loader for Cortex."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent


class ConfigLoader:
    """Loads `.env` files and environment variables without mutating existing env vars."""

    @staticmethod
    def parse_env_file(path: Path) -> dict[str, str]:
        values: dict[str, str] = {}
        if not path.is_file():
            return values
        with path.open("r", encoding="utf-8-sig") as f:
            for raw_line in f:
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                key, val = line.split("=", 1)
                key = key.strip().lstrip("\ufeff")
                val = val.strip()
                if len(val) >= 2 and (
                    (val[0] == '"' and val[-1] == '"')
                    or (val[0] == "'" and val[-1] == "'")
                ):
                    val = val[1:-1]
                values[key] = val
        return values

    @classmethod
    def bootstrap_dotenv(cls, dotenv_path: Path | None = None) -> None:
        target = dotenv_path or (PROJECT_ROOT / ".env")
        for key, val in cls.parse_env_file(target).items():
            if key not in os.environ or os.environ[key] == "":
                os.environ[key] = val

    @staticmethod
    def get_str(key: str, default: str = "") -> str:
        return os.environ.get(key, default).strip()

    @staticmethod
    def get_bool(key: str, default: bool = False) -> bool:
        raw = os.environ.get(key)
        if raw is None or raw == "":
            return default
        return raw.strip().lower() in ("1", "true", "yes", "on")

    @classmethod
    def get_list(cls, key: str) -> tuple[str, ...]:
        raw = cls.get_str(key, "")
        if not raw:
            return ()
        return tuple(item.strip().rstrip("/") for item in raw.split(",") if item.strip())


ConfigLoader.bootstrap_dotenv()


@dataclass(frozen=True)
class Settings:
    app_name: str
    app_timezone: str
    api_token: str
    app_access_pin: str
    app_secret_key: str
    cron_secret: str
    cors_origins: tuple[str, ...]
    cookie_secure: bool
    database_url: str
    database_path: Path
    cli_tools_dir: str
    vapid_public_key: str
    vapid_private_key: str
    vapid_subject: str
    gemini_api_key: str
    gemini_model: str
    demo_mode_enabled: bool = True

    @property
    def effective_api_token(self) -> str:
        return self.api_token or self.app_access_pin

    @property
    def uses_postgres(self) -> bool:
        return self.database_url.startswith(("postgres://", "postgresql://"))

    @classmethod
    def from_env(cls) -> Settings:
        db_raw = ConfigLoader.get_str("DATABASE_PATH", "data/cortex.db")
        db_path = Path(db_raw)
        if not db_path.is_absolute():
            db_path = PROJECT_ROOT / db_path

        return cls(
            app_name=ConfigLoader.get_str("APP_NAME", "Cortex"),
            app_timezone=ConfigLoader.get_str("APP_TIMEZONE", "Europe/Amsterdam"),
            api_token=ConfigLoader.get_str("API_TOKEN", ""),
            app_access_pin=ConfigLoader.get_str("APP_ACCESS_PIN", ""),
            app_secret_key=ConfigLoader.get_str("APP_SECRET_KEY", ""),
            cron_secret=ConfigLoader.get_str("CRON_SECRET", ""),
            cors_origins=ConfigLoader.get_list("CORS_ORIGINS"),
            cookie_secure=ConfigLoader.get_bool("COOKIE_SECURE", False),
            database_url=ConfigLoader.get_str("DATABASE_URL", ""),
            database_path=db_path,
            cli_tools_dir=ConfigLoader.get_str("CLI_TOOLS_DIR", ""),
            vapid_public_key=ConfigLoader.get_str("VAPID_PUBLIC_KEY", ""),
            vapid_private_key=ConfigLoader.get_str("VAPID_PRIVATE_KEY", ""),
            vapid_subject=ConfigLoader.get_str("VAPID_SUBJECT", "mailto:you@example.com"),
            gemini_api_key=ConfigLoader.get_str("GEMINI_API_KEY", ""),
            gemini_model=ConfigLoader.get_str("GEMINI_MODEL", "gemini-2.5-flash"),
            demo_mode_enabled=ConfigLoader.get_bool("DEMO_MODE_ENABLED", True),
        )


def get_settings() -> Settings:
    return Settings.from_env()
