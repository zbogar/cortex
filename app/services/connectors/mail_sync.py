"""OOP read-only email connector for Yahoo/Turbify & Gmail Maastricht label."""

from __future__ import annotations

import contextlib
import email
import email.header
import imaplib
import re
import ssl
from typing import Any, ClassVar

from app.models.connector import ConnectorResult
from app.services.connectors.base import BaseConnector


class MailSyncConnector(BaseConnector):
    source_name = "mail_sync"
    cli_tools_env_file = ".yahoo_mail.env"
    default_env: ClassVar[dict[str, str]] = {
        "YAHOO_EMAIL": "zozo@bogar.net",
        "YAHOO_APP_PASSWORD": "",
        "YAHOO_IMAP_HOST": "imap.mail.yahoo.com",
        "YAHOO_IMAP_PORT": "993",
        "GMAIL_EMAIL": "",
        "GMAIL_APP_PASSWORD": "",
        "GMAIL_MAASTRICHT_LABEL": "Maastricht",
    }

    def is_yahoo_configured(self) -> bool:
        cfg = self.load_config()
        return bool(cfg.get("YAHOO_EMAIL") and cfg.get("YAHOO_APP_PASSWORD"))

    def is_gmail_configured(self) -> bool:
        cfg = self.load_config()
        return bool(cfg.get("GMAIL_EMAIL") and cfg.get("GMAIL_APP_PASSWORD"))

    def is_configured(self) -> bool:
        return self.is_yahoo_configured() or self.is_gmail_configured()

    @staticmethod
    def _decode_mime(value: str | None) -> str:
        if not value:
            return ""
        parts = email.header.decode_header(value)
        decoded: list[str] = []
        for chunk, charset in parts:
            if isinstance(chunk, bytes):
                try:
                    decoded.append(chunk.decode(charset or "utf-8", errors="replace"))
                except LookupError:
                    decoded.append(chunk.decode("utf-8", errors="replace"))
            else:
                decoded.append(chunk)
        return "".join(decoded).strip()

    def _fetch_imap_headers(
        self,
        *,
        host: str,
        port: int,
        username: str,
        password: str,
        folder: str = "INBOX",
        query: str = "UNSEEN",
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        ctx = ssl.create_default_context()
        conn = imaplib.IMAP4_SSL(host, port, ssl_context=ctx)
        try:
            conn.login(username, password)
            safe_folder = folder.replace("\r", "").replace("\n", "").replace("\\", "\\\\").replace('"', '\\"')
            typ, _ = conn.select(f'"{safe_folder}"', readonly=True)
            if typ != "OK":
                return []
            typ, data = conn.uid("SEARCH", None, query)
            if typ != "OK":
                return []
            uids = (data[0] or b"").split()
            if not uids:
                return []
            selected = list(reversed(uids))[: max(1, min(int(limit), 25))]
            items: list[dict[str, Any]] = []
            for uid_b in selected:
                uid_s = uid_b.decode("ascii", errors="ignore")
                typ, msg_data = conn.uid(
                    "FETCH",
                    uid_s,
                    "(FLAGS BODY.PEEK[HEADER.FIELDS (DATE FROM SUBJECT)])",
                )
                if typ != "OK" or not msg_data:
                    continue
                raw_hdr = b""
                flags = ""
                for part in msg_data:
                    if isinstance(part, tuple):
                        meta = part[0].decode("utf-8", errors="replace")
                        m_flags = re.search(r"FLAGS \(([^)]*)\)", meta)
                        if m_flags:
                            flags = m_flags.group(1)
                        raw_hdr = part[1]
                hdr = email.message_from_bytes(raw_hdr)
                items.append(
                    {
                        "uid": uid_s,
                        "folder": folder,
                        "flags": flags,
                        "date": self._decode_mime(hdr.get("Date")),
                        "from": self._decode_mime(hdr.get("From")),
                        "subject": self._decode_mime(hdr.get("Subject")),
                    }
                )
            return items
        finally:
            with contextlib.suppress(Exception):
                conn.logout()

    def fetch_summary(self, limit_per_mailbox: int = 8) -> ConnectorResult:
        cfg = self.load_config()
        yahoo_ready = self.is_yahoo_configured()
        gmail_ready = self.is_gmail_configured()
        if not yahoo_ready and not gmail_ready:
            return ConnectorResult(
                source=self.source_name,
                status="unconfigured",
                data={
                    "yahoo_unread": [],
                    "gmail_inbox_unread": [],
                    "gmail_maastricht_unread": [],
                },
            )

        data: dict[str, Any] = {
            "yahoo_unread": [],
            "gmail_inbox_unread": [],
            "gmail_maastricht_unread": [],
        }
        errors: list[str] = []

        if yahoo_ready:
            try:
                data["yahoo_unread"] = self._fetch_imap_headers(
                    host=cfg["YAHOO_IMAP_HOST"],
                    port=int(cfg["YAHOO_IMAP_PORT"]),
                    username=cfg["YAHOO_EMAIL"],
                    password=cfg["YAHOO_APP_PASSWORD"],
                    folder="INBOX",
                    query="UNSEEN",
                    limit=limit_per_mailbox,
                )
            except Exception as exc:
                errors.append(f"Yahoo: {exc}")

        if gmail_ready:
            try:
                data["gmail_inbox_unread"] = self._fetch_imap_headers(
                    host="imap.gmail.com",
                    port=993,
                    username=cfg["GMAIL_EMAIL"],
                    password=cfg["GMAIL_APP_PASSWORD"],
                    folder="INBOX",
                    query="UNSEEN",
                    limit=limit_per_mailbox,
                )
                label = cfg.get("GMAIL_MAASTRICHT_LABEL", "Maastricht")
                if label:
                    data["gmail_maastricht_unread"] = self._fetch_imap_headers(
                        host="imap.gmail.com",
                        port=993,
                        username=cfg["GMAIL_EMAIL"],
                        password=cfg["GMAIL_APP_PASSWORD"],
                        folder=label,
                        query="UNSEEN",
                        limit=limit_per_mailbox,
                    )
            except Exception as exc:
                errors.append(f"Gmail: {exc}")

        if errors and not any(data.values()):
            return ConnectorResult(
                source=self.source_name, status="error", data=data, error="; ".join(errors)
            )

        return ConnectorResult(
            source=self.source_name,
            status="ok",
            data={
                **data,
                "total_unread": (
                    len(data["yahoo_unread"])
                    + len(data["gmail_inbox_unread"])
                    + len(data["gmail_maastricht_unread"])
                ),
                "warnings": errors,
            },
        )
