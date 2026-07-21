"""Auth: token, WebSocket handshake, dashboard cookie, host/referer validation."""
from __future__ import annotations

import secrets
import time
from typing import Optional

from fastapi import Request, HTTPException, status
from starlette.middleware.base import BaseHTTPMiddleware

from daemon.qpp_daemon.config import load_config, AuthConfig


class AuthToken:
    def __init__(self, token: str, expiry: float):
        self.token = token
        self.expiry = expiry


def generate_token(config: AuthConfig) -> AuthToken:
    token = secrets.token_urlsafe(32)
    expiry = time.time() + config.token_expiry_seconds
    return AuthToken(token=token, expiry=expiry)


def validate_token(token_str: str, expected_token: AuthToken) -> bool:
    if expected_token is None:
        return False
    if time.time() > expected_token.expiry:
        return False
    return secrets.compare_digest(token_str, expected_token.token)


class AuthMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, expected_token: AuthToken):
        super().__init__(app)
        self.expected_token = expected_token

    async def dispatch(self, request: Request, call_next):
        # Skip auth for health/version endpoints
        path = request.url.path
        if path in ("/health", "/version", "/docs"):
            return await call_next(request)

        auth_header = request.headers.get("authorization", "")
        token_str = auth_header.replace("Bearer ", "") if auth_header.startswith("Bearer ") else auth_header
        if not validate_token(token_str, self.expected_token):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
        return await call_next(request)


def validate_host(request: Request, allowed_hosts: set[str] | None = None) -> bool:
    host = request.headers.get("host", "")
    origin = request.headers.get("origin", "")
    referer = request.headers.get("referer", "")
    allowed_hosts = allowed_hosts or {"localhost", "127.0.0.1", "[::1]"}
    # Extract host without port
    host_name = host.split(":")[0] if ":" in host else host
    return host_name in allowed_hosts or host_name in allowed_hosts


def validate_origin_referer(request: Request) -> bool:
    origin = request.headers.get("origin", "")
    referer = request.headers.get("referer", "")
    # For localhost, allow same-origin or missing
    allowed_local = ("localhost", "127.0.0.1", "[::1]")
    for allowed in allowed_local:
        if allowed in (origin or "") or allowed in (referer or ""):
            return True
    return False


class AuthError(Exception):
    code = "AuthError"
    user_message = "Authentication failed. Check your session token or cookie."
    recovery_hint = "Re-authenticate via dashboard or restart the daemon."
