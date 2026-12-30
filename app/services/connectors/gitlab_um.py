"""OOP Maastricht University GitLab connector (REST API v4)."""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, ClassVar

from app.models.connector import ConnectorResult
from app.services.connectors.base import BaseConnector


class GitLabUMConnector(BaseConnector):
    source_name = "gitlab_um"
    cli_tools_env_file = ".gitlab.env"
    default_env: ClassVar[dict[str, str]] = {
        "GITLAB_URL": "https://gitlab.maastrichtuniversity.nl",
        "GITLAB_TOKEN": "",
        "GITLAB_DEFAULT_PROJECT": "",
    }

    def load_config(self) -> dict[str, str]:
        cfg = super().load_config()
        cfg["GITLAB_URL"] = cfg["GITLAB_URL"].rstrip("/")
        return cfg

    def is_configured(self) -> bool:
        return bool(self.load_config().get("GITLAB_TOKEN"))

    @staticmethod
    def _api_get(cfg: dict[str, str], path: str, params: dict[str, Any] | None = None) -> Any:
        token = cfg.get("GITLAB_TOKEN")
        if not token:
            raise RuntimeError("GITLAB_TOKEN is not configured.")
        url = f"{cfg['GITLAB_URL']}/api/v4{path}"
        if params:
            qs = urllib.parse.urlencode(
                {k: v for k, v in params.items() if v is not None and v != ""}
            )
            if qs:
                url = f"{url}?{qs}"
        safe_url = BaseConnector.validate_http_url(url)
        req = urllib.request.Request(  # noqa: S310
            safe_url,
            headers={"PRIVATE-TOKEN": token, "Accept": "application/json"},
            method="GET",
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:  # noqa: S310
                raw = resp.read().decode("utf-8", errors="replace")
                return json.loads(raw) if raw.strip() else []
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"GitLab API HTTP {exc.code}: {body[:300]}") from exc

    def list_projects(self, search: str = "", limit: int = 15) -> list[dict[str, Any]]:
        cfg = self.load_config()
        if not cfg.get("GITLAB_TOKEN"):
            return []
        params: dict[str, Any] = {
            "membership": "true",
            "order_by": "last_activity_at",
            "sort": "desc",
            "per_page": max(1, min(int(limit), 50)),
        }
        if search:
            params["search"] = search
        raw = self._api_get(cfg, "/projects", params=params)
        return [
            {
                "id": p.get("id"),
                "path": p.get("path_with_namespace", ""),
                "name": p.get("name", ""),
                "web_url": p.get("web_url", ""),
                "last_activity_at": p.get("last_activity_at", ""),
            }
            for p in raw
        ]

    def list_issues(
        self, project: str | int, state: str = "opened", limit: int = 15
    ) -> list[dict[str, Any]]:
        cfg = self.load_config()
        if not cfg.get("GITLAB_TOKEN"):
            return []
        enc = urllib.parse.quote(str(project).strip().strip("/"), safe="")
        raw = self._api_get(
            cfg,
            f"/projects/{enc}/issues",
            params={"state": state, "per_page": max(1, min(int(limit), 50))},
        )
        return [
            {
                "iid": i.get("iid"),
                "title": i.get("title", ""),
                "state": i.get("state", ""),
                "labels": i.get("labels") or [],
                "updated_at": i.get("updated_at", ""),
                "web_url": i.get("web_url", ""),
            }
            for i in raw
        ]

    def fetch_summary(self) -> ConnectorResult:
        cfg = self.load_config()
        if not self.is_configured():
            return ConnectorResult(
                source=self.source_name,
                status="unconfigured",
                data={"project": None, "open_issues": []},
            )
        try:
            target = cfg.get("GITLAB_DEFAULT_PROJECT", "")
            projects = self.list_projects(limit=10)
            selected: dict[str, Any] | None = None
            if target:
                selected = {"id": target, "path": target}
            else:
                selected = next(
                    (p for p in projects if "project" in (p.get("path") or "").lower()),
                    projects[0] if projects else None,
                )
            issues = self.list_issues(selected["id"], state="opened", limit=12) if selected else []
            return ConnectorResult(
                source=self.source_name,
                status="ok",
                data={
                    "project": selected,
                    "projects_count": len(projects),
                    "open_issues": issues,
                },
            )
        except Exception as exc:
            return ConnectorResult(source=self.source_name, status="error", error=str(exc))
