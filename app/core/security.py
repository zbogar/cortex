"""OOP Authentication & Security Manager for Cortex API, PWA, and Cron."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque

from fastapi import Depends, HTTPException, Request, Response, status

from app.core.config import Settings, get_settings


class AuthManager:
    """Handles Bearer token verification (`secrets.compare_digest`), signed cookies, and rate limiting."""

    SESSION_COOKIE_NAME = "cortex_session"
    SESSION_TTL_SECONDS = 30 * 24 * 3600
    RATE_WINDOW_SECONDS = 600
    RATE_MAX_FAILURES = 10

    def __init__(self) -> None:
        self._failed_logins: dict[str, deque[float]] = defaultdict(deque)

    @staticmethod
    def _signing_key(settings: Settings) -> bytes:
        raw = settings.app_secret_key or settings.effective_api_token
        if not raw:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Server auth is not configured (missing API_TOKEN / APP_SECRET_KEY).",
            )
        return hashlib.sha256(f"cortex-cookie-v1:{raw}".encode("utf-8")).digest()

    def create_session_token(
        self, settings: Settings, ttl_seconds: int = SESSION_TTL_SECONDS
    ) -> str:
        expires = int(time.time()) + ttl_seconds
        nonce = secrets.token_hex(12)
        payload = f"v1.{expires}.{nonce}"
        sig = hmac.new(
            self._signing_key(settings), payload.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        return f"{payload}.{sig}"

    def verify_session_token(self, token: str | None, settings: Settings) -> bool:
        if not token or not (settings.app_secret_key or settings.effective_api_token):
            return False
        parts = token.split(".")
        if len(parts) != 4 or parts[0] != "v1":
            return False
        version, exp_str, nonce, sig = parts
        try:
            expires = int(exp_str)
        except ValueError:
            return False
        if expires < int(time.time()):
            return False
        payload = f"{version}.{exp_str}.{nonce}"
        expected = hmac.new(
            self._signing_key(settings), payload.encode("utf-8"), hashlib.sha256
        ).hexdigest()
        return secrets.compare_digest(sig, expected)

    def set_session_cookie(
        self, response: Response, token: str, settings: Settings
    ) -> None:
        response.set_cookie(
            key=self.SESSION_COOKIE_NAME,
            value=token,
            max_age=self.SESSION_TTL_SECONDS,
            httponly=True,
            samesite="lax",
            secure=settings.cookie_secure,
            path="/",
        )

    def clear_session_cookie(self, response: Response, settings: Settings) -> None:
        response.delete_cookie(
            key=self.SESSION_COOKIE_NAME,
            httponly=True,
            samesite="lax",
            secure=settings.cookie_secure,
            path="/",
        )

    @staticmethod
    def _client_key(request: Request) -> str:
        forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
        if forwarded:
            return forwarded
        return request.client.host if request.client else "unknown"

    def check_rate_limit(self, request: Request) -> None:
        ip = self._client_key(request)
        now = time.time()
        q = self._failed_logins[ip]
        while q and now - q[0] > self.RATE_WINDOW_SECONDS:
            q.popleft()
        if len(q) >= self.RATE_MAX_FAILURES:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many failed login attempts. Please wait 10 minutes.",
            )

    def record_failure(self, request: Request) -> None:
        self._failed_logins[self._client_key(request)].append(time.time())

    def clear_failures(self, request: Request) -> None:
        self._failed_logins.pop(self._client_key(request), None)

    @staticmethod
    def extract_bearer(request: Request) -> str:
        auth_header = request.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            return auth_header[7:].strip()
        return ""

    @staticmethod
    def verify_api_token(candidate: str, settings: Settings) -> bool:
        expected = settings.effective_api_token
        if not expected:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="API_TOKEN (or APP_ACCESS_PIN) is not configured on the server.",
            )
        return secrets.compare_digest(candidate.strip(), expected)

    def is_authenticated(self, request: Request, settings: Settings) -> bool:
        bearer = self.extract_bearer(request)
        if bearer:
            expected_api = settings.effective_api_token
            if expected_api and secrets.compare_digest(bearer, expected_api):
                return True
            if settings.cron_secret and secrets.compare_digest(bearer, settings.cron_secret):
                return True
        cookie_token = request.cookies.get(self.SESSION_COOKIE_NAME)
        return self.verify_session_token(cookie_token, settings)

    def require_auth(
        self,
        request: Request,
        settings: Settings = Depends(get_settings),
    ) -> None:
        if not self.is_authenticated(request, settings):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing Authorization Bearer token.",
                headers={"WWW-Authenticate": "Bearer"},
            )

    def require_cron_or_auth(
        self,
        request: Request,
        settings: Settings = Depends(get_settings),
    ) -> None:
        header_secret = request.headers.get("x-cron-secret", "").strip()
        bearer = self.extract_bearer(request)
        candidate = header_secret or bearer
        if (
            settings.cron_secret
            and candidate
            and secrets.compare_digest(candidate, settings.cron_secret)
        ):
            return
        if self.is_authenticated(request, settings):
            return
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid cron secret or API token.",
            headers={"WWW-Authenticate": "Bearer"},
        )


auth_manager = AuthManager()
