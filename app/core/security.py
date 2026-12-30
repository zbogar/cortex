"""OOP Authentication & Security Manager for Cortex API, PWA, and Cron."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from collections import defaultdict, deque
from typing import Literal

from fastapi import Depends, HTTPException, Request, Response, status

from app.core.config import Settings, get_settings

AuthRole = Literal["owner", "demo"]


class AuthManager:
    """Handles Bearer token verification (`secrets.compare_digest`), signed cookies, and rate limiting."""

    SESSION_COOKIE_NAME = "cortex_session"
    SESSION_TTL_SECONDS = 30 * 24 * 3600
    RATE_WINDOW_SECONDS = 600
    RATE_MAX_FAILURES = 10
    MAX_TRACKED_CLIENTS = 1024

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
        return hashlib.sha256(f"cortex-cookie-v1:{raw}".encode()).digest()

    def create_session_token(
        self,
        settings: Settings,
        ttl_seconds: int = SESSION_TTL_SECONDS,
        *,
        role: AuthRole = "owner",
    ) -> str:
        if ttl_seconds <= 0:
            raise ValueError("ttl_seconds must be a positive integer.")
        if role not in ("owner", "demo"):
            raise ValueError("role must be 'owner' or 'demo'.")
        expires = int(time.time()) + ttl_seconds
        nonce = secrets.token_hex(12)
        payload = f"v2.{role}.{expires}.{nonce}" if role == "demo" else f"v1.{expires}.{nonce}"
        sig = hmac.new(
            self._signing_key(settings), payload.encode(), hashlib.sha256
        ).hexdigest()
        return f"{payload}.{sig}"

    def parse_session_role(self, token: str | None, settings: Settings) -> AuthRole | None:
        if not token or not (settings.app_secret_key or settings.effective_api_token):
            return None
        parts = token.split(".")
        role: AuthRole
        if len(parts) == 4 and parts[0] == "v1":
            version, exp_str, nonce, sig = parts
            role = "owner"
            payload = f"{version}.{exp_str}.{nonce}"
        elif len(parts) == 5 and parts[0] == "v2" and parts[1] in ("owner", "demo"):
            version, raw_role, exp_str, nonce, sig = parts
            role = "demo" if raw_role == "demo" else "owner"
            payload = f"{version}.{raw_role}.{exp_str}.{nonce}"
        else:
            return None
        try:
            expires = int(exp_str)
        except ValueError:
            return None
        if expires <= 0 or expires < int(time.time()):
            return None
        expected = hmac.new(
            self._signing_key(settings), payload.encode(), hashlib.sha256
        ).hexdigest()
        if not secrets.compare_digest(sig, expected):
            return None
        if role == "demo" and not settings.demo_mode_enabled:
            return None
        return role

    def verify_session_token(self, token: str | None, settings: Settings) -> bool:
        return self.parse_session_role(token, settings) == "owner"

    @staticmethod
    def _is_https_request(request: Request | None) -> bool:
        if request is None:
            return False
        forwarded_proto = (
            request.headers.get("x-forwarded-proto", "").split(",")[0].strip().lower()
        )
        if forwarded_proto == "https":
            return True
        return request.url.scheme == "https"

    def set_session_cookie(
        self,
        response: Response,
        token: str,
        settings: Settings,
        request: Request | None = None,
    ) -> None:
        is_secure = settings.cookie_secure or self._is_https_request(request)
        response.set_cookie(
            key=self.SESSION_COOKIE_NAME,
            value=token,
            max_age=self.SESSION_TTL_SECONDS,
            httponly=True,
            samesite="lax",
            secure=is_secure,
            path="/",
        )

    def clear_session_cookie(
        self,
        response: Response,
        settings: Settings,
        request: Request | None = None,
    ) -> None:
        is_secure = settings.cookie_secure or self._is_https_request(request)
        response.delete_cookie(
            key=self.SESSION_COOKIE_NAME,
            httponly=True,
            samesite="lax",
            secure=is_secure,
            path="/",
        )

    @staticmethod
    def _client_key(request: Request) -> str:
        forwarded_parts = [
            part.strip()
            for part in request.headers.get("x-forwarded-for", "").split(",")
            if part.strip()
        ]
        if forwarded_parts:
            return forwarded_parts[-1][:64]
        return request.client.host if request.client else "unknown"

    def _prune_tracked_clients(self, now: float) -> None:
        if len(self._failed_logins) < self.MAX_TRACKED_CLIENTS:
            return
        stale_keys = [
            key
            for key, queue in self._failed_logins.items()
            if not queue or now - queue[-1] > self.RATE_WINDOW_SECONDS
        ]
        for key in stale_keys:
            self._failed_logins.pop(key, None)
        while len(self._failed_logins) >= self.MAX_TRACKED_CLIENTS:
            oldest_key = next(iter(self._failed_logins))
            self._failed_logins.pop(oldest_key, None)

    def check_rate_limit(self, request: Request) -> None:
        ip = self._client_key(request)
        now = time.time()
        q = self._failed_logins.get(ip)
        if not q:
            return
        while q and now - q[0] > self.RATE_WINDOW_SECONDS:
            q.popleft()
        if not q:
            self._failed_logins.pop(ip, None)
            return
        if len(q) >= self.RATE_MAX_FAILURES:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many failed login attempts. Please wait 10 minutes.",
            )

    def record_failure(self, request: Request) -> None:
        now = time.time()
        ip = self._client_key(request)
        if ip not in self._failed_logins:
            self._prune_tracked_clients(now)
        self._failed_logins[ip].append(now)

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

    def get_auth_role(self, request: Request, settings: Settings) -> AuthRole | None:
        bearer = self.extract_bearer(request)
        if bearer:
            expected_api = settings.effective_api_token
            if expected_api and secrets.compare_digest(bearer, expected_api):
                return "owner"
            bearer_role = self.parse_session_role(bearer, settings)
            if bearer_role is not None:
                return bearer_role
        cookie_token = request.cookies.get(self.SESSION_COOKIE_NAME)
        return self.parse_session_role(cookie_token, settings)

    def is_authenticated(self, request: Request, settings: Settings) -> bool:
        return self.get_auth_role(request, settings) is not None

    def is_owner(self, request: Request, settings: Settings) -> bool:
        return self.get_auth_role(request, settings) == "owner"

    def require_auth(
        self,
        request: Request,
        settings: Settings = Depends(get_settings),
    ) -> AuthRole:
        role = self.get_auth_role(request, settings)
        if role is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing Authorization Bearer token.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        return role

    def require_owner(
        self,
        request: Request,
        settings: Settings = Depends(get_settings),
    ) -> None:
        role = self.get_auth_role(request, settings)
        if role is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid or missing Authorization Bearer token.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        if role != "owner":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="This action is disabled in Read-Only Demo Mode.",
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
        role = self.get_auth_role(request, settings)
        if role == "owner":
            return
        if role == "demo":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cron endpoints are disabled in Read-Only Demo Mode.",
            )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid cron secret or API token.",
            headers={"WWW-Authenticate": "Bearer"},
        )


auth_manager = AuthManager()
