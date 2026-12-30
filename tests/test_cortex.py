"""Automated verification suite for Cortex OOP MVC Phase 1 + Cloud Hosting Architecture."""

from __future__ import annotations

import io
import json
import urllib.error
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.database import CortexRepository, PostgresAdapter
from app.main import create_app
from app.services.connectors import (
    BaseConnector,
    CanvasUMConnector,
    EnableBankingConnector,
    GitLabUMConnector,
    ICloudCalendarConnector,
    MailSyncConnector,
)
from app.services.push_service import PushService
from scripts.run_briefing_job import run_trigger


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    keys = PushService.generate_vapid_keypair()
    db_file = tmp_path / "test_cortex.db"

    monkeypatch.setenv("API_TOKEN", "super-secret-bearer-token-2026")
    monkeypatch.setenv("APP_ACCESS_PIN", "")
    monkeypatch.setenv("APP_SECRET_KEY", "test-secret-key-0123456789abcdef")
    monkeypatch.setenv("CRON_SECRET", "test-cron-secret-xyz")
    monkeypatch.setenv("CORS_ORIGINS", "https://cortex.vercel.app")
    monkeypatch.setenv("COOKIE_SECURE", "false")
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    monkeypatch.setenv("VAPID_PUBLIC_KEY", keys["public_key"])
    monkeypatch.setenv("VAPID_PRIVATE_KEY", keys["private_key"])
    monkeypatch.setenv("VAPID_SUBJECT", "mailto:test@example.com")
    monkeypatch.setenv("REVOLUT_TAG", "testuser")
    monkeypatch.setenv("CLI_TOOLS_DIR", "")
    for var in (
        "GEMINI_API_KEY",
        "ICLOUD_EMAIL",
        "ICLOUD_APP_PASSWORD",
        "CANVAS_TOKEN",
        "CANVAS_ICS_URL",
        "GITLAB_TOKEN",
        "YAHOO_APP_PASSWORD",
        "GMAIL_EMAIL",
        "GMAIL_APP_PASSWORD",
        "ENABLE_BANKING_APP_ID",
        "ENABLE_BANKING_PRIVATE_KEY",
        "ENABLE_BANKING_PRIVATE_KEY_PEM",
        "ENABLE_BANKING_SESSIONS_PATH",
        "ENABLE_BANKING_SESSIONS_JSON",
    ):
        monkeypatch.setenv(var, "")

    return TestClient(create_app())


def test_oop_connector_hierarchy() -> None:
    connectors = [
        ICloudCalendarConnector(),
        CanvasUMConnector(),
        GitLabUMConnector(),
        MailSyncConnector(),
        EnableBankingConnector(),
    ]
    for conn in connectors:
        assert isinstance(conn, BaseConnector)
        assert conn.source_name


def test_pwa_views_and_static_assets(client: TestClient) -> None:
    r_index = client.get("/")
    assert r_index.status_code == 200
    assert "apple-mobile-web-app-capable" in r_index.text
    assert "/static/css/styles.css" in r_index.text
    assert "/static/js/config.js" in r_index.text
    assert "/static/js/app.js" in r_index.text
    assert "cold-start-banner" in r_index.text

    r_cfg = client.get("/static/js/config.js")
    assert r_cfg.status_code == 200
    assert "CORTEX_CONFIG" in r_cfg.text

    r_css = client.get("/static/css/styles.css")
    assert r_css.status_code == 200

    r_manifest = client.get("/manifest.json")
    assert r_manifest.status_code == 200
    manifest = r_manifest.json()
    assert manifest["display"] == "standalone"
    assert manifest["short_name"] == "Cortex"

    r_sw = client.get("/sw.js")
    assert r_sw.status_code == 200
    assert r_sw.headers.get("service-worker-allowed") == "/"
    assert "showNotification" in r_sw.text

    r_icon = client.get("/static/icons/apple-touch-icon.png")
    assert r_icon.status_code == 200
    assert r_icon.content[:8] == b"\x89PNG\r\n\x1a\n"


def test_bearer_token_auth_and_cors(client: TestClient) -> None:
    assert client.get("/api/status").status_code == 401
    assert client.get("/api/briefing").status_code == 401
    assert client.post("/api/push/test").status_code == 401

    bad = client.get("/api/status", headers={"Authorization": "Bearer wrong-token"})
    assert bad.status_code == 401

    ok = client.get(
        "/api/status",
        headers={
            "Authorization": "Bearer super-secret-bearer-token-2026",
            "Origin": "https://cortex.vercel.app",
        },
    )
    assert ok.status_code == 200
    assert ok.headers.get("access-control-allow-origin") == "https://cortex.vercel.app"
    body = ok.json()
    assert body["storage_backend"] == "sqlite"
    assert body["vapid_configured"] is True

    login = client.post(
        "/api/auth/login",
        json={"token": "super-secret-bearer-token-2026"},
    )
    assert login.status_code == 200
    assert "cortex_session=" in login.headers.get("set-cookie", "")
    assert "httponly" in login.headers.get("set-cookie", "").lower()


