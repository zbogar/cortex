"""Security isolation & functional tests for Read-Only Portfolio Demo Mode."""

from __future__ import annotations

from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.core.database import CortexRepository
from app.core.security import auth_manager
from app.main import create_app
from app.services.connectors import (
    CanvasUMConnector,
    EnableBankingConnector,
    GitLabUMConnector,
    ICloudCalendarConnector,
    MailSyncConnector,
)
from app.services.push_service import PushService


@pytest.fixture()
def demo_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[TestClient, Path]:
    auth_manager._failed_logins.clear()
    keys = PushService.generate_vapid_keypair()
    db_file = tmp_path / "demo_isolation.db"

    monkeypatch.setenv("API_TOKEN", "owner-real-secret-token-2026")
    monkeypatch.setenv("APP_ACCESS_PIN", "")
    monkeypatch.setenv("APP_SECRET_KEY", "cookie-signing-secret-2026-xyz")
    monkeypatch.setenv("CRON_SECRET", "cron-secret-2026-xyz")
    monkeypatch.setenv("DEMO_MODE_ENABLED", "true")
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.setenv("DATABASE_PATH", str(db_file))
    monkeypatch.setenv("VAPID_PUBLIC_KEY", keys["public_key"])
    monkeypatch.setenv("VAPID_PRIVATE_KEY", keys["private_key"])
    monkeypatch.setenv("CLI_TOOLS_DIR", "")
    monkeypatch.setenv("GEMINI_API_KEY", "")

    # Seed real private owner records in SQLite that MUST NEVER leak to Demo Mode
    repo = CortexRepository.from_config(db_path=db_file, database_url="")
    repo.save_briefing(
        date_key="2026-12-30",
        generated_at="2026-12-30T07:30:00+00:00",
        title="PRIVATE-OWNER-BRIEFING",
        summary_markdown="TOP-SECRET-PERSONAL-IBAN-999",
        push_body="PRIVATE-PUSH",
        payload={},
        model_used="gemini-2.5-flash",
    )
    repo.set_kv("chat:history", [{"id": "1", "role": "user", "content": "PRIVATE-MEDICAL-NOTE"}])
    repo.upsert_subscription("https://web.push.apple.com/owner-real-device", "k" * 24, "a" * 12)

    return TestClient(create_app()), db_file


def test_demo_mode_full_isolation_zero_leakage_and_owner_guards(
    demo_client: tuple[TestClient, Path],
) -> None:
    client, db_file = demo_client

    # 1. Start demo session (no owner token needed)
    demo_res = client.post("/api/auth/demo")
    assert demo_res.status_code == 200
    body = demo_res.json()
    assert body["authenticated"] is True
    assert body["mode"] == "demo"
    demo_token = body["demo_token"]
    assert demo_token.startswith("v2.demo.")

    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.json()["authenticated"] is True
    assert me.json()["mode"] == "demo"

    # 2. Demo session MUST NEVER invoke live connectors or leak seeded owner secrets
    with (
        patch.object(ICloudCalendarConnector, "fetch_summary", side_effect=AssertionError("live cal called")),
        patch.object(ICloudCalendarConnector, "create_event", side_effect=AssertionError("live cal write")),
        patch.object(CanvasUMConnector, "fetch_summary", side_effect=AssertionError("live canvas called")),
        patch.object(GitLabUMConnector, "fetch_summary", side_effect=AssertionError("live gitlab called")),
        patch.object(MailSyncConnector, "fetch_summary", side_effect=AssertionError("live mail called")),
        patch.object(EnableBankingConnector, "fetch_summary", side_effect=AssertionError("live bank called")),
    ):
        responses = [
            client.get("/api/status"),
            client.get("/api/briefing"),
            client.post("/api/briefing/refresh"),
            client.get("/api/briefing/history"),
            client.get("/api/dashboard/overview"),
            client.get("/api/dashboard/calendars"),
            client.post(
                "/api/dashboard/calendar/events",
                json={
                    "summary": "Portfolio Review",
                    "start_iso": "2026-12-31T10:00",
                    "end_iso": "2026-12-31T11:00",
                    "confirmed": True,
                },
            ),
            client.post(
                "/api/dashboard/payment-qr",
                json={"amount": 10, "currency": "EUR", "note": "Coffee", "mode": "revolut"},
            ),
            client.post(
                "/api/dashboard/payment-qr",
                json={"amount": 15, "currency": "EUR", "note": "Rent", "mode": "sepa"},
            ),
            client.get("/api/chat/history"),
            client.post("/api/chat/message", json={"message": "Show my calendar and bank balances"}),
            client.post("/api/chat/message", json={"message": "Check Canvas deadlines"}),
            client.post("/api/chat/message", json={"message": "Create a 12 EUR Revolut link"}),
            client.post("/api/chat/message", json={"message": "Check bank balance"}),
            client.post("/api/chat/message", json={"message": "Hello"}),
            client.post(
                "/api/chat/actions/resolve",
                json={"action_id": "demo-cal-01", "approved": True},
            ),
            client.delete("/api/chat/history"),
            client.get("/api/monitors/status"),
            client.post("/api/monitors/run?send_push=true"),
        ]

    for resp in responses:
        assert resp.status_code == 200
        raw = resp.text
        assert "TOP-SECRET-PERSONAL-IBAN-999" not in raw
        assert "PRIVATE-OWNER-BRIEFING" not in raw
        assert "PRIVATE-MEDICAL-NOTE" not in raw
        assert "owner-real-device" not in raw

    # Verify demo QR uses demo tag, never personal tag
    qr_demo = client.post(
        "/api/dashboard/payment-qr",
        json={"amount": 10, "currency": "EUR", "note": "Demo", "mode": "revolut"},
    ).json()
    assert "revolut.me/cortex-demo/" in qr_demo["url"]

    # Verify real owner DB state was NOT cleared or mutated by demo DELETE /api/chat/history
    repo = CortexRepository.from_config(db_path=db_file, database_url="")
    assert repo.get_kv("chat:history")[0]["content"] == "PRIVATE-MEDICAL-NOTE"

    # 3. Demo session MUST be blocked (403) on push management & cron triggers
    assert client.get("/api/push/vapid-public-key").status_code == 403
    assert client.post(
        "/api/push/subscribe",
        json={
            "endpoint": "https://web.push.apple.com/attacker-device",
            "keys": {"p256dh": "x" * 24, "auth": "y" * 12},
        },
    ).status_code == 403
    assert client.post(
        "/api/push/unsubscribe",
        json={"endpoint": "https://web.push.apple.com/owner-real-device"},
    ).status_code == 403
    assert client.post("/api/push/test", json={}).status_code == 403
    assert client.post("/api/cron/briefing").status_code == 403
    assert client.post("/api/cron/monitor").status_code == 403


def test_demo_mode_kill_switch_disables_login_and_invalidates_demo_tokens(
    demo_client: tuple[TestClient, Path],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, _ = demo_client
    demo_token = client.post("/api/auth/demo").json()["demo_token"]
    assert client.get("/api/status", headers={"Authorization": f"Bearer {demo_token}"}).status_code == 200

    # Flipping DEMO_MODE_ENABLED=false immediately disables demo login and existing demo tokens
    monkeypatch.setenv("DEMO_MODE_ENABLED", "false")
    assert client.post("/api/auth/demo").status_code == 403
    assert client.get("/api/status", headers={"Authorization": f"Bearer {demo_token}"}).status_code == 401
    # Owner API token still works normally
    assert client.get(
        "/api/status",
        headers={"Authorization": "Bearer owner-real-secret-token-2026"},
    ).status_code == 200
