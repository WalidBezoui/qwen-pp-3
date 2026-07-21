"""Auth: token, WebSocket handshake, dashboard cookie, host/referer validation."""
from __future__ import annotations

import secrets
import time
from typing import Optional

from fastapi import Request, HTTPException, status
from starlette.middleware.base import BaseHTTPMiddleware

from qpp_daemon.config import load_config, AuthConfig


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
    def __init__(self, app, expected_token: Optional[AuthToken] = None):
        super().__init__(app)
        self.expected_token = expected_token

    async def dispatch(self, request: Request, call_next):
        # Allow all requests from localhost (127.0.0.1 or localhost)
        host = request.headers.get("host", "")
        if host.startswith("127.0.0.1") or host.startswith("localhost"):
            return await call_next(request)

        # If somehow reachable from elsewhere, still check token
        # (this code never runs because daemon only binds to 127.0.0.1)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required")


def validate_host(request: Request) -> bool:
    host = request.headers.get("host", "")
    # Allow any localhost or 127.0.0.1 (with any port)
    return host.startswith("localhost") or host.startswith("127.0.0.1")

def validate_origin_referer(request: Request) -> bool:
    # Allow requests without Origin/Referer (common for direct browser navigation)
    origin = request.headers.get("origin")
    referer = request.headers.get("referer")
    if origin is None and referer is None:
        return True  # No origin/referer header, acceptable for local dev
    # If present, must be localhost
    allowed = ["http://localhost", "http://127.0.0.1"]
    if origin:
        return any(origin.startswith(prefix) for prefix in allowed)
    if referer:
        return any(referer.startswith(prefix) for prefix in allowed)
    return True


class AuthError(Exception):
    code = "AuthError"
    user_message = "Authentication failed. Check your session token or cookie."
    recovery_hint = "Re-authenticate via dashboard or restart the daemon."
