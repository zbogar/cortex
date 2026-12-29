"""MVC View Controller serving PWA HTML, Manifest, Service Worker, and static assets."""

from __future__ import annotations

import mimetypes
from pathlib import Path

from fastapi import APIRouter, Response
from fastapi.responses import FileResponse, JSONResponse


class ViewController:
    def __init__(self, views_dir: Path) -> None:
        self.views_dir = views_dir.resolve()
        self.router = APIRouter(tags=["views"])
        self._register_routes()

    def _register_routes(self) -> None:
        self.router.add_api_route("/", self.index, methods=["GET"])
        self.router.add_api_route("/manifest.json", self.manifest, methods=["GET"])
        self.router.add_api_route("/sw.js", self.service_worker, methods=["GET"])
        self.router.add_api_route("/static/{asset_path:path}", self.static_asset, methods=["GET"])
        self.router.add_api_route("/icons/{filename}", self.icon, methods=["GET"])

    def _serve_file(
        self,
        rel_path: str,
        media_type: str | None = None,
        extra_headers: dict[str, str] | None = None,
    ) -> Response:
        target = (self.views_dir / rel_path).resolve()
        if not str(target).startswith(str(self.views_dir)) or not target.is_file():
            return JSONResponse({"detail": "Not found"}, status_code=404)
        guessed = media_type or mimetypes.guess_type(str(target))[0]
        resp = FileResponse(target, media_type=guessed)
        for key, val in (extra_headers or {}).items():
            resp.headers[key] = val
        return resp

    def index(self) -> Response:
        return self._serve_file(
            "index.html",
            media_type="text/html; charset=utf-8",
            extra_headers={"Cache-Control": "no-cache"},
        )

    def manifest(self) -> Response:
        return self._serve_file(
            "manifest.json",
            media_type="application/manifest+json",
            extra_headers={"Cache-Control": "no-cache"},
        )

    def service_worker(self) -> Response:
        return self._serve_file(
            "sw.js",
            media_type="application/javascript; charset=utf-8",
            extra_headers={
                "Cache-Control": "no-cache, no-store, must-revalidate",
                "Service-Worker-Allowed": "/",
            },
        )

    def static_asset(self, asset_path: str) -> Response:
        if ".." in asset_path or asset_path.startswith(("/", "\\")):
            return JSONResponse({"detail": "Invalid asset path"}, status_code=400)
        return self._serve_file(
            f"static/{asset_path}",
            extra_headers={"Cache-Control": "no-cache"},
        )

    def icon(self, filename: str) -> Response:
        if "/" in filename or "\\" in filename or ".." in filename:
            return JSONResponse({"detail": "Invalid filename"}, status_code=400)
        return self._serve_file(
            f"static/icons/{filename}",
            extra_headers={"Cache-Control": "public, max-age=86400"},
        )
