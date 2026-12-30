"""Offline unit tests for BaseConnector and all 5 concrete Cortex connectors."""

from __future__ import annotations

import base64
import datetime
import io
import json
import sys
import types
import urllib.error
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app.services.connectors import (
    BaseConnector,
    CanvasUMConnector,
    EnableBankingConnector,
    GitLabUMConnector,
    ICloudCalendarConnector,
    MailSyncConnector,
)


class _FakeHTTPResponse:
    def __init__(self, body: bytes | str, status: int = 200) -> None:
        self.status = status
        self._raw = body.encode("utf-8") if isinstance(body, str) else body

    def read(self) -> bytes:
        return self._raw

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _generate_ephemeral_rsa_pem() -> bytes:
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    return key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )


def test_base_connector_strip_html_and_cli_tools_precedence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    raw = "<style>.a{}</style><p>Hello &amp; <b>Welcome</b><br/>Line 2</p><script>alert(1)</script>"
    cleaned = BaseConnector.strip_html(raw)
    assert "Hello & Welcome" in cleaned
    assert "Line 2" in cleaned
    assert "alert" not in cleaned
    assert BaseConnector.strip_html(None) == ""

    env_file = tmp_path / ".gitlab.env"
    env_file.write_text("GITLAB_TOKEN=from-cli-dir\nGITLAB_DEFAULT_PROJECT=team/proj\n", encoding="utf-8")
    monkeypatch.setenv("CLI_TOOLS_DIR", str(tmp_path))
    monkeypatch.setenv("GITLAB_TOKEN", "")
    monkeypatch.setenv("GITLAB_DEFAULT_PROJECT", "")

    conn = GitLabUMConnector()
    cfg = conn.load_config()
    assert cfg["GITLAB_TOKEN"] == "from-cli-dir"
    assert cfg["GITLAB_DEFAULT_PROJECT"] == "team/proj"

    # Explicit environment variable overrides CLI_TOOLS_DIR
    monkeypatch.setenv("GITLAB_TOKEN", "from-env-override")
    assert conn.load_config()["GITLAB_TOKEN"] == "from-env-override"