def test_push_subscription_lifecycle_and_test_push(client: TestClient) -> None:
    headers = {"Authorization": "Bearer super-secret-bearer-token-2026"}

    vapid = client.get("/api/push/vapid-public-key", headers=headers)
    assert vapid.status_code == 200
    assert vapid.json()["configured"] is True

    sub_payload = {
        "endpoint": "https://web.push.apple.com/test-endpoint-123",
        "keys": {
            "p256dh": "BEl62iUYgUivxIkv69yViEuiBIa-Ib9-SkvMeAtA3LFgDzkrxZJjSgSnfckjBJuBkr3qBUYIHBQFLXYp5Nksh8U",
            "auth": "tBHItJI5svbpez7KI4CCXg",
        },
    }
    sub_res = client.post("/api/push/subscribe", json=sub_payload, headers=headers)
    assert sub_res.status_code == 200
    assert sub_res.json()["devices_count"] == 1

    with patch.object(PushService, "send_single", return_value=(True, 201, "ok")) as mock_send:
        test_res = client.post("/api/push/test", json={}, headers=headers)
        assert test_res.status_code == 200
        assert test_res.json()["sent"] == 1
        assert test_res.json()["failed"] == 0
        mock_send.assert_called_once()

    with patch.object(PushService, "send_single", return_value=(False, 410, "Gone")):
        gone_res = client.post("/api/push/test", json={}, headers=headers)
        assert gone_res.status_code == 200
        assert gone_res.json()["removed"] == 1

    assert client.get("/api/status", headers=headers).json()["push_devices"] == 0


def test_briefing_generation_persistence_and_cron_bearer(client: TestClient) -> None:
    assert client.post("/api/cron/briefing").status_code == 401

    with patch.object(PushService, "send_single", return_value=(True, 201, "ok")):
        cron_res = client.post(
            "/api/cron/briefing",
            headers={"Authorization": "Bearer test-cron-secret-xyz"},
        )
    assert cron_res.status_code == 200
    data = cron_res.json()
    assert data["briefing_id"] >= 1
    assert data["storage_backend"] == "sqlite"
    assert data["model_used"] == "deterministic-fallback"

    b_res = client.get(
        "/api/briefing",
        headers={"Authorization": "Bearer super-secret-bearer-token-2026"},
    )
    assert b_res.status_code == 200
    assert b_res.json()["has_briefing"] is True
    payload = b_res.json()["briefing"]["payload"]
    assert set(payload.keys()) == {
        "icloud_calendar",
        "canvas_um",
        "gitlab_um",
        "mail_sync",
        "banking_eb",
    }
    for src in payload.values():
        assert src["status"] == "unconfigured"


def test_postgres_adapter_activation_via_database_url() -> None:
    fake_cursor = MagicMock()
    fake_cursor.__enter__.return_value = fake_cursor
    fake_cursor.fetchone.return_value = {"id": 42, "cnt": 1}

    fake_conn = MagicMock()
    fake_conn.__enter__.return_value = fake_conn
    fake_conn.cursor.return_value = fake_cursor

    with patch.object(PostgresAdapter, "_connect", return_value=fake_conn):
        repo = CortexRepository.from_config(
            db_path="unused.db",
            database_url="postgres://user:pass@ep-cool-neon.aws.neon.tech/neondb?sslmode=require",
        )
        assert repo.backend_type == "postgres"
        saved_id = repo.save_briefing(
            date_key="2026-12-30",
            generated_at="2026-12-30T07:30:00+00:00",
            title="Morning Briefing",
            summary_markdown="### Calendar\n- Test event",
            push_body="Test push",
            payload={},
            model_used="gemini-2.5-flash",
        )
        assert saved_id == 42
        assert repo.count_subscriptions() == 1


