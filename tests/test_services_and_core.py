"""Unit & integration tests for Cortex services, auth security, Postgres CRUD, and controllers."""

from __future__ import annotations

import datetime
import json
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.core.database import CortexRepository, PostgresAdapter
from app.main import create_app
from app.models.connector import ConnectorResult
from app.services.briefing_service import BriefingService
from app.services.chat_service import ChatService
from app.services.connectors import (
    CanvasUMConnector,
    EnableBankingConnector,
    GitLabUMConnector,
    ICloudCalendarConnector,
    MailSyncConnector,
)
from app.services.push_service import PushService


@pytest.fixture()
def app_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    keys = PushService.generate_vapid_keypair()
    monkeypatch.setenv("API_TOKEN", "test-api-token-2026")
    monkeypatch.setenv("APP_ACCESS_PIN", "")
    monkeypatch.setenv("APP_SECRET_KEY", "test-cookie-secret-key-2026")
    monkeypatch.setenv("CRON_SECRET", "test-cron-secret-2026")
    monkeypatch.setenv("CORS_ORIGINS", "")
    monkeypatch.setenv("COOKIE_SECURE", "false")
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "services_test.db"))
    monkeypatch.setenv("VAPID_PUBLIC_KEY", keys["public_key"])
    monkeypatch.setenv("VAPID_PRIVATE_KEY", keys["private_key"])
    monkeypatch.setenv("VAPID_SUBJECT", "mailto:test@example.com")
    monkeypatch.setenv("CLI_TOOLS_DIR", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("DEFAULT_NAME", "Zoltan Bogar")
    monkeypatch.setenv("DEFAULT_EUR_IBAN", "NL91INGB0001234567")
    monkeypatch.setenv("DEFAULT_EUR_BIC", "INGBNL2A")
    return TestClient(create_app())


def test_briefing_service_rich_fallback_and_mocked_gemini(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    svc = BriefingService()
    now = datetime.datetime(2026, 12, 30, 8, 30, tzinfo=datetime.UTC)
    snapshot = {
        "icloud_calendar": {
            "status": "ok",
            "data": {
                "today_events": [{"start": "2026-12-30T10:00:00+01:00", "summary": "DACS Lab", "calendar": "Uni"}],
                "events": [{"start": "2026-12-30T10:00:00+01:00", "summary": "DACS Lab", "calendar": "Uni"}],
            },
        },
        "canvas_um": {
            "status": "ok",
            "data": {
                "upcoming": [{"title": "Assignment 4", "due_at": "2026-12-31T23:59"}],
                "announcements": [{"title": "Exam Room B2"}],
            },
        },
        "gitlab_um": {
            "status": "ok",
            "data": {"open_issues": [{"iid": 5, "title": "Tune random forest"}]},
        },
        "mail_sync": {
            "status": "ok",
            "data": {
                "total_unread": 1,
                "gmail_maastricht_unread": [{"subject": "Grades posted", "from": "UM"}],
                "gmail_inbox_unread": [],
                "yahoo_unread": [],
            },
        },
        "banking_eb": {
            "status": "ok",
            "data": {"accounts": [{"bank": "ING", "balances": [{"amount": "450.00", "currency": "EUR"}]}]},
        },
    }

    title, md, push = svc._build_fallback_summary(snapshot, now)
    assert "2026-12-30" in title
    assert "DACS Lab" in md
    assert "Assignment 4" in md
    assert "Exam Room B2" in md
    assert "#5 Tune random forest" in md
    assert "Grades posted" in md
    assert "ING" in md
    assert "Calendar: 1 today" in push

    # Mocked Gemini JSON response path
    monkeypatch.setenv("GEMINI_API_KEY", "fake-gemini-key")
    settings = get_settings()

    fake_resp = MagicMock()
    fake_resp.text = json.dumps({
        "title": "AI Morning Briefing",
        "summary_markdown": "### Calendar\n- DACS Lab at 10:00",
        "push_body": "DACS Lab at 10:00 + 1 Canvas deadline.",
    })
    fake_genai_client = MagicMock()
    fake_genai_client.models.generate_content.return_value = fake_resp

    fake_google = types.ModuleType("google")
    fake_genai = types.ModuleType("google.genai")
    fake_genai.Client = MagicMock(return_value=fake_genai_client)
    fake_genai_types = types.ModuleType("google.genai.types")
    fake_genai_types.GenerateContentConfig = MagicMock()
    fake_genai.types = fake_genai_types
    fake_google.genai = fake_genai

    with patch.dict(
        sys.modules,
        {"google": fake_google, "google.genai": fake_genai, "google.genai.types": fake_genai_types},
    ):
        g_title, g_md, _g_push, g_model = svc.summarize_with_gemini(snapshot, settings, now)
        assert g_title == "AI Morning Briefing"
        assert "DACS Lab" in g_md
        assert g_model == settings.gemini_model

        # Exception in Gemini falls back cleanly
        fake_genai_client.models.generate_content.side_effect = RuntimeError("quota")
        _, _, _, fb_model = svc.summarize_with_gemini(snapshot, settings, now)
        assert fb_model == "deterministic-fallback"


def test_chat_service_fallbacks_gemini_and_action_rejection(
    app_client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    headers = {"Authorization": "Bearer test-api-token-2026"}

    cal_ok = ConnectorResult(
        source="icloud_calendar",
        status="ok",
        data={"events": [{"start": "2026-12-30T11:00", "summary": "Tutorial", "calendar": "Uni"}]},
    )
    canvas_ok = ConnectorResult(
        source="canvas_um",
        status="ok",
        data={"upcoming": [{"title": "Quiz 2", "due_at": "2026-12-31T18:00"}], "announcements": []},
    )
    git_ok = ConnectorResult(
        source="gitlab_um",
        status="ok",
        data={"open_issues": [{"iid": 3, "title": "Add tests"}]},
    )
    mail_ok = ConnectorResult(source="mail_sync", status="ok", data={"total_unread": 4})
    bank_ok = ConnectorResult(
        source="banking_eb",
        status="ok",
        data={"accounts": [{"bank": "Revolut", "balances": [{"amount": "88.00", "currency": "EUR"}]}]},
    )

    with (
        patch.object(ICloudCalendarConnector, "fetch_summary", return_value=cal_ok),
        patch.object(CanvasUMConnector, "fetch_summary", return_value=canvas_ok),
        patch.object(GitLabUMConnector, "fetch_summary", return_value=git_ok),
        patch.object(MailSyncConnector, "fetch_summary", return_value=mail_ok),
        patch.object(EnableBankingConnector, "fetch_summary", return_value=bank_ok),
    ):
        for prompt, expected in (
            ("What is on my calendar today?", "Tutorial"),
            ("Any Canvas deadlines or GitLab issues?", "Quiz 2"),
            ("Check my unread emails", "4"),
            ("Show my bank balance", "88.00 EUR"),
            ("Hello random question", "GEMINI_API_KEY"),
        ):
            r = app_client.post("/api/chat/message", headers=headers, json={"message": prompt})
            assert r.status_code == 200
            assert expected in r.json()["reply"]["content"]

    # Rejecting a pending action & resolving an unknown action_id (404)
    settings = get_settings()
    repo = CortexRepository.from_config(db_path=settings.database_path, database_url="")
    svc = ChatService()
    proposed: list = []
    tools_used: list = []
    tools = svc._build_tool_dispatch(repo, proposed, tools_used)
    propose_fn = next(fn for fn in tools if fn.__name__ == "propose_calendar_event")
    queued = propose_fn("Cancel Me", "2026-12-31T10:00", "2026-12-31T11:00")

    rej = app_client.post(
        "/api/chat/actions/resolve",
        headers=headers,
        json={"action_id": queued["action_id"], "approved": False},
    )
    assert rej.status_code == 200
    assert rej.json()["status"] == "rejected"

    missing = app_client.post(
        "/api/chat/actions/resolve",
        headers=headers,
        json={"action_id": "nonexistent-id", "approved": True},
    )
    assert missing.status_code == 404

    cleared = app_client.delete("/api/chat/history", headers=headers)
    assert cleared.status_code == 200
    assert cleared.json()["cleared"] is True


def test_monitor_service_gitlab_deadline_and_incoming_bank_alerts(
    app_client: TestClient,
) -> None:
    headers = {"Authorization": "Bearer test-api-token-2026"}

    empty_canvas = ConnectorResult(source="canvas_um", status="ok", data={"announcements": [], "upcoming": []})
    empty_git = ConnectorResult(source="gitlab_um", status="ok", data={"project": {"path": "dacs/p1"}, "open_issues": []})
    empty_bank = ConnectorResult(source="banking_eb", status="ok", data={"recent_transactions": []})

    with (
        patch.object(CanvasUMConnector, "fetch_summary", return_value=empty_canvas),
        patch.object(GitLabUMConnector, "fetch_summary", return_value=empty_git),
        patch.object(EnableBankingConnector, "fetch_summary", return_value=empty_bank),
    ):
        r1 = app_client.post("/api/monitors/run?send_push=false", headers=headers)
        assert r1.status_code == 200
        assert r1.json()["baseline_initialized"] is True

    new_canvas = ConnectorResult(
        source="canvas_um",
        status="ok",
        data={"announcements": [], "upcoming": [{"course": "AI", "title": "Final Paper", "due_at": "2027-01-15"}]},
    )
    new_git = ConnectorResult(
        source="gitlab_um",
        status="ok",
        data={"project": {"path": "dacs/p1"}, "open_issues": [{"iid": 42, "title": "Release v1"}]},
    )
    new_bank = ConnectorResult(
        source="banking_eb",
        status="ok",
        data={
            "recent_transactions": [
                {"bank": "ING", "date": "2026-12-30", "amount": "-9.50", "currency": "EUR", "counterparty": "Shop"},
                {"bank": "Revolut", "date": "2026-12-30", "amount": "+120.00", "currency": "EUR", "counterparty": "Alex"},
            ]
        },
    )

    with (
        patch.object(CanvasUMConnector, "fetch_summary", return_value=new_canvas),
        patch.object(GitLabUMConnector, "fetch_summary", return_value=new_git),
        patch.object(EnableBankingConnector, "fetch_summary", return_value=new_bank),
    ):
        r2 = app_client.post("/api/monitors/run?send_push=false", headers=headers)
        assert r2.status_code == 200
        body = r2.json()
        assert body["changes_count"] == 3
        sources = {c["source"] for c in body["changes"]}
        assert sources == {"canvas_deadline", "gitlab_issue", "bank_incoming"}


def test_push_service_send_single_and_controller_edges(app_client: TestClient) -> None:
    svc = PushService()
    assert svc.normalize_private_key("-----BEGIN KEY-----\\nabc\\n-----END KEY-----").count("\n") == 2

    sub = {"endpoint": "https://push.example/1", "keys": {"p256dh": "x" * 20, "auth": "y" * 10}}
    ok, code, detail = svc.send_single(sub, {"title": "Hi"}, vapid_private_key="", vapid_subject="mailto:a@b.c")
    assert ok is False
    assert "not configured" in detail

    class _FakeWebPushError(Exception):
        def __init__(self) -> None:
            self.response = types.SimpleNamespace(status_code=410)

    fake_pywebpush = types.SimpleNamespace(
        WebPushException=_FakeWebPushError,
        webpush=MagicMock(return_value=types.SimpleNamespace(status_code=201)),
    )
    with patch.dict(sys.modules, {"pywebpush": fake_pywebpush}):
        ok, code, _ = svc.send_single(sub, {"title": "Hi"}, vapid_private_key="priv", vapid_subject="mailto:a@b.c")
        assert ok is True
        assert code == 201

        fake_pywebpush.webpush.side_effect = _FakeWebPushError()
        ok2, code2, _ = svc.send_single(sub, {"title": "Hi"}, vapid_private_key="priv", vapid_subject="mailto:a@b.c")
        assert ok2 is False
        assert code2 == 410

    headers = {"Authorization": "Bearer test-api-token-2026"}
    unsub = app_client.post("/api/push/unsubscribe", headers=headers, json={"endpoint": "https://push.example/1"})
    assert unsub.status_code == 200
    assert unsub.json()["removed"] is False


def test_auth_rate_limit_logout_cron_header_and_controller_routes(app_client: TestClient) -> None:
    # Public healthz + auth/me
    assert app_client.get("/healthz").json()["status"] == "ok"
    assert app_client.get("/api/auth/me").json()["authenticated"] is False

    # Valid login sets cookie, then /api/auth/me is authenticated, then logout clears it
    login_ok = app_client.post("/api/auth/login", json={"token": "test-api-token-2026"})
    assert login_ok.status_code == 200
    assert app_client.get("/api/auth/me").json()["authenticated"] is True
    assert app_client.post("/api/auth/logout").json()["authenticated"] is False

    # X-Cron-Secret header works on cron endpoints
    cron_r = app_client.post(
        "/api/cron/briefing?send_push=false",
        headers={"X-Cron-Secret": "test-cron-secret-2026"},
    )
    assert cron_r.status_code == 200

    # Briefing refresh & history + Dashboard calendars + SEPA QR + invalid event time
    headers = {"Authorization": "Bearer test-api-token-2026"}
    assert app_client.post("/api/briefing/refresh?notify=true", headers=headers).status_code == 200
    hist = app_client.get("/api/briefing/history?limit=5", headers=headers)
    assert hist.status_code == 200
    assert len(hist.json()["items"]) >= 2

    assert app_client.get("/api/dashboard/calendars", headers=headers).status_code == 200

    sepa_ok = app_client.post(
        "/api/dashboard/payment-qr",
        headers=headers,
        json={"amount": 20.0, "currency": "EUR", "note": "Rent", "mode": "sepa"},
    )
    assert sepa_ok.status_code == 200
    assert sepa_ok.json()["qr_data_url"].startswith("data:image/png;base64,")

    sepa_bad = app_client.post(
        "/api/dashboard/payment-qr",
        headers=headers,
        json={"amount": 20.0, "currency": "HUF", "note": "Bad", "mode": "sepa"},
    )
    assert sepa_bad.status_code == 400

    bad_time = app_client.post(
        "/api/dashboard/calendar/events",
        headers=headers,
        json={
            "summary": "Inverted",
            "start_iso": "2026-12-30T16:00",
            "end_iso": "2026-12-30T15:00",
            "confirmed": True,
        },
    )
    assert bad_time.status_code == 400

    # Brute-force rate limit triggers 429 after 10 failures
    for _ in range(10):
        bad = app_client.post("/api/auth/login", json={"token": "wrong-secret"})
        assert bad.status_code == 401
    locked = app_client.post("/api/auth/login", json={"token": "wrong-secret"})
    assert locked.status_code == 429


def test_postgres_adapter_full_crud_methods() -> None:
    fake_cursor = MagicMock()
    fake_cursor.__enter__.return_value = fake_cursor
    fake_cursor.rowcount = 1
    fake_cursor.fetchall.return_value = [
        {
            "endpoint": "https://push.apple/1",
            "p256dh": "k1",
            "auth": "a1",
            "user_agent": "iOS",
            "created_at": "2026-12-30T00:00:00Z",
            "updated_at": "2026-12-30T00:00:00Z",
        }
    ]
    fake_cursor.fetchone.side_effect = [
        {"value_json": '{"ok": true}'},
        {
            "id": 9,
            "date_key": "2026-12-30",
            "generated_at": "2026-12-30T07:30:00Z",
            "title": "Morning Briefing",
            "summary_markdown": "Hi",
            "push_body": "Hi",
            "payload_json": "{}",
            "model_used": "gemini-2.5-flash",
        },
    ]

    fake_conn = MagicMock()
    fake_conn.__enter__.return_value = fake_conn
    fake_conn.cursor.return_value = fake_cursor

    with patch.object(PostgresAdapter, "_connect", return_value=fake_conn):
        repo = CortexRepository.from_config(
            db_path="unused.db",
            database_url="postgresql://user:pass@ep-test.neon.tech/neondb?sslmode=require",
        )
        repo.upsert_subscription("https://push.apple/1", "k1", "a1", "iOS")
        assert len(repo.list_subscriptions()) == 1
        assert repo.delete_subscription("https://push.apple/1") is True
        repo.set_kv("monitor:state", {"initialized": True})
        assert repo.get_kv("monitor:state") == {"ok": True}
        latest = repo.get_latest_briefing()
        assert latest is not None and latest["id"] == 9


def test_security_hardening_cron_scope_ssrf_headers_and_urls(app_client: TestClient) -> None:
    from app.core.security import auth_manager
    from app.services.connectors.base import BaseConnector

    auth_manager._failed_logins.clear()

    # 1. CRON_SECRET must NOT grant interactive access to personal endpoints
    cron_bearer = {"Authorization": "Bearer test-cron-secret-2026"}
    assert app_client.get("/api/status", headers=cron_bearer).status_code == 401
    assert app_client.get("/api/dashboard/overview", headers=cron_bearer).status_code == 401
    assert app_client.get("/api/chat/history", headers=cron_bearer).status_code == 401

    # 2. Security headers are present on responses and wildcard CORS is NOT emitted
    res = app_client.get("/healthz")
    assert res.headers.get("x-content-type-options") == "nosniff"
    assert res.headers.get("x-frame-options") == "DENY"
    assert res.headers.get("referrer-policy") == "no-referrer"
    assert "access-control-allow-origin" not in res.headers

    # 3. Auto-Secure session cookie when behind HTTPS proxy
    https_login = app_client.post(
        "/api/auth/login",
        json={"token": "test-api-token-2026"},
        headers={"X-Forwarded-Proto": "https"},
    )
    assert https_login.status_code == 200
    assert "secure" in https_login.headers.get("set-cookie", "").lower()

    # 4. Non-positive session TTL is rejected
    with pytest.raises(ValueError):
        auth_manager.create_session_token(get_settings(), ttl_seconds=0)

    # 5. SSRF & javascript: URI blocked on Web Push endpoints
    api_headers = {"Authorization": "Bearer test-api-token-2026"}
    valid_keys = {"p256dh": "x" * 24, "auth": "y" * 12}
    for bad_endpoint in (
        "http://web.push.apple.com/insecure",
        "https://localhost/push",
        "https://127.0.0.1/push",
        "https://169.254.169.254/latest/meta-data/",
        "https://10.0.0.1/internal",
    ):
        r = app_client.post(
            "/api/push/subscribe",
            headers=api_headers,
            json={"endpoint": bad_endpoint, "keys": valid_keys},
        )
        assert r.status_code == 422

    bad_url_push = app_client.post(
        "/api/push/test",
        headers=api_headers,
        json={"url": "javascript:alert(1)"},
    )
    assert bad_url_push.status_code == 422

    # 6. Outbound connector URL validator blocks file:// and http:// by default
    assert BaseConnector.validate_http_url("https://canvas.maastrichtuniversity.nl/api")
    for bad_url in ("file:///etc/passwd", "http://canvas.maastrichtuniversity.nl", "ftp://example.com"):
        with pytest.raises(ValueError):
            BaseConnector.validate_http_url(bad_url)