def test_icloud_calendar_connector_list_parse_create_and_summary(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CLI_TOOLS_DIR", "")
    monkeypatch.setenv("ICLOUD_EMAIL", "student@icloud.com")
    monkeypatch.setenv("ICLOUD_APP_PASSWORD", "xxxx-xxxx-xxxx-xxxx")

    today = datetime.date.today().isoformat()
    ics_timed = (
        "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\n"
        f"UID:ev-1\r\nSUMMARY:DACS Lecture\r\nDTSTART:{today.replace('-', '')}T090000Z\r\n"
        f"DTEND:{today.replace('-', '')}T110000Z\r\nLOCATION:UNS40\r\nDESCRIPTION:Linear Algebra\r\n"
        "END:VEVENT\r\nEND:VCALENDAR\r\n"
    )
    ics_allday = (
        "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\n"
        f"UID:ev-2\r\nSUMMARY:Project Milestone\r\nDTSTART;VALUE=DATE:{today.replace('-', '')}\r\n"
        f"DTEND;VALUE=DATE:{today.replace('-', '')}\r\n"
        "END:VEVENT\r\nEND:VCALENDAR\r\n"
    )

    fake_ev_1 = MagicMock(data=ics_timed)
    fake_ev_2 = MagicMock(data=ics_allday)

    cal_uni = MagicMock()
    cal_uni.name = "University"
    cal_uni.url = "https://caldav.icloud.com/1/uni/"
    cal_uni.search.return_value = [fake_ev_1]

    cal_personal = MagicMock()
    cal_personal.name = "Personal"
    cal_personal.url = "https://caldav.icloud.com/1/personal/"
    cal_personal.search.side_effect = RuntimeError("search unsupported")
    cal_personal.date_search.return_value = [fake_ev_2]

    fake_principal = MagicMock()
    fake_principal.calendars.return_value = [cal_uni, cal_personal]

    fake_client = MagicMock()
    fake_client.principal.return_value = fake_principal

    fake_caldav_mod = types.SimpleNamespace(DAVClient=MagicMock(return_value=fake_client))
    conn = ICloudCalendarConnector()

    with patch.dict(sys.modules, {"caldav": fake_caldav_mod}):
        cals = conn.list_calendars()
        assert [c["name"] for c in cals] == ["University", "Personal"]

        summary = conn.fetch_summary(days_ahead=7)
        assert summary.status == "ok"
        assert summary.data["upcoming_count"] == 2
        assert summary.data["today_count"] == 2

        created_timed = conn.create_event(
            summary="Study Group",
            start_iso=f"{today}T14:00:00+01:00",
            end_iso=f"{today}T15:30:00+01:00",
            calendar_name="University",
            location="Library",
            description="Review notes",
        )
        assert created_timed["calendar"] == "University"
        cal_uni.save_event.assert_called_once()

        created_allday = conn.create_event(
            summary="Holiday",
            start_iso=today,
            end_iso=today,
            all_day=True,
        )
        assert created_allday["summary"] == "Holiday"

        with pytest.raises(ValueError, match="not found"):
            conn.create_event(
                summary="Fail",
                start_iso=f"{today}T14:00",
                end_iso=f"{today}T15:00",
                calendar_name="NonExistentCal",
            )

        # Error path in fetch_summary
        fake_principal.calendars.side_effect = RuntimeError("CalDAV down")
        err_res = conn.fetch_summary()
        assert err_res.status == "error"
        assert "CalDAV down" in err_res.error


def test_canvas_um_connector_rest_ics_fallback_and_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CLI_TOOLS_DIR", "")
    monkeypatch.setenv("CANVAS_URL", "https://canvas.maastrichtuniversity.nl/")
    monkeypatch.setenv("CANVAS_TOKEN", "fake-canvas-token")
    monkeypatch.setenv("CANVAS_ICS_URL", "")

    def fake_urlopen(req, timeout=20):
        url = req.full_url
        if "/courses" in url:
            return _FakeHTTPResponse(json.dumps([{"id": 101, "course_code": "DACS101", "name": "Intro to AI"}]))
        if "/upcoming_events" in url:
            return _FakeHTTPResponse(
                json.dumps([{"title": "Lab 3", "start_at": "2026-12-31T23:59:00Z", "context_name": "Intro to AI", "html_url": "https://canvas.maastrichtuniversity.nl/courses/101/assignments/5"}])
            )
        if "/announcements" in url:
            return _FakeHTTPResponse(
                json.dumps([{"context_code": "course_101", "posted_at": "2026-12-30T08:00:00Z", "title": "Lecture Moved", "message": "<p>Room <b>C1</b></p>", "html_url": "https://canvas.maastrichtuniversity.nl/courses/101/discussion_topics/9"}])
            )
        raise AssertionError(f"Unexpected URL: {url}")

    conn = CanvasUMConnector()
    with patch("urllib.request.urlopen", side_effect=fake_urlopen):
        res = conn.fetch_summary(days_ahead=14)
    assert res.status == "ok"
    assert len(res.data["courses"]) == 1
    assert res.data["upcoming"][0]["title"] == "Lab 3"
    assert res.data["announcements"][0]["excerpt"] == "Room C1"

    # HTTP error propagation
    http_err = urllib.error.HTTPError("https://canvas.example/api", 401, "Unauthorized", {}, io.BytesIO(b"bad token"))
    with patch("urllib.request.urlopen", side_effect=http_err):
        err_res = conn.fetch_summary()
    assert err_res.status == "error"
    assert "401" in err_res.error

    # ICS feed fallback when CANVAS_TOKEN is empty
    monkeypatch.setenv("CANVAS_TOKEN", "")
    monkeypatch.setenv("CANVAS_ICS_URL", "https://canvas.maastrichtuniversity.nl/feeds/calendars/user.ics")
    future_day = (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=2)).strftime("%Y%m%d")
    ics_payload = (
        "BEGIN:VCALENDAR\r\nVERSION:2.0\r\nBEGIN:VEVENT\r\n"
        f"SUMMARY:ICS Assignment\r\nDTSTART:{future_day}T120000Z\r\n"
        "URL:https://canvas.maastrichtuniversity.nl/calendar\r\nDESCRIPTION:<p>Submit PDF</p>\r\n"
        "END:VEVENT\r\nEND:VCALENDAR\r\n"
    )
    with patch("urllib.request.urlopen", return_value=_FakeHTTPResponse(ics_payload)):
        ics_res = conn.fetch_summary(days_ahead=14)
    assert ics_res.status == "ok"
    assert ics_res.data["upcoming"][0]["title"] == "ICS Assignment"
    assert "Submit PDF" in ics_res.data["upcoming"][0]["details"]


