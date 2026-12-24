from __future__ import annotations

import json
from contextvars import ContextVar
from typing import Any, Callable, Dict, Optional

from app.core.database import SessionLocal
from app.core.security import decode_access_token
from app.models.user import User

# Per-request authenticated context propagated into MCP tool executions.
current_bearer_token: ContextVar[Optional[str]] = ContextVar("current_bearer_token", default=None)
current_user_id: ContextVar[Optional[str]] = ContextVar("current_user_id", default=None)


def _extract_bearer_token(scope: Dict[str, Any]) -> Optional[str]:
    headers = scope.get("headers") or []
    for raw_key, raw_val in headers:
        if raw_key.lower() == b"authorization":
            val = raw_val.decode("latin-1").strip()
            parts = val.split(" ", 1)
            if len(parts) == 2 and parts[0].lower() == "bearer" and parts[1].strip():
                return parts[1].strip()
    return None


async def _send_json_error(send: Callable, status_code: int, message: str) -> None:
    body = json.dumps({"error": message}).encode("utf-8")
    headers = [
        (b"content-type", b"application/json"),
        (b"content-length", str(len(body)).encode("ascii")),
    ]
    if status_code == 401:
        headers.append((b"www-authenticate", b"Bearer"))
    await send({"type": "http.response.start", "status": status_code, "headers": headers})
    await send({"type": "http.response.body", "body": body})


class MCPBearerAuthMiddleware:
    """
    ASGI middleware protecting the /mcp Streamable HTTP endpoint.
    Rejects missing, malformed, expired, or unknown-user bearer tokens with HTTP 401.
    """

    def __init__(self, app: Callable):
        self.app = app

    async def __call__(self, scope: Dict[str, Any], receive: Callable, send: Callable) -> None:
        if scope.get("type") != "http":
            await self.app(scope, receive, send)
            return

        # Allow CORS preflight requests through cleanly.
        if scope.get("method", "").upper() == "OPTIONS":
            await self.app(scope, receive, send)
            return

        token = _extract_bearer_token(scope)
        if not token:
            await _send_json_error(
                send, 401, "Missing Bearer token. Pass Authorization: Bearer <token>."
            )
            return

        payload = decode_access_token(token)
        if not payload:
            await _send_json_error(send, 401, "Invalid or expired Bearer token.")
            return

        uid = payload.get("sub")
        if not uid:
            await _send_json_error(send, 401, "Invalid token payload (missing subject).")
            return

        db = SessionLocal()
        try:
            user = db.get(User, uid)
            if not user:
                await _send_json_error(send, 401, "Authenticated user not found.")
                return
        finally:
            db.close()

        tok_reset = current_bearer_token.set(token)
        uid_reset = current_user_id.set(uid)
        try:
            await self.app(scope, receive, send)
        finally:
            current_bearer_token.reset(tok_reset)
            current_user_id.reset(uid_reset)