def test_render_cold_start_wakeup_and_transient_retry() -> None:
    class _FakeResp:
        def __init__(self, status: int, body: dict) -> None:
            self.status = status
            self._raw = json.dumps(body).encode("utf-8")

        def read(self) -> bytes:
            return self._raw

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    calls = {"health": 0, "cron": 0}

    def fake_urlopen(req, timeout=30):
        url = req.full_url
        if url.endswith("/healthz"):
            calls["health"] += 1
            if calls["health"] == 1:
                raise urllib.error.URLError("Render waking up")
            return _FakeResp(200, {"status": "ok"})
        calls["cron"] += 1
        if calls["cron"] == 1:
            raise urllib.error.HTTPError(
                url, 503, "Service Unavailable", {}, io.BytesIO(b"waking")
            )
        assert req.get_header("Authorization") == "Bearer test-cron-secret"
        return _FakeResp(200, {"briefing_id": 7, "model_used": "gemini-2.5-flash"})

    with patch("urllib.request.urlopen", side_effect=fake_urlopen):
        result = run_trigger(
            "https://cortex-backend.onrender.com",
            "test-cron-secret",
            send_push=True,
            wake_attempts=3,
            wake_delay=0.0,
            trigger_attempts=3,
            trigger_retry_delay=0.0,
        )

    assert calls["health"] == 2
    assert calls["cron"] == 2
    assert result["briefing_id"] == 7


def test_phase2_dashboard_overview_and_weekly_spending(client: TestClient) -> None:
    headers = {"Authorization": "Bearer super-secret-bearer-token-2026"}
    assert client.get("/api/dashboard/overview").status_code == 401

    fake_cal = {
        "events": [
            {
                "calendar": "University",
                "summary": "DACS Lecture",
                "start": "2026-12-30T10:00:00+01:00",
                "end": "2026-12-30T12:00:00+01:00",
                "all_day": False,
                "location": "UNS40",
            }
        ],
        "today_events": [
            {
                "calendar": "University",
                "summary": "DACS Lecture",
                "start": "2026-12-30T10:00:00+01:00",
                "end": "2026-12-30T12:00:00+01:00",
                "all_day": False,
            }
        ],
        "today_count": 1,
        "upcoming_count": 1,
    }
    fake_bank = {
        "accounts": [
            {"bank": "ING", "iban": "NL00INGB0001", "balances": [{"amount": "420.50", "currency": "EUR"}]}
        ],
        "recent_transactions": [
            {"date": "2026-12-29", "bank": "ING", "amount": "-12.50", "currency": "EUR", "counterparty": "Albert Heijn"},
            {"date": "2026-12-28", "bank": "ING", "amount": "-7.50", "currency": "EUR", "counterparty": "Coffee"},
            {"date": "2026-12-27", "bank": "Revolut", "amount": "+50.00", "currency": "EUR", "counterparty": "Friend"},
        ],
    }

    from app.models.connector import ConnectorResult

    with (
        patch.object(
            ICloudCalendarConnector,
            "fetch_summary",
            return_value=ConnectorResult(source="icloud_calendar", status="ok", data=fake_cal),
        ),
        patch.object(
            EnableBankingConnector,
            "fetch_summary",
            return_value=ConnectorResult(source="banking_eb", status="ok", data=fake_bank),
        ),
    ):
        resp = client.get("/api/dashboard/overview", headers=headers)

    assert resp.status_code == 200
    body = resp.json()
    assert body["calendar"]["status"] == "ok"
    assert body["calendar"]["upcoming_events"][0]["color"].startswith("#")
    assert body["finances"]["read_only"] is True
    assert body["finances"]["weekly_spending"] == {"EUR": 20.0}
    assert "university" in body


def test_phase2_approval_gated_calendar_creation_and_payment_qr(client: TestClient) -> None:
    headers = {"Authorization": "Bearer super-secret-bearer-token-2026"}

    # Unconfirmed write MUST be rejected (approval-gated rule)
    unconfirmed = client.post(
        "/api/dashboard/calendar/events",
        headers=headers,
        json={
            "summary": "Unconfirmed Meeting",
            "start_iso": "2026-12-30T14:00",
            "end_iso": "2026-12-30T15:00",
            "confirmed": False,
        },
    )
    assert unconfirmed.status_code == 400

    # Confirmed write delegates to ICloudCalendarConnector.create_event
    with patch.object(
        ICloudCalendarConnector,
        "create_event",
        return_value={
            "uid": "ev-123",
            "calendar": "Personal",
            "summary": "Confirmed Study",
            "start": "2026-12-30T14:00",
            "end": "2026-12-30T15:00",
        },
    ) as mock_create:
        ok = client.post(
            "/api/dashboard/calendar/events",
            headers=headers,
            json={
                "summary": "Confirmed Study",
                "start_iso": "2026-12-30T14:00",
                "end_iso": "2026-12-30T15:00",
                "calendar_name": "Personal",
                "confirmed": True,
            },
        )
        assert ok.status_code == 200
        assert ok.json()["created"] is True
        assert ok.json()["event"]["uid"] == "ev-123"
        mock_create.assert_called_once()

    # 1-tap Revolut.me QR generator
    qr_res = client.post(
        "/api/dashboard/payment-qr",
        headers=headers,
        json={"amount": 15.5, "currency": "EUR", "note": "Lunch", "mode": "revolut"},
    )
    assert qr_res.status_code == 200
    qr_body = qr_res.json()
    assert qr_body["url"] == "https://revolut.me/testuser/eur15.5/Lunch"
    assert qr_body["qr_data_url"].startswith("data:image/png;base64,")