def test_gitlab_um_connector_projects_issues_and_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CLI_TOOLS_DIR", "")
    monkeypatch.setenv("GITLAB_TOKEN", "glpat-fake")
    monkeypatch.setenv("GITLAB_DEFAULT_PROJECT", "")

    def fake_urlopen(req, timeout=20):
        url = req.full_url
        if "/projects?" in url:
            return _FakeHTTPResponse(
                json.dumps([
                    {"id": 77, "path_with_namespace": "dacs/project-1-1", "name": "project-1-1", "web_url": "https://gitlab.maastrichtuniversity.nl/dacs/project-1-1", "last_activity_at": "2026-12-30T00:00:00Z"}
                ])
            )
        if "/projects/77/issues" in url:
            return _FakeHTTPResponse(
                json.dumps([
                    {"iid": 12, "title": "Fix Dijkstra heuristic", "state": "opened", "labels": ["algo"], "updated_at": "2026-12-30T01:00:00Z", "web_url": "https://gitlab.maastrichtuniversity.nl/dacs/project-1-1/-/issues/12"}
                ])
            )
        raise AssertionError(f"Unexpected GitLab URL: {url}")

    conn = GitLabUMConnector()
    with patch("urllib.request.urlopen", side_effect=fake_urlopen):
        res = conn.fetch_summary()
    assert res.status == "ok"
    assert res.data["project"]["path"] == "dacs/project-1-1"
    assert res.data["open_issues"][0]["iid"] == 12

    http_err = urllib.error.HTTPError("https://gitlab.example", 500, "Server Error", {}, io.BytesIO(b"boom"))
    with patch("urllib.request.urlopen", side_effect=http_err):
        err_res = conn.fetch_summary()
    assert err_res.status == "error"
    assert "500" in err_res.error


