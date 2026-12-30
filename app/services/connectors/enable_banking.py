"""OOP Enable Banking PSD2 Read-Only connector + Revolut.me / SEPA QR helpers."""

from __future__ import annotations

import base64
import datetime
import io
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, ClassVar

from app.models.connector import ConnectorResult
from app.services.connectors.base import BaseConnector


class EnableBankingConnector(BaseConnector):
    """Strictly READ-ONLY banking connector (balances, transactions, payment links & QR)."""

    API_ORIGIN = "https://api.enablebanking.com"
    source_name = "banking_eb"
    cli_tools_env_file = ".banking.env"
    default_env: ClassVar[dict[str, str]] = {
        "ENABLE_BANKING_APP_ID": "",
        "ENABLE_BANKING_PRIVATE_KEY": "",
        "ENABLE_BANKING_PRIVATE_KEY_PEM": "",
        "ENABLE_BANKING_SESSIONS_PATH": "",
        "ENABLE_BANKING_SESSIONS_JSON": "",
        "REVOLUT_TAG": "bogarz",
        "DEFAULT_NAME": "Zoltan Bogar",
        "DEFAULT_EUR_IBAN": "",
        "DEFAULT_EUR_BIC": "",
        "DEFAULT_HUF_IBAN": "",
        "DEFAULT_HUF_BIC": "OTPVHUHB",
    }

    def load_config(self) -> dict[str, str]:
        cfg = super().load_config()
        cli_dir = os.environ.get("CLI_TOOLS_DIR", "").strip()
        if cli_dir:
            if not cfg["ENABLE_BANKING_PRIVATE_KEY"]:
                candidate_key = Path(cli_dir) / "enable_banking_private.pem"
                if candidate_key.is_file():
                    cfg["ENABLE_BANKING_PRIVATE_KEY"] = str(candidate_key)
            if not cfg["ENABLE_BANKING_SESSIONS_PATH"]:
                candidate_sess = Path(cli_dir) / ".banking_sessions.json"
                if candidate_sess.is_file():
                    cfg["ENABLE_BANKING_SESSIONS_PATH"] = str(candidate_sess)
        return cfg

    @staticmethod
    def _load_private_key_bytes(cfg: dict[str, str]) -> bytes | None:
        pem_inline = cfg.get("ENABLE_BANKING_PRIVATE_KEY_PEM", "").strip()
        if pem_inline:
            if "\\n" in pem_inline and "BEGIN" in pem_inline:
                pem_inline = pem_inline.replace("\\n", "\n")
            if "BEGIN" not in pem_inline:
                try:
                    decoded = base64.b64decode(pem_inline)
                    if b"BEGIN" in decoded:
                        return decoded
                except Exception:
                    pass
            return pem_inline.encode("utf-8")

        key_path = cfg.get("ENABLE_BANKING_PRIVATE_KEY", "").strip()
        if key_path and Path(key_path).is_file():
            return Path(key_path).read_bytes()
        return None

    def load_sessions(self, cfg: dict[str, str] | None = None) -> list[dict[str, Any]]:
        c = cfg or self.load_config()
        raw_json = c.get("ENABLE_BANKING_SESSIONS_JSON", "").strip()
        if raw_json:
            try:
                parsed = json.loads(raw_json)
                if isinstance(parsed, dict) and isinstance(parsed.get("accounts"), list):
                    return parsed["accounts"]
                if isinstance(parsed, list):
                    return parsed
            except Exception:
                return []

        sess_path = c.get("ENABLE_BANKING_SESSIONS_PATH", "").strip()
        if sess_path and Path(sess_path).is_file():
            try:
                parsed = json.loads(Path(sess_path).read_text(encoding="utf-8-sig"))
                if isinstance(parsed, dict) and isinstance(parsed.get("accounts"), list):
                    return parsed["accounts"]
            except Exception:
                return []
        return []

    def is_configured(self) -> bool:
        cfg = self.load_config()
        return bool(
            cfg.get("ENABLE_BANKING_APP_ID")
            and self._load_private_key_bytes(cfg)
            and self.load_sessions(cfg)
        )

    def _make_jwt(self, cfg: dict[str, str]) -> str:
        import jwt as pyjwt

        app_id = cfg.get("ENABLE_BANKING_APP_ID", "").strip()
        private_key = self._load_private_key_bytes(cfg)
        if not app_id or not private_key:
            raise RuntimeError("Enable Banking App ID or private key is missing.")
        now = int(time.time())
        payload = {
            "iss": "enablebanking.com",
            "aud": "api.enablebanking.com",
            "iat": now,
            "exp": now + 3600,
        }
        token = pyjwt.encode(payload, private_key, algorithm="RS256", headers={"kid": app_id})
        return token if isinstance(token, str) else token.decode("utf-8")

    def _eb_get(self, cfg: dict[str, str], path: str, params: dict[str, Any] | None = None) -> Any:
        token = self._make_jwt(cfg)
        url = f"{self.API_ORIGIN}{path}"
        if params:
            qs = urllib.parse.urlencode(
                {k: v for k, v in params.items() if v is not None and v != ""}
            )
            if qs:
                url = f"{url}?{qs}"
        safe_url = self.validate_http_url(url)
        req = urllib.request.Request(  # noqa: S310
            safe_url,
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:  # noqa: S310
                raw = resp.read().decode("utf-8", errors="replace")
                return json.loads(raw) if raw.strip() else {}
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Enable Banking HTTP {exc.code}: {body[:350]}") from exc

    def _fetch_account_balance(self, c: dict[str, str], acc: dict[str, Any]) -> dict[str, Any]:
        uid = acc.get("uid", "")
        entry: dict[str, Any] = {
            "uid": uid,
            "bank": acc.get("bank", ""),
            "country": acc.get("country", ""),
            "iban": acc.get("iban", ""),
            "name": acc.get("name", ""),
            "currency": acc.get("currency", ""),
            "valid_until": acc.get("valid_until", ""),
            "balances": [],
            "error": "",
        }
        try:
            data = self._eb_get(c, f"/accounts/{urllib.parse.quote(uid, safe='')}/balances")
            for b in data.get("balances") or []:
                amt = b.get("balance_amount") or {}
                entry["balances"].append(
                    {
                        "type": b.get("balance_type", "balance"),
                        "amount": amt.get("amount"),
                        "currency": amt.get("currency") or acc.get("currency", ""),
                        "reference_date": b.get("reference_date") or "",
                    }
                )
        except Exception as exc:
            entry["error"] = str(exc)
        return entry

    def get_balances(self, cfg: dict[str, str] | None = None) -> list[dict[str, Any]]:
        c = cfg or self.load_config()
        accounts = [acc for acc in self.load_sessions(c) if acc.get("uid")]
        if not accounts:
            return []
        if len(accounts) == 1:
            return [self._fetch_account_balance(c, accounts[0])]
        with ThreadPoolExecutor(max_workers=min(8, len(accounts))) as pool:
            return list(pool.map(lambda acc: self._fetch_account_balance(c, acc), accounts))

    def _fetch_account_transactions(
        self, c: dict[str, str], acc: dict[str, Any], date_from: str
    ) -> list[dict[str, Any]]:
        uid = acc.get("uid", "")
        rows: list[dict[str, Any]] = []
        try:
            data = self._eb_get(
                c,
                f"/accounts/{urllib.parse.quote(uid, safe='')}/transactions",
                params={"date_from": date_from},
            )
            for tx in data.get("transactions") or []:
                amt_obj = tx.get("transaction_amount") or {}
                amt_str = str(amt_obj.get("amount", "0"))
                curr = amt_obj.get("currency", acc.get("currency", ""))
                indicator = tx.get("credit_debit_indicator", "")
                sign = (
                    "-"
                    if indicator == "DBIT" and not amt_str.startswith("-")
                    else ("+" if indicator == "CRDT" else "")
                )
                dt = (
                    tx.get("booking_date")
                    or tx.get("value_date")
                    or tx.get("transaction_date")
                    or ""
                )
                creditor = (tx.get("creditor") or {}).get("name", "")
                debtor = (tx.get("debtor") or {}).get("name", "")
                counterparty = creditor if indicator == "DBIT" else (debtor or creditor)
                rem = " | ".join(tx.get("remittance_information") or [])
                rows.append(
                    {
                        "date": dt,
                        "bank": acc.get("bank", ""),
                        "amount": f"{sign}{amt_str}",
                        "currency": curr,
                        "counterparty": counterparty or "(unknown)",
                        "note": rem[:140],
                    }
                )
        except Exception:
            return []
        return rows

    def get_recent_transactions(
        self, days_back: int = 7, limit: int = 20, cfg: dict[str, str] | None = None
    ) -> list[dict[str, Any]]:
        c = cfg or self.load_config()
        date_from = (
            datetime.date.today() - datetime.timedelta(days=max(1, int(days_back)))
        ).isoformat()
        accounts = [acc for acc in self.load_sessions(c) if acc.get("uid")]
        rows: list[dict[str, Any]] = []
        if len(accounts) == 1:
            rows = self._fetch_account_transactions(c, accounts[0], date_from)
        elif accounts:
            with ThreadPoolExecutor(max_workers=min(8, len(accounts))) as pool:
                for batch in pool.map(
                    lambda acc: self._fetch_account_transactions(c, acc, date_from), accounts
                ):
                    rows.extend(batch)
        rows.sort(key=lambda r: r["date"], reverse=True)
        return rows[: max(1, min(int(limit), 100))]

    def create_revolut_link(
        self, amount: float, currency: str = "EUR", note: str = "", revtag: str = ""
    ) -> str:
        cfg = self.load_config()
        tag = (revtag or cfg.get("REVOLUT_TAG") or "").strip().lstrip("@")
        if not tag:
            raise ValueError("REVOLUT_TAG is not configured.")
        curr = currency.strip().lower()
        amt_str = (
            f"{amount:.2f}".rstrip("0").rstrip(".")
            if amount != int(amount)
            else str(int(amount))
        )
        url = f"https://revolut.me/{urllib.parse.quote(tag)}/{curr}{amt_str}"
        if note:
            clean_note = re.sub(r"\s+", "_", note.strip())
            url += f"/{urllib.parse.quote(clean_note)}"
        return url

    @staticmethod
    def build_qr_png_bytes(payload: str) -> bytes:
        import qrcode

        qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=8, border=3)
        qr.add_data(payload)
        qr.make(fit=True)
        img = qr.make_image(fill_color="black", back_color="white")
        buf = io.BytesIO()
        img.save(buf, format="PNG")
        return buf.getvalue()

    def build_sepa_qr_payload(
        self, amount: float, reference: str = "", name: str = "", iban: str = "", bic: str = ""
    ) -> str:
        cfg = self.load_config()
        recip_name = (name or cfg.get("DEFAULT_NAME") or "").strip()[:70]
        recip_iban = re.sub(r"\s+", "", (iban or cfg.get("DEFAULT_EUR_IBAN") or "").upper())
        recip_bic = re.sub(r"\s+", "", (bic or cfg.get("DEFAULT_EUR_BIC") or "").upper())
        if not recip_name or not recip_iban:
            raise ValueError("DEFAULT_NAME and DEFAULT_EUR_IBAN are required for SEPA QR.")
        amt_line = f"EUR{amount:.2f}" if amount and amount > 0 else ""
        return "\n".join(
            ["BCD", "002", "1", "SCT", recip_bic, recip_name, recip_iban, amt_line, "", "", (reference or "").strip()[:140]]
        )

    def fetch_summary(self, days_back: int = 7) -> ConnectorResult:
        cfg = self.load_config()
        if not self.is_configured():
            return ConnectorResult(
                source=self.source_name,
                status="unconfigured",
                data={"accounts": [], "recent_transactions": []},
            )
        try:
            with ThreadPoolExecutor(max_workers=2) as pool:
                f_bal = pool.submit(self.get_balances, cfg)
                f_tx = pool.submit(self.get_recent_transactions, days_back, 15, cfg)
                accounts = f_bal.result()
                txs = f_tx.result()
            return ConnectorResult(
                source=self.source_name,
                status="ok",
                data={
                    "accounts": accounts,
                    "recent_transactions": txs,
                },
            )
        except Exception as exc:
            return ConnectorResult(source=self.source_name, status="error", error=str(exc))
