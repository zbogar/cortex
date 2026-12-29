"""OOP Database Adapters (Supabase/Neon PostgreSQL + local SQLite fallback) & Repository."""

from __future__ import annotations

import datetime
import json
import sqlite3
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


def _utc_now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _normalize_postgres_url(url: str) -> str:
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql://" + cleaned[len("postgres://") :]
    return cleaned


class DatabaseAdapter(ABC):
    """Abstract persistence adapter implemented by PostgresAdapter and SqliteAdapter."""

    backend_type: str

    @abstractmethod
    def init_schema(self) -> None:
        ...

    @abstractmethod
    def upsert_subscription(
        self, endpoint: str, p256dh: str, auth: str, user_agent: str, now: str
    ) -> None:
        ...

    @abstractmethod
    def delete_subscription(self, endpoint: str) -> bool:
        ...

    @abstractmethod
    def list_subscriptions(self) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    def count_subscriptions(self) -> int:
        ...

    @abstractmethod
    def insert_briefing(
        self,
        date_key: str,
        generated_at: str,
        title: str,
        summary_markdown: str,
        push_body: str,
        payload_json: str,
        model_used: str,
    ) -> int:
        ...

    @abstractmethod
    def fetch_latest_briefing(self) -> dict[str, Any] | None:
        ...

    @abstractmethod
    def fetch_recent_briefings(self, limit: int) -> list[dict[str, Any]]:
        ...

    @abstractmethod
    def get_kv(self, key: str) -> str | None:
        ...

    @abstractmethod
    def set_kv(self, key: str, value_json: str, now: str) -> None:
        ...