def test_mail_sync_connector_yahoo_and_gmail_imap(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CLI_TOOLS_DIR", "")
    monkeypatch.setenv("YAHOO_EMAIL", "zozo@bogar.net")
    monkeypatch.setenv("YAHOO_APP_PASSWORD", "yahoo-pass")
    monkeypatch.setenv("GMAIL_EMAIL", "zozobogar@gmail.com")
    monkeypatch.setenv("GMAIL_APP_PASSWORD", "gmail-pass")
    monkeypatch.setenv("GMAIL_MAASTRICHT_LABEL", "Maastricht")

    raw_hdr = (
        b"Date: Wed, 30 Dec 2026 08:00:00 +0100\r\n"
        b"From: =?UTF-8?B?TWFhc3RyaWNodCBVbml2ZXJzaXR5?= <info@maastrichtuniversity.nl>\r\n"
        b"Subject: Exam Schedule Update\r\n\r\n"
    )

    fake_imap = MagicMock()
    fake_imap.select.return_value = ("OK", [b"1"])
    fake_imap.uid.side_effect = lambda cmd, *args: (
        ("OK", [b"101"])
        if cmd == "SEARCH"
        else ("OK", [(b"1 (UID 101 FLAGS (\\Recent) BODY[HEADER] {120})", raw_hdr)])
    )

    conn = MailSyncConnector()
    with patch("imaplib.IMAP4_SSL", return_value=fake_imap):
        res = conn.fetch_summary(limit_per_mailbox=5)
    assert res.status == "ok"
    assert res.data["total_unread"] == 3
    assert res.data["gmail_maastricht_unread"][0]["subject"] == "Exam Schedule Update"
    assert "Maastricht University" in res.data["gmail_maastricht_unread"][0]["from"]

    # Both mailboxes failing -> error status
    with patch("imaplib.IMAP4_SSL", side_effect=OSError("IMAP refused")):
        err_res = conn.fetch_summary()
    assert err_res.status == "error"
    assert "IMAP refused" in err_res.error


def test_enable_banking_connector_jwt_balances_transactions_and_sepa(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    pem_bytes = _generate_ephemeral_rsa_pem()
    pem_b64 = base64.b64encode(pem_bytes).decode("ascii")
    sessions_data = {
        "accounts": [
            {"uid": "acc-ing-1", "bank": "ING", "country": "NL", "iban": "NL91INGB0001", "name": "Main", "currency": "EUR"}
        ]
    }
    sess_file = tmp_path / ".banking_sessions.json"
    sess_file.write_text(json.dumps(sessions_data), encoding="utf-8")

    monkeypatch.setenv("CLI_TOOLS_DIR", "")
    monkeypatch.setenv("ENABLE_BANKING_APP_ID", "eb-app-123")
    monkeypatch.setenv("ENABLE_BANKING_PRIVATE_KEY", "")
    monkeypatch.setenv("ENABLE_BANKING_PRIVATE_KEY_PEM", pem_b64)
    monkeypatch.setenv("ENABLE_BANKING_SESSIONS_JSON", "")
    monkeypatch.setenv("ENABLE_BANKING_SESSIONS_PATH", str(sess_file))
    monkeypatch.setenv("DEFAULT_NAME", "Zoltan Bogar")
    monkeypatch.setenv("DEFAULT_EUR_IBAN", "NL91 INGB 0001 2345 67")
    monkeypatch.setenv("DEFAULT_EUR_BIC", "INGBNL2A")

    conn = EnableBankingConnector()
    assert conn.is_configured() is True

    sepa = conn.build_sepa_qr_payload(amount=25.0, reference="Dinner")
    assert sepa.startswith("BCD\n002\n1\nSCT\nINGBNL2A\nZoltan Bogar\nNL91INGB0001234567\nEUR25.00")

    def fake_urlopen(req, timeout=25):
        url = req.full_url
        assert req.get_header("Authorization").startswith("Bearer ")
        if url.endswith("/balances"):
            return _FakeHTTPResponse(
                json.dumps({"balances": [{"balance_type": "interimAvailable", "balance_amount": {"amount": "312.40", "currency": "EUR"}, "reference_date": "2026-12-30"}]})
            )
        if "/transactions" in url:
            return _FakeHTTPResponse(
                json.dumps({
                    "transactions": [
                        {
                            "booking_date": "2026-12-29",
                            "transaction_amount": {"amount": "14.20", "currency": "EUR"},
                            "credit_debit_indicator": "DBIT",
                            "creditor": {"name": "Albert Heijn"},
                            "remittance_information": ["Groceries"],
                        },
                        {
                            "booking_date": "2026-12-30",
                            "transaction_amount": {"amount": "60.00", "currency": "EUR"},
                            "credit_debit_indicator": "CRDT",
                            "debtor": {"name": "Friend"},
                            "remittance_information": ["Split"],
                        },
                    ]
                })
            )
        raise AssertionError(f"Unexpected Enable Banking URL: {url}")

    with patch("urllib.request.urlopen", side_effect=fake_urlopen):
        res = conn.fetch_summary(days_back=7)

    assert res.status == "ok"
    assert res.data["accounts"][0]["balances"][0]["amount"] == "312.40"
    txs = res.data["recent_transactions"]
    assert len(txs) == 2
    assert txs[0]["amount"] == "+60.00"
    assert txs[1]["amount"] == "-14.20"