def test_phase3_chat_history_fallback_and_approval_gate(client: TestClient) -> None:
    headers = {"Authorization": "Bearer super-secret-bearer-token-2026"}
    assert client.get("/api/chat/history").status_code == 401

    # Fallback Revolut link generation without Gemini API key
    res = client.post(
        "/api/chat/message",
        headers=headers,
        json={"message": "Create a 12.5 EUR Revolut link"},
    )
    assert res.status_code == 200
    body = res.json()
    assert "revolut.me/testuser/eur12.5" in body["reply"]["content"]
    assert "create_payment_link" in body["reply"]["tools_used"]

    # History persisted
    hist = client.get("/api/chat/history", headers=headers)
    assert hist.status_code == 200
    assert len(hist.json()["messages"]) == 2

    # Queue an approval-gated calendar action directly via ChatService tool dispatch
    from app.core.config import get_settings
    from app.core.database import CortexRepository
    from app.services.chat_service import ChatService

    settings = get_settings()
    repo = CortexRepository.from_config(db_path=settings.database_path, database_url=settings.database_url)
    svc = ChatService()
    proposed: list = []
    tools_used: list = []
    tools = svc._build_tool_dispatch(repo, proposed, tools_used)
    propose_fn = next(fn for fn in tools if fn.__name__ == "propose_calendar_event")
    queued = propose_fn("AI Exam Prep", "2026-12-31T10:00", "2026-12-31T11:30", "University")
    assert queued["status"] == "awaiting_user_approval"
    action_id = queued["action_id"]

    # Approving executes ICloudCalendarConnector.create_event
    with patch.object(
        ICloudCalendarConnector,
        "create_event",
        return_value={
            "uid": "chat-ev-1",
            "calendar": "University",
            "summary": "AI Exam Prep",
            "start": "2026-12-31T10:00",
            "end": "2026-12-31T11:30",
        },
    ) as mock_create:
        approve_res = client.post(
            "/api/chat/actions/resolve",
            headers=headers,
            json={"action_id": action_id, "approved": True},
        )
        assert approve_res.status_code == 200
        assert approve_res.json()["status"] == "executed"
        assert approve_res.json()["result"]["uid"] == "chat-ev-1"
        mock_create.assert_called_once()


def test_phase3_proactive_monitor_baseline_and_change_alert(client: TestClient) -> None:
    from app.models.connector import ConnectorResult

    cron_headers = {"Authorization": "Bearer test-cron-secret-xyz"}
    auth_headers = {"Authorization": "Bearer super-secret-bearer-token-2026"}
    assert client.post("/api/cron/monitor").status_code == 401

    initial_canvas = ConnectorResult(
        source="canvas_um",
        status="ok",
        data={
            "announcements": [{"context_code": "course_1", "title": "Welcome", "posted_at": "2026-12-29", "excerpt": "Hi"}],
            "upcoming": [],
        },
    )
    updated_canvas = ConnectorResult(
        source="canvas_um",
        status="ok",
        data={
            "announcements": [
                {"context_code": "course_1", "title": "Welcome", "posted_at": "2026-12-29", "excerpt": "Hi"},
                {"context_code": "course_1", "title": "Exam Room Changed", "posted_at": "2026-12-30", "excerpt": "Room B2"},
            ],
            "upcoming": [],
        },
    )

    # First run initializes baseline silently without firing a push
    with (
        patch.object(CanvasUMConnector, "fetch_summary", return_value=initial_canvas),
        patch.object(PushService, "broadcast") as mock_push,
    ):
        r1 = client.post("/api/cron/monitor", headers=cron_headers)
        assert r1.status_code == 200
        assert r1.json()["baseline_initialized"] is True
        assert r1.json()["changes_count"] == 0
        mock_push.assert_not_called()

    # Second run detects the new announcement and broadcasts a push
    with (
        patch.object(CanvasUMConnector, "fetch_summary", return_value=updated_canvas),
        patch.object(PushService, "broadcast", return_value={"sent": 1, "failed": 0, "removed": 0, "total": 1, "errors": []}) as mock_push,
    ):
        r2 = client.post("/api/cron/monitor", headers=cron_headers)
        assert r2.status_code == 200
        assert r2.json()["baseline_initialized"] is False
        assert r2.json()["changes_count"] == 1
        assert r2.json()["push_sent"] is True
        mock_push.assert_called_once()

    st = client.get("/api/monitors/status", headers=auth_headers)
    assert st.status_code == 200
    assert st.json()["initialized"] is True
    assert len(st.json()["recent_alerts"]) == 1