class SqliteAdapter(DatabaseAdapter):
    """Zero-dependency local SQLite persistence adapter."""

    backend_type = "sqlite"

    def __init__(self, db_path: Path | str) -> None:
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.db_path), timeout=15)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA journal_mode=WAL;")
        return conn

    def init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS push_subscriptions (
                    endpoint TEXT PRIMARY KEY,
                    p256dh TEXT NOT NULL,
                    auth TEXT NOT NULL,
                    user_agent TEXT DEFAULT '',
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS briefings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date_key TEXT NOT NULL,
                    generated_at TEXT NOT NULL,
                    title TEXT NOT NULL,
                    summary_markdown TEXT NOT NULL,
                    push_body TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    model_used TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_briefings_generated_at
                    ON briefings(generated_at DESC);
                CREATE TABLE IF NOT EXISTS kv_state (
                    key TEXT PRIMARY KEY,
                    value_json TEXT NOT NULL,
                    updated_at TEXT NOT NULL
                );
                """
            )

    def upsert_subscription(
        self, endpoint: str, p256dh: str, auth: str, user_agent: str, now: str
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO push_subscriptions
                    (endpoint, p256dh, auth, user_agent, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(endpoint) DO UPDATE SET
                    p256dh = excluded.p256dh,
                    auth = excluded.auth,
                    user_agent = excluded.user_agent,
                    updated_at = excluded.updated_at
                """,
                (endpoint, p256dh, auth, user_agent, now, now),
            )

    def delete_subscription(self, endpoint: str) -> bool:
        with self._connect() as conn:
            cur = conn.execute(
                "DELETE FROM push_subscriptions WHERE endpoint = ?", (endpoint,)
            )
            return cur.rowcount > 0

    def list_subscriptions(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT endpoint, p256dh, auth, user_agent, created_at, updated_at "
                "FROM push_subscriptions ORDER BY updated_at DESC"
            ).fetchall()
        return [dict(r) for r in rows]

    def count_subscriptions(self) -> int:
        with self._connect() as conn:
            row = conn.execute("SELECT COUNT(*) AS cnt FROM push_subscriptions").fetchone()
            return int(row["cnt"]) if row else 0

    def insert_briefing(
        self,
        date_key: str,
        generated_at: str,
        title: str,
        summary_markdown: str,
        push_body: str,
        payload_json: str,
        model_used: str,
    ) -> int:
        with self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO briefings (
                    date_key, generated_at, title, summary_markdown,
                    push_body, payload_json, model_used
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (date_key, generated_at, title, summary_markdown, push_body, payload_json, model_used),
            )
            return int(cur.lastrowid)

    def fetch_latest_briefing(self) -> dict[str, Any] | None:
        with self._connect() as conn:
            row = conn.execute("SELECT * FROM briefings ORDER BY id DESC LIMIT 1").fetchone()
        return dict(row) if row else None

    def fetch_recent_briefings(self, limit: int) -> list[dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM briefings ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]

    def get_kv(self, key: str) -> str | None:
        with self._connect() as conn:
            row = conn.execute("SELECT value_json FROM kv_state WHERE key = ?", (key,)).fetchone()
        return str(row["value_json"]) if row else None

    def set_kv(self, key: str, value_json: str, now: str) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO kv_state (key, value_json, updated_at)
                VALUES (?, ?, ?)
                ON CONFLICT(key) DO UPDATE SET
                    value_json = excluded.value_json,
                    updated_at = excluded.updated_at
                """,
                (key, value_json, now),
            )


class PostgresAdapter(DatabaseAdapter):
    """Cloud PostgreSQL adapter for Supabase Free / Neon Free (`DATABASE_URL`)."""

    backend_type = "postgres"

    def __init__(self, database_url: str) -> None:
        self.database_url = _normalize_postgres_url(database_url)

    def _connect(self):
        try:
            import psycopg
            from psycopg.rows import dict_row
        except ImportError as exc:
            raise RuntimeError(
                "DATABASE_URL is configured for PostgreSQL, but 'psycopg' is not installed."
            ) from exc
        return psycopg.connect(self.database_url, row_factory=dict_row, connect_timeout=15)

    def init_schema(self) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS push_subscriptions (
                        endpoint TEXT PRIMARY KEY,
                        p256dh TEXT NOT NULL,
                        auth TEXT NOT NULL,
                        user_agent TEXT DEFAULT '',
                        created_at TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS briefings (
                        id BIGSERIAL PRIMARY KEY,
                        date_key TEXT NOT NULL,
                        generated_at TEXT NOT NULL,
                        title TEXT NOT NULL,
                        summary_markdown TEXT NOT NULL,
                        push_body TEXT NOT NULL,
                        payload_json TEXT NOT NULL,
                        model_used TEXT NOT NULL
                    )
                    """
                )
                cur.execute(
                    """
                    CREATE INDEX IF NOT EXISTS idx_briefings_generated_at
                        ON briefings(generated_at DESC)
                    """
                )
                cur.execute(
                    """
                    CREATE TABLE IF NOT EXISTS kv_state (
                        key TEXT PRIMARY KEY,
                        value_json TEXT NOT NULL,
                        updated_at TEXT NOT NULL
                    )
                    """
                )
            conn.commit()

    def upsert_subscription(
        self, endpoint: str, p256dh: str, auth: str, user_agent: str, now: str
    ) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO push_subscriptions
                        (endpoint, p256dh, auth, user_agent, created_at, updated_at)
                    VALUES (%s, %s, %s, %s, %s, %s)
                    ON CONFLICT (endpoint) DO UPDATE SET
                        p256dh = EXCLUDED.p256dh,
                        auth = EXCLUDED.auth,
                        user_agent = EXCLUDED.user_agent,
                        updated_at = EXCLUDED.updated_at
                    """,
                    (endpoint, p256dh, auth, user_agent, now, now),
                )
            conn.commit()

    def delete_subscription(self, endpoint: str) -> bool:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("DELETE FROM push_subscriptions WHERE endpoint = %s", (endpoint,))
                deleted = cur.rowcount > 0
            conn.commit()
            return deleted

    def list_subscriptions(self) -> list[dict[str, Any]]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT endpoint, p256dh, auth, user_agent, created_at, updated_at "
                    "FROM push_subscriptions ORDER BY updated_at DESC"
                )
                return list(cur.fetchall())

    def count_subscriptions(self) -> int:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT COUNT(*) AS cnt FROM push_subscriptions")
                row = cur.fetchone()
        return int(row["cnt"]) if row else 0

    def insert_briefing(
        self,
        date_key: str,
        generated_at: str,
        title: str,
        summary_markdown: str,
        push_body: str,
        payload_json: str,
        model_used: str,
    ) -> int:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO briefings (
                        date_key, generated_at, title, summary_markdown,
                        push_body, payload_json, model_used
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s)
                    RETURNING id
                    """,
                    (date_key, generated_at, title, summary_markdown, push_body, payload_json, model_used),
                )
                row = cur.fetchone()
            conn.commit()
            return int(row["id"]) if row else 0

    def fetch_latest_briefing(self) -> dict[str, Any] | None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM briefings ORDER BY id DESC LIMIT 1")
                row = cur.fetchone()
        return dict(row) if row else None

    def fetch_recent_briefings(self, limit: int) -> list[dict[str, Any]]:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM briefings ORDER BY id DESC LIMIT %s", (limit,))
                return [dict(r) for r in cur.fetchall()]

    def get_kv(self, key: str) -> str | None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT value_json FROM kv_state WHERE key = %s", (key,))
                row = cur.fetchone()
        return str(row["value_json"]) if row else None

    def set_kv(self, key: str, value_json: str, now: str) -> None:
        with self._connect() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO kv_state (key, value_json, updated_at)
                    VALUES (%s, %s, %s)
                    ON CONFLICT (key) DO UPDATE SET
                        value_json = EXCLUDED.value_json,
                        updated_at = EXCLUDED.updated_at
                    """,
                    (key, value_json, now),
                )
            conn.commit()


class CortexRepository:
    """High-level MVC Model repository delegating to PostgresAdapter or SqliteAdapter."""

    def __init__(self, adapter: DatabaseAdapter) -> None:
        self.adapter = adapter
        self.adapter.init_schema()

    @classmethod
    def from_config(cls, db_path: Path | str = "data/cortex.db", database_url: str = "") -> CortexRepository:
        if database_url and database_url.strip().startswith(("postgres://", "postgresql://")):
            return cls(PostgresAdapter(database_url))
        return cls(SqliteAdapter(db_path))

    @property
    def backend_type(self) -> str:
        return self.adapter.backend_type

    def upsert_subscription(
        self, endpoint: str, p256dh: str, auth: str, user_agent: str = ""
    ) -> dict[str, Any]:
        now = _utc_now_iso()
        ua = user_agent[:300]
        self.adapter.upsert_subscription(endpoint, p256dh, auth, ua, now)
        return {
            "endpoint": endpoint,
            "keys": {"p256dh": p256dh, "auth": auth},
            "user_agent": ua,
            "updated_at": now,
        }

    def delete_subscription(self, endpoint: str) -> bool:
        return self.adapter.delete_subscription(endpoint)

    def list_subscriptions(self) -> list[dict[str, Any]]:
        return [
            {
                "endpoint": r["endpoint"],
                "keys": {"p256dh": r["p256dh"], "auth": r["auth"]},
                "user_agent": r.get("user_agent", ""),
                "created_at": r["created_at"],
                "updated_at": r["updated_at"],
            }
            for r in self.adapter.list_subscriptions()
        ]

    def count_subscriptions(self) -> int:
        return self.adapter.count_subscriptions()

    def save_briefing(
        self,
        *,
        date_key: str,
        generated_at: str,
        title: str,
        summary_markdown: str,
        push_body: str,
        payload: dict[str, Any],
        model_used: str,
    ) -> int:
        return self.adapter.insert_briefing(
            date_key,
            generated_at,
            title,
            summary_markdown,
            push_body,
            json.dumps(payload, ensure_ascii=False),
            model_used,
        )

    def get_latest_briefing(self) -> dict[str, Any] | None:
        row = self.adapter.fetch_latest_briefing()
        return self._hydrate_briefing(row) if row else None

    def list_recent_briefings(self, limit: int = 7) -> list[dict[str, Any]]:
        clamped = max(1, min(int(limit), 30))
        return [self._hydrate_briefing(r) for r in self.adapter.fetch_recent_briefings(clamped)]

    def get_kv(self, key: str, default: Any = None) -> Any:
        raw = self.adapter.get_kv(key)
        if raw is None:
            return default
        try:
            return json.loads(raw)
        except Exception:
            return default

    def set_kv(self, key: str, value: Any) -> None:
        self.adapter.set_kv(key, json.dumps(value, ensure_ascii=False), _utc_now_iso())

    @staticmethod
    def _hydrate_briefing(row: dict[str, Any]) -> dict[str, Any]:
        try:
            payload = json.loads(row["payload_json"])
        except Exception:
            payload = {}
        return {
            "id": int(row["id"]),
            "date_key": row["date_key"],
            "generated_at": row["generated_at"],
            "title": row["title"],
            "summary_markdown": row["summary_markdown"],
            "push_body": row["push_body"],
            "payload": payload,
            "model_used": row["model_used"],
        }
