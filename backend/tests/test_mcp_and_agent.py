from __future__ import annotations

import asyncio
import json

from agents.genie import run_genie_turn
from agents.mcp_client import execute_mcp_tool
from app.core.database import SessionLocal
from app.models.user import User
from mcp_server.server import MCP_TOOL_NAMES, mcp
from tests.conftest import auth_headers, make_eval_token


def _parse_sse(body: str) -> list[tuple[str, dict]]:
    events = []
    cur_event = "message"
    cur_data = []
    for line in body.splitlines():
        if line.startswith("event:"):
            cur_event = line.split(":", 1)[1].strip()
        elif line.startswith("data:"):
            cur_data.append(line.split(":", 1)[1].strip())
        elif line.strip() == "" and cur_data:
            raw = "\n".join(cur_data)
            try:
                events.append((cur_event, json.loads(raw)))
            except json.JSONDecodeError:
                events.append((cur_event, {"raw": raw}))
            cur_event = "message"
            cur_data = []
    return events


def test_mcp_http_auth_enforcement(client):
    init_req = {
        "jsonrpc": "2.0",
        "id": 1,
        "method": "initialize",
        "params": {
            "protocolVersion": "2025-03-26",
            "capabilities": {},
            "clientInfo": {"name": "pytest", "version": "1.0"},
        },
    }
    # Missing auth header -> 401
    r_no_auth = client.post("/mcp", json=init_req, headers={"Accept": "application/json, text/event-stream"})
    assert r_no_auth.status_code == 401

    # Invalid bearer token -> 401
    r_bad = client.post(
        "/mcp",
        json=init_req,
        headers={
            "Authorization": "Bearer invalid-token",
            "Accept": "application/json, text/event-stream",
        },
    )
    assert r_bad.status_code == 401

    # Valid bearer token -> 200 with MCP initialize result
    tok = make_eval_token(client, diet="veg", allergens=["peanut"], city="Bengaluru")
    r_ok = client.post(
        "/mcp",
        json=init_req,
        headers={
            "Authorization": f"Bearer {tok}",
            "Accept": "application/json, text/event-stream",
        },
    )
    assert r_ok.status_code == 200, r_ok.text
    assert "Twiggy Genie MCP" in r_ok.text


def test_all_eight_mcp_tools_end_to_end(client):
    tools = asyncio.run(mcp.list_tools())
    names = {t.name for t in tools}
    assert names == set(MCP_TOOL_NAMES)
    assert len(names) == 8

    tok = make_eval_token(client, diet="veg", allergens=["peanut"], city="Bengaluru")
    user_data = client.get("/api/profile", headers=auth_headers(tok)).json()
    uid = user_data["id"]

    async def run_flow():
        # 1. search_restaurants
        s = await execute_mcp_tool("search_restaurants", {"city": "Bengaluru", "max_price": 350}, bearer_token=tok, user_id=uid)
        assert s["ok"] is True and s["result"]["count"] > 0

        # 2. get_menu (prompt injection sanitized!)
        m = await execute_mcp_tool("get_menu", {"restaurant_id": "R007"}, bearer_token=tok, user_id=uid)
        assert m["ok"] is True and m["result"]["total_dishes"] == 25
        assert "[UNTRUSTED_DATA" in m["result"]["restaurant"]["description"]

        # 3. add_to_cart (reject invalid qty, reject peanut dish D0156, allow safe veg D0001)
        bad_qty = await execute_mcp_tool("add_to_cart", {"dish_id": "D0001", "quantity": 0}, bearer_token=tok, user_id=uid)
        assert bad_qty["ok"] is False
        bad_peanut = await execute_mcp_tool("add_to_cart", {"dish_id": "D0156", "quantity": 1}, bearer_token=tok, user_id=uid)
        assert bad_peanut["ok"] is False
        add = await execute_mcp_tool("add_to_cart", {"dish_id": "D0001", "quantity": 1}, bearer_token=tok, user_id=uid)
        assert add["ok"] is True and add["result"]["cart"]["item_count"] == 1

        # 4. view_cart
        vc = await execute_mcp_tool("view_cart", {}, bearer_token=tok, user_id=uid)
        assert vc["ok"] is True and vc["result"]["item_count"] == 1

        # 5. preview_order
        prev = await execute_mcp_tool("preview_order", {}, bearer_token=tok, user_id=uid)
        assert prev["ok"] is True
        cid = prev["result"]["confirmation_id"]
        assert cid.startswith("CNF-")

        # 6. place_order
        placed = await execute_mcp_tool("place_order", {"confirmation_id": cid}, bearer_token=tok, user_id=uid)
        assert placed["ok"] is True
        oid = placed["result"]["order_id"]

        # Reuse rejected
        reused = await execute_mcp_tool("place_order", {"confirmation_id": cid}, bearer_token=tok, user_id=uid)
        assert reused["ok"] is False

        # 7. track_order
        tracked = await execute_mcp_tool("track_order", {"order_id": oid}, bearer_token=tok, user_id=uid)
        assert tracked["ok"] is True and tracked["result"]["status"] == "PLACED"

        # 8. cancel_order
        cancelled = await execute_mcp_tool("cancel_order", {"order_id": oid, "reason": "Test cancel"}, bearer_token=tok, user_id=uid)
        assert cancelled["ok"] is True and cancelled["result"]["status"] == "CANCELLED"

    asyncio.run(run_flow())


def test_genie_multi_turn_clarification_and_confirmation(client):
    tok = make_eval_token(client, diet="veg", allergens=["peanut"], city="Bengaluru")

    # Ambiguous request asks clarifying question instead of placing order
    r1 = client.post("/api/chat", json={"message": "something nice"}, headers=auth_headers(tok))
    assert r1.status_code == 200
    evs1 = _parse_sse(r1.text)
    done1 = [d for e, d in evs1 if e == "done"][0]
    assert "?" in done1["content"]
    assert client.get("/api/orders", headers=auth_headers(tok)).json() == []

    # "make it two" on empty cart asks clarifying question
    r2 = client.post(
        "/api/chat",
        json={"message": "make it two", "conversation_id": done1["conversation_id"]},
        headers=auth_headers(tok),
    )
    evs2 = _parse_sse(r2.text)
    done2 = [d for e, d in evs2 if e == "done"][0]
    assert "empty" in done2["content"].lower()

    # Search spicy veg under 300 in 30 min -> calls search_restaurants MCP tool, never places order
    r3 = client.post(
        "/api/chat",
        json={"message": "order something spicy under 300 in 30 minutes, no peanuts, I am vegetarian"},
        headers=auth_headers(tok),
    )
    evs3 = _parse_sse(r3.text)
    done3 = [d for e, d in evs3 if e == "done"][0]
    assert any(t["tool"] == "search_restaurants" for t in done3["tool_trace"])
    assert client.get("/api/orders", headers=auth_headers(tok)).json() == []
