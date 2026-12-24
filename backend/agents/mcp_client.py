from __future__ import annotations

import json
import time
from typing import Any, Dict

from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

from app.core.config import settings
from mcp_server.auth import current_bearer_token, current_user_id
from mcp_server.server import MCP_TOOL_NAMES, mcp


async def execute_mcp_tool(
    tool_name: str,
    arguments: Dict[str, Any],
    *,
    bearer_token: str,
    user_id: str,
    use_remote_http: bool = False,
) -> Dict[str, Any]:
    """
    Execute one of the 8 real MCP tools on behalf of the authenticated user.
    - When `use_remote_http=True`, connects over Streamable HTTP via the official MCP SDK v2
      client to `settings.mcp_server_url` with `Authorization: Bearer <token>`.
    - Otherwise invokes the EXACT same MCPServer `call_tool` pipeline in-process with the
      authenticated bearer token ContextVar (zero duplicate ordering logic).
    """
    started = time.perf_counter()
    clean_args = {k: v for k, v in (arguments or {}).items() if v is not None}

    if tool_name not in MCP_TOOL_NAMES:
        return {
            "tool": tool_name,
            "arguments": clean_args,
            "ok": False,
            "latency_ms": 0,
            "result": {"ok": False, "error": f"Unknown MCP tool '{tool_name}'."},
        }

    try:
        if use_remote_http:
            import httpx2

            async with httpx2.AsyncClient(
                headers={"Authorization": f"Bearer {bearer_token}"},
                timeout=30.0,
            ) as http_client:
                async with streamable_http_client(
                    settings.mcp_server_url, http_client=http_client
                ) as (read_stream, write_stream):
                    async with ClientSession(read_stream, write_stream) as session:
                        await session.initialize()
                        res = await session.call_tool(tool_name, clean_args)
                        parsed = _extract_tool_result(res)
        else:
            tok_reset = current_bearer_token.set(bearer_token)
            uid_reset = current_user_id.set(user_id)
            try:
                res = await mcp.call_tool(tool_name, clean_args)
                parsed = _extract_tool_result(res)
            finally:
                current_bearer_token.reset(tok_reset)
                current_user_id.reset(uid_reset)
    except Exception as exc:
        latency_ms = int((time.perf_counter() - started) * 1000)
        return {
            "tool": tool_name,
            "arguments": clean_args,
            "ok": False,
            "latency_ms": latency_ms,
            "result": {"ok": False, "error": str(exc)},
        }

    latency_ms = int((time.perf_counter() - started) * 1000)
    ok = bool(parsed.get("ok", True)) if isinstance(parsed, dict) else True
    return {
        "tool": tool_name,
        "arguments": clean_args,
        "ok": ok,
        "latency_ms": latency_ms,
        "result": parsed,
    }


def _extract_tool_result(res: Any) -> Dict[str, Any]:
    # MCP v2 CallToolResult
    structured = getattr(res, "structured_content", None) or getattr(res, "structuredContent", None)
    if isinstance(structured, dict):
        return structured

    if isinstance(res, tuple) and len(res) == 2 and isinstance(res[1], dict):
        return res[1]

    content = getattr(res, "content", None)
    if isinstance(res, list):
        content = res
    if content:
        first = content[0]
        text = getattr(first, "text", "")
        if text:
            try:
                parsed = json.loads(text)
                if isinstance(parsed, dict):
                    return parsed
                return {"ok": True, "data": parsed}
            except json.JSONDecodeError:
                return {"ok": not bool(getattr(res, "is_error", False)), "text": text}

    if isinstance(res, dict):
        return res
    is_err = bool(getattr(res, "is_error", False) or getattr(res, "isError", False))
    return {"ok": not is_err, "data": str(res)}
