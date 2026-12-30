"""Abstract base class for all external data connectors."""

from __future__ import annotations

import html
import os
import re
import urllib.parse
from abc import ABC, abstractmethod
from pathlib import Path
from typing import ClassVar

from app.core.config import ConfigLoader
from app.models.connector import ConnectorResult


class BaseConnector(ABC):
    """Common interface and helper utilities for all Cortex data source connectors."""

    source_name: str = ""
    cli_tools_env_file: str = ""
    default_env: ClassVar[dict[str, str]] = {}

    @staticmethod
    def validate_http_url(url: str, *, allow_http: bool = False) -> str:
        """Ensure outbound URLs only use HTTPS (or HTTP when explicitly allowed), blocking file:// etc."""
        cleaned = (url or "").strip()
        parsed = urllib.parse.urlparse(cleaned)
        allowed = ("https", "http") if allow_http else ("https",)
        if parsed.scheme not in allowed or not parsed.netloc:
            raise ValueError(f"Unsupported or insecure URL scheme: {parsed.scheme or 'missing'}")
        return cleaned

    def load_config(self) -> dict[str, str]:
        cfg = dict(self.default_env)
        cli_dir = os.environ.get("CLI_TOOLS_DIR", "").strip()
        if cli_dir and self.cli_tools_env_file:
            candidate = Path(cli_dir) / self.cli_tools_env_file
            for key, val in ConfigLoader.parse_env_file(candidate).items():
                if key in cfg and val:
                    cfg[key] = val

        for key in list(cfg.keys()):
            val = os.environ.get(key)
            if val is not None and val.strip() != "":
                cfg[key] = val.strip()
        return cfg

    @staticmethod
    def strip_html(raw: str | None) -> str:
        if not raw:
            return ""
        text = re.sub(r"(?is)<(script|style).*?>.*?</\1>", " ", raw)
        text = re.sub(r"(?i)<br\s*/?>", "\n", text)
        text = re.sub(r"(?i)</(p|div|li|h[1-6]|tr)>", "\n", text)
        text = re.sub(r"(?s)<[^>]+>", " ", text)
        text = html.unescape(text)
        text = re.sub(r"[ \t]+", " ", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()

    @abstractmethod
    def is_configured(self) -> bool:
        ...

    @abstractmethod
    def fetch_summary(self) -> ConnectorResult:
        ...
