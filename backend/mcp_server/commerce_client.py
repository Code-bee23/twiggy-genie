from __future__ import annotations

from typing import Any, Dict, Optional

import httpx

from app.core.config import settings
from mcp_server.auth import current_bearer_token

# Optional ASGI app hook so in-process tests / evals hit the exact same FastAPI REST endpoints
# without needing a separate listening TCP port.
_in_process_asgi_app: Any = None


def set_in_process_app(app: Any) -> None:
    global _in_process_asgi_app
    _in_process_asgi_app = app


class CommerceAPIError(RuntimeError):
    def __init__(self, status_code: int, message: str):
        super().__init__(message)
        self.status_code = status_code
        self.message = message


async def call_commerce_api(
    method: str,
    path: str,
    *,
    bearer_token: Optional[str] = None,
    params: Optional[Dict[str, Any]] = None,
    json_body: Optional[Dict[str, Any]] = None,
) -> Any:
    token = bearer_token or current_bearer_token.get()
    if not token:
        raise CommerceAPIError(401, "Missing authenticated Bearer token for Commerce API call.")

    headers = {"Authorization": f"Bearer {token}"}
    clean_params = {k: v for k, v in (params or {}).items() if v is not None}

    if _in_process_asgi_app is not None:
        transport = httpx.ASGITransport(app=_in_process_asgi_app)
        async with httpx.AsyncClient(
            transport=transport, base_url="http://twiggy.internal", timeout=30.0
        ) as client:
            resp = await client.request(
                method, path, headers=headers, params=clean_params, json=json_body
            )
    else:
        base_url = settings.commerce_api_base_url.rstrip("/")
        async with httpx.AsyncClient(base_url=base_url, timeout=30.0) as client:
            resp = await client.request(
                method, path, headers=headers, params=clean_params, json=json_body
            )

    if resp.status_code >= 400:
        try:
            err_json = resp.json()
            detail = err_json.get("detail") or err_json.get("error") or resp.text
        except Exception:
            detail = resp.text
        raise CommerceAPIError(resp.status_code, str(detail))

    return resp.json()
