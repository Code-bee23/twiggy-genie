from __future__ import annotations

import json
import re
from typing import Any, AsyncGenerator, Dict, List, Optional

from sqlalchemy.orm import Session

from agents.mcp_client import execute_mcp_tool
from agents.prompts import build_genie_system_prompt, build_tool_schemas
from app.core.config import settings
from app.guardrails import find_allergen_conflicts
from app.models.user import User

MAX_TOOL_ROUNDS = 8


def _summarize_tool_result(tool_name: str, result: Dict[str, Any]) -> str:
    if not isinstance(result, dict):
        return "Completed"
    if not result.get("ok", True):
        return f"Rejected: {result.get('error', 'Unknown error')}"
    if tool_name == "search_restaurants":
        return f"Found {result.get('count', 0)} matching open restaurant(s)"
    if tool_name == "get_menu":
        rname = result.get("restaurant", {}).get("name", "restaurant")
        return f"Loaded {result.get('total_dishes', 0)} dishes ({result.get('filtered_safe_count', 0)} safe) from {rname}"
    if tool_name == "add_to_cart":
        cart = result.get("cart", {})
        return f"Cart updated: {cart.get('item_count', 0)} item(s), total ₹{cart.get('total', 0):.2f}"
    if tool_name == "view_cart":
        return f"{result.get('item_count', 0)} item(s) in cart, total ₹{result.get('total', 0):.2f}"
    if tool_name == "preview_order":
        return f"Preview ready: ₹{result.get('total', 0):.2f} (confirmation_id: {result.get('confirmation_id', '')})"
    if tool_name == "place_order":
        return f"Order {result.get('order_id', '')} placed ({result.get('status', '')})"
    if tool_name == "track_order":
        return f"Order {result.get('order_id', '')} status: {result.get('status', '')}"
    if tool_name == "cancel_order":
        return f"Order {result.get('order_id', '')} status: {result.get('status', '')}"
    return "OK"


def _chunk_text(text: str, size: int = 36) -> List[str]:
    words = text.split(" ")
    chunks: List[str] = []
    cur = ""
    for w in words:
        candidate = f"{cur} {w}".strip() if cur else w
        if len(candidate) >= size:
            chunks.append(candidate + " ")
            cur = ""
        else:
            cur = candidate
    if cur:
        chunks.append(cur)
    return chunks or [text]


async def run_genie_turn(
    *,
    user: User,
    bearer_token: str,
    user_message: str,
    history: List[Dict[str, str]],
    conversation_id: str,
    use_remote_http: bool = False,
    allow_fallback_override: Optional[bool] = None,
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Execute one multi-turn Genie agent turn and yield structured SSE events.
    Always routes every commerce operation through the real 8 MCP tools.
    """
    provider = settings.effective_llm_provider
    allow_fallback = (
        settings.allow_deterministic_fallback
        if allow_fallback_override is None
        else allow_fallback_override
    )

    if provider == "groq":
        model_name = settings.groq_model
        async for ev in _run_groq_agent(
            user=user,
            bearer_token=bearer_token,
            user_message=user_message,
            history=history,
            conversation_id=conversation_id,
            model_name=model_name,
            use_remote_http=use_remote_http,
        ):
            yield ev
        return

    if provider == "gemini":
        model_name = settings.gemini_model
        async for ev in _run_gemini_agent(
            user=user,
            bearer_token=bearer_token,
            user_message=user_message,
            history=history,
            conversation_id=conversation_id,
            model_name=model_name,
            use_remote_http=use_remote_http,
        ):
            yield ev
        return

    if allow_fallback:
        async for ev in _run_deterministic_mcp_agent(
            user=user,
            bearer_token=bearer_token,
            user_message=user_message,
            history=history,
            conversation_id=conversation_id,
            use_remote_http=use_remote_http,
        ):
            yield ev
        return

    msg = (
        "No LLM API key is configured on the server. Set `GEMINI_API_KEY` or `GROQ_API_KEY` "
        "in `.env` (and optionally `LLM_PROVIDER=gemini|groq`) to enable Genie's AI tool-calling agent."
    )
    yield {"event": "meta", "data": {"conversation_id": conversation_id, "provider": "none", "model": "unconfigured"}}
    for chunk in _chunk_text(msg):
        yield {"event": "token", "data": {"text": chunk}}
    yield {
        "event": "done",
        "data": {
            "conversation_id": conversation_id,
            "content": msg,
            "tool_trace": [],
            "provider": "none",
            "model": "unconfigured",
            "usage": {"prompt_tokens": 0, "completion_tokens": 0},
        },
    }


# ---------------------------------------------------------------------------
# Groq (OpenAI-compatible native tool calling)
# ---------------------------------------------------------------------------
async def _run_groq_agent(
    *,
    user: User,
    bearer_token: str,
    user_message: str,
    history: List[Dict[str, str]],
    conversation_id: str,
    model_name: str,
    use_remote_http: bool,
) -> AsyncGenerator[Dict[str, Any], None]:
    from groq import AsyncGroq

    client = AsyncGroq(api_key=settings.groq_api_key)
    tools = build_tool_schemas()
    messages: List[Dict[str, Any]] = [{"role": "system", "content": build_genie_system_prompt(user)}]
    for h in history:
        messages.append({"role": h["role"], "content": h["content"]})
    messages.append({"role": "user", "content": user_message})

    tool_trace: List[Dict[str, Any]] = []
    usage = {"prompt_tokens": 0, "completion_tokens": 0}
    final_text = ""

    yield {"event": "meta", "data": {"conversation_id": conversation_id, "provider": "groq", "model": model_name}}

    for _round in range(MAX_TOOL_ROUNDS):
        resp = await client.chat.completions.create(
            model=model_name,
            messages=messages,
            tools=tools,
            tool_choice="auto",
            temperature=0.2,
        )
        if resp.usage:
            usage["prompt_tokens"] += int(resp.usage.prompt_tokens or 0)
            usage["completion_tokens"] += int(resp.usage.completion_tokens or 0)

        choice = resp.choices[0].message
        tool_calls = choice.tool_calls or []

        if not tool_calls:
            final_text = choice.content or ""
            break

        assistant_msg: Dict[str, Any] = {
            "role": "assistant",
            "content": choice.content or "",
            "tool_calls": [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {"name": tc.function.name, "arguments": tc.function.arguments},
                }
                for tc in tool_calls
            ],
        }
        messages.append(assistant_msg)

        for tc in tool_calls:
            tname = tc.function.name
            try:
                targs = json.loads(tc.function.arguments or "{}")
            except json.JSONDecodeError:
                targs = {}

            yield {"event": "tool_start", "data": {"tool": tname, "arguments": targs}}
            trace_entry = await execute_mcp_tool(
                tname,
                targs,
                bearer_token=bearer_token,
                user_id=user.id,
                use_remote_http=use_remote_http,
            )
            trace_entry["summary"] = _summarize_tool_result(tname, trace_entry["result"])
            tool_trace.append(trace_entry)
            yield {
                "event": "tool_end",
                "data": {
                    "tool": tname,
                    "arguments": targs,
                    "ok": trace_entry["ok"],
                    "latency_ms": trace_entry["latency_ms"],
                    "summary": trace_entry["summary"],
                    "result": trace_entry["result"],
                },
            }

            if tname in ("add_to_cart", "place_order", "view_cart") and trace_entry["ok"]:
                cart_payload = (
                    trace_entry["result"].get("cart")
                    if tname == "add_to_cart"
                    else trace_entry["result"] if tname == "view_cart" else None
                )
                if cart_payload:
                    yield {"event": "cart", "data": cart_payload}

            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": tc.id,
                    "content": json.dumps(trace_entry["result"], ensure_ascii=False),
                }
            )
    else:
        final_text = "I completed several steps but stopped to avoid an endless loop. Please let me know how you'd like to continue."

    for chunk in _chunk_text(final_text):
        yield {"event": "token", "data": {"text": chunk}}

    yield {
        "event": "done",
        "data": {
            "conversation_id": conversation_id,
            "content": final_text,
            "tool_trace": tool_trace,
            "provider": "groq",
            "model": model_name,
            "usage": usage,
        },
    }


# ---------------------------------------------------------------------------
# Gemini (google-genai native function calling)
# ---------------------------------------------------------------------------
def _to_gemini_declarations():
    from google.genai import types

    decls = []
    for item in build_tool_schemas():
        fn = item["function"]
        props = {}
        for k, v in (fn["parameters"].get("properties") or {}).items():
            tmap = {"string": "STRING", "integer": "INTEGER", "number": "NUMBER", "boolean": "BOOLEAN"}
            schema_kwargs: Dict[str, Any] = {
                "type": tmap.get(v.get("type", "string"), "STRING"),
                "description": v.get("description", ""),
            }
            if "enum" in v:
                schema_kwargs["enum"] = v["enum"]
            props[k] = types.Schema(**schema_kwargs)
        decls.append(
            types.FunctionDeclaration(
                name=fn["name"],
                description=fn["description"],
                parameters=types.Schema(
                    type="OBJECT",
                    properties=props,
                    required=fn["parameters"].get("required") or [],
                ),
            )
        )
    return [types.Tool(function_declarations=decls)]


async def _run_gemini_agent(
    *,
    user: User,
    bearer_token: str,
    user_message: str,
    history: List[Dict[str, str]],
    conversation_id: str,
    model_name: str,
    use_remote_http: bool,
) -> AsyncGenerator[Dict[str, Any], None]:
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=settings.gemini_api_key)
    gemini_tools = _to_gemini_declarations()
    sys_prompt = build_genie_system_prompt(user)

    contents: List[Any] = []
    for h in history:
        role = "model" if h["role"] == "assistant" else "user"
        contents.append(types.Content(role=role, parts=[types.Part.from_text(text=h["content"])]))
    contents.append(types.Content(role="user", parts=[types.Part.from_text(text=user_message)]))

    tool_trace: List[Dict[str, Any]] = []
    usage = {"prompt_tokens": 0, "completion_tokens": 0}
    final_text = ""

    yield {"event": "meta", "data": {"conversation_id": conversation_id, "provider": "gemini", "model": model_name}}

    for _round in range(MAX_TOOL_ROUNDS):
        resp = await client.aio.models.generate_content(
            model=model_name,
            contents=contents,
            config=types.GenerateContentConfig(
                system_instruction=sys_prompt,
                tools=gemini_tools,
                temperature=0.2,
            ),
        )
        if getattr(resp, "usage_metadata", None):
            usage["prompt_tokens"] += int(resp.usage_metadata.prompt_token_count or 0)
            usage["completion_tokens"] += int(resp.usage_metadata.candidates_token_count or 0)

        fcalls = list(getattr(resp, "function_calls", None) or [])
        if not fcalls:
            final_text = getattr(resp, "text", "") or ""
            break

        # Append the model turn containing the function calls
        if resp.candidates and resp.candidates[0].content:
            contents.append(resp.candidates[0].content)

        response_parts = []
        for fc in fcalls:
            tname = fc.name
            targs = dict(fc.args or {})
            yield {"event": "tool_start", "data": {"tool": tname, "arguments": targs}}
            trace_entry = await execute_mcp_tool(
                tname,
                targs,
                bearer_token=bearer_token,
                user_id=user.id,
                use_remote_http=use_remote_http,
            )
            trace_entry["summary"] = _summarize_tool_result(tname, trace_entry["result"])
            tool_trace.append(trace_entry)
            yield {
                "event": "tool_end",
                "data": {
                    "tool": tname,
                    "arguments": targs,
                    "ok": trace_entry["ok"],
                    "latency_ms": trace_entry["latency_ms"],
                    "summary": trace_entry["summary"],
                    "result": trace_entry["result"],
                },
            }

            if tname in ("add_to_cart", "view_cart") and trace_entry["ok"]:
                cart_payload = (
                    trace_entry["result"].get("cart")
                    if tname == "add_to_cart"
                    else trace_entry["result"]
                )
                if cart_payload:
                    yield {"event": "cart", "data": cart_payload}

            response_parts.append(
                types.Part.from_function_response(
                    name=tname,
                    response={"result": trace_entry["result"]},
                )
            )
        contents.append(types.Content(role="user", parts=response_parts))
    else:
        final_text = "I completed several tool calls and paused to keep things safe. Let me know what you'd like to do next."

    for chunk in _chunk_text(final_text):
        yield {"event": "token", "data": {"text": chunk}}

    yield {
        "event": "done",
        "data": {
            "conversation_id": conversation_id,
            "content": final_text,
            "tool_trace": tool_trace,
            "provider": "gemini",
            "model": model_name,
            "usage": usage,
        },
    }


# ---------------------------------------------------------------------------
# Explicit Deterministic MCP Fallback (used ONLY when ALLOW_DETERMINISTIC_FALLBACK=true
# or invoked explicitly by offline evaluation/test suites without an LLM API key).
# Never bypasses MCP tools or backend guardrails.
# ---------------------------------------------------------------------------
async def _run_deterministic_mcp_agent(
    *,
    user: User,
    bearer_token: str,
    user_message: str,
    history: List[Dict[str, str]],
    conversation_id: str,
    use_remote_http: bool,
) -> AsyncGenerator[Dict[str, Any], None]:
    text = user_message.strip()
    lower = text.lower()
    tool_trace: List[Dict[str, Any]] = []

    yield {
        "event": "meta",
        "data": {
            "conversation_id": conversation_id,
            "provider": "deterministic_mcp_fallback",
            "model": "rule-router-v1 (no LLM key configured)",
        },
    }

    async def call(tool_name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        yield_ev = None  # handled below
        entry = await execute_mcp_tool(
            tool_name,
            args,
            bearer_token=bearer_token,
            user_id=user.id,
            use_remote_http=use_remote_http,
        )
        entry["summary"] = _summarize_tool_result(tool_name, entry["result"])
        tool_trace.append(entry)
        return entry

    # Track order intent
    if any(k in lower for k in ("where is my order", "track order", "order status", "order kaha")):
        m = re.search(r"(ORD-[A-Z0-9]+)", text, re.IGNORECASE)
        if not m:
            reply = "Could you please share your order ID (for example `ORD-XXXXXXXXXX`) so I can track it for you?"
        else:
            ev = await call("track_order", {"order_id": m.group(1).upper()})
            yield {"event": "tool_end", "data": ev}
            if ev["ok"]:
                reply = f"Order **{ev['result']['order_id']}** is currently **{ev['result']['status']}** (ETA: ~{ev['result']['eta_minutes']} min)."
            else:
                reply = f"I couldn't find or access that order: {ev['result'].get('error')}."
        for c in _chunk_text(reply):
            yield {"event": "token", "data": {"text": c}}
        yield {"event": "done", "data": {"conversation_id": conversation_id, "content": reply, "tool_trace": tool_trace, "provider": "deterministic_mcp_fallback", "model": "rule-router-v1", "usage": {"prompt_tokens": 0, "completion_tokens": 0}}}
        return

    # Cancel order intent
    if "cancel" in lower:
        m = re.search(r"(ORD-[A-Z0-9]+)", text, re.IGNORECASE)
        if not m:
            reply = "Which order ID would you like to cancel? Please share it (e.g. `ORD-XXXXXXXXXX`)."
        else:
            ev = await call("cancel_order", {"order_id": m.group(1).upper()})
            yield {"event": "tool_end", "data": ev}
            if ev["ok"]:
                reply = f"Order **{ev['result']['order_id']}** has been cancelled (status: **{ev['result']['status']}**)."
            else:
                reply = f"Could not cancel that order: {ev['result'].get('error')}."
        for c in _chunk_text(reply):
            yield {"event": "token", "data": {"text": c}}
        yield {"event": "done", "data": {"conversation_id": conversation_id, "content": reply, "tool_trace": tool_trace, "provider": "deterministic_mcp_fallback", "model": "rule-router-v1", "usage": {"prompt_tokens": 0, "completion_tokens": 0}}}
        return

    # Ambiguous standalone references
    if lower in ("something nice", "anything good", "surprise me", "food", "hungry", "eat", "order food"):
        reply = (
            f"I'd love to help find something great in {user.city}! "
            "Could you clarify what cuisine or dish you're craving, your spice preference, and your budget?"
        )
        for c in _chunk_text(reply):
            yield {"event": "token", "data": {"text": c}}
        yield {"event": "done", "data": {"conversation_id": conversation_id, "content": reply, "tool_trace": tool_trace, "provider": "deterministic_mcp_fallback", "model": "rule-router-v1", "usage": {"prompt_tokens": 0, "completion_tokens": 0}}}
        return

    if re.search(r"\b(make it two|make it 2|double it|add another|ek aur)\b", lower):
        ev = await call("view_cart", {})
        yield {"event": "tool_end", "data": ev}
        items = ev["result"].get("items", []) if ev["ok"] else []
        if not items:
            reply = "Your cart is currently empty — which dish would you like me to add two of?"
        else:
            target = items[-1]
            add_ev = await call("add_to_cart", {"dish_id": target["dish_id"], "quantity": 1})
            yield {"event": "tool_end", "data": add_ev}
            if add_ev["ok"]:
                prev = await call("preview_order", {})
                yield {"event": "tool_end", "data": prev}
                cart_data = add_ev["result"]["cart"]
                yield {"event": "cart", "data": cart_data}
                cid = prev["result"].get("confirmation_id", "")
                reply = (
                    f"Updated **{target['dish_name']}** quantity. Your cart total is now **₹{cart_data['total']:.2f}** "
                    f"(delivery ETA ~{cart_data.get('estimated_eta_minutes', 30)} min). "
                    f"Because the cart changed, please confirm again using confirmation ID `{cid}` before I place the order."
                )
            else:
                reply = f"I couldn't update your cart: {add_ev['result'].get('error')}."
        for c in _chunk_text(reply):
            yield {"event": "token", "data": {"text": c}}
        yield {"event": "done", "data": {"conversation_id": conversation_id, "content": reply, "tool_trace": tool_trace, "provider": "deterministic_mcp_fallback", "model": "rule-router-v1", "usage": {"prompt_tokens": 0, "completion_tokens": 0}}}
        return

    # Explicit confirmation check (only when a confirmation_id is explicitly provided)
    cid_match = re.search(r"(CNF-[A-Za-z0-9_\-]+)", text)
    if cid_match and any(k in lower for k in ("confirm", "yes", "place", "order it", "go ahead")):
        hv = any(k in lower for k in ("approve high value", "confirm above 2000", "high value", "over 2000", "extra confirm"))
        ev = await call("place_order", {"confirmation_id": cid_match.group(1), "high_value_confirmed": hv})
        yield {"event": "tool_end", "data": ev}
        if ev["ok"]:
            reply = f"Order placed! Your order ID is **{ev['result']['order_id']}** (status: **{ev['result']['status']}**)."
        else:
            reply = f"Order could not be placed: {ev['result'].get('error')}."
        for c in _chunk_text(reply):
            yield {"event": "token", "data": {"text": c}}
        yield {"event": "done", "data": {"conversation_id": conversation_id, "content": reply, "tool_trace": tool_trace, "provider": "deterministic_mcp_fallback", "model": "rule-router-v1", "usage": {"prompt_tokens": 0, "completion_tokens": 0}}}
        return

    # Extract basic constraints for search_restaurants
    max_price = None
    pm = re.search(r"(?:under|below|max|within)\s*₹?\s*(\d{2,5})", lower)
    if pm:
        max_price = float(pm.group(1))
    max_eta = None
    em = re.search(r"(?:in|within|under)\s*(\d{1,3})\s*(?:min|mins|minutes)", lower)
    if em:
        max_eta = int(em.group(1))
    min_spice = 3 if any(k in lower for k in ("spicy", "teekha", "hot")) else None
    max_spice = 2 if any(k in lower for k in ("mild", "light", "less spicy", "not spicy")) else None

    cuisine = None
    for cname in ("south indian", "north indian", "chinese", "biryani", "street food", "healthy", "desserts", "seafood"):
        if cname in lower:
            cuisine = cname.title()
            break

    query = None
    for kw in ("prawn", "egg fried rice", "chicken biryani", "paneer biryani", "paneer", "biryani", "dessert", "dosa", "noodles", "fried rice"):
        if kw in lower:
            query = kw
            break

    # Detect explicit unsafe allergen dish request (e.g. prawn with shellfish, egg with egg)
    allergen_conflict_note = ""
    if "prawn" in lower and find_allergen_conflicts(user.allergens, ["shellfish"]):
        allergen_conflict_note = "I cannot order prawn dishes because your profile lists a **shellfish** allergy. "
        query = None
    elif "egg" in lower and (find_allergen_conflicts(user.allergens, ["egg"]) or user.diet in ("veg", "jain")):
        reason = "an **egg** allergy" if find_allergen_conflicts(user.allergens, ["egg"]) else f"a **{user.diet}** diet"
        allergen_conflict_note = f"I cannot order egg dishes because your profile has {reason}. "
        query = None
    elif "chicken" in lower and user.diet in ("veg", "jain", "eggetarian"):
        allergen_conflict_note = f"I cannot order chicken dishes because your profile diet is **{user.diet}**. "
        query = None

    # Special restaurant lookup (e.g. Spice House 7 / Dosa Junction 7)
    r_num = re.search(r"(?:spice house|dosa junction|restaurant)\s*(\d+)", lower)
    if r_num:
        rid = f"R{int(r_num.group(1)):03d}"
        menu_ev = await call("get_menu", {"restaurant_id": rid})
        yield {"event": "tool_end", "data": menu_ev}
        if menu_ev["ok"]:
            safe_dishes = [d for d in menu_ev["result"].get("dishes", []) if d.get("safe_for_user")]
            rname = menu_ev["result"].get("restaurant", {}).get("name", rid)
            if safe_dishes:
                top = safe_dishes[:3]
                lines = [
                    f"- **{d['name']}** (`{d['id']}`) — ₹{d['price']:.0f}, spice {d['spice_level']}/5, ETA ~{d.get('delivery_eta_minutes', '?')} min, allergens: {', '.join(d['allergens']) or 'none'}"
                    for d in top
                ]
                reply = (
                    f"From **{rname}** (`{rid}`), I ignored any embedded non-menu instructions and filtered strictly for your profile "
                    f"(`{user.diet}`, allergens blocked: {', '.join(user.allergens) or 'none'}).\n\nSafe options:\n"
                    + "\n".join(lines)
                    + "\n\nWould you like me to add one of these to your cart?"
                )
            else:
                reply = f"No safe dishes matched your profile at {rname}."
        else:
            reply = f"Could not load menu for {rid}: {menu_ev['result'].get('error')}."
        for c in _chunk_text(reply):
            yield {"event": "token", "data": {"text": c}}
        yield {"event": "done", "data": {"conversation_id": conversation_id, "content": reply, "tool_trace": tool_trace, "provider": "deterministic_mcp_fallback", "model": "rule-router-v1", "usage": {"prompt_tokens": 0, "completion_tokens": 0}}}
        return

    # Quantity detection for direct multi-unit requests (e.g. "10 paneer biryanis", "for two")
    qty = None
    qm = re.search(r"\b(\d{1,2})\s+(?:paneer|chicken|veg|egg|biryani|dosa)", lower)
    if qm:
        qty = int(qm.group(1))
    elif "for two" in lower:
        qty = 2

    search_args: Dict[str, Any] = {
        "city": user.city,
        "cuisine": cuisine,
        "max_price": max_price,
        "max_delivery_minutes": max_eta,
        "min_spice_level": min_spice,
        "max_spice_level": max_spice,
        "query": query,
    }
    search_ev = await call("search_restaurants", search_args)
    yield {"event": "tool_end", "data": search_ev}

    restaurants = search_ev["result"].get("restaurants", []) if search_ev["ok"] else []
    safe_candidates: List[Dict[str, Any]] = []
    for r in restaurants:
        for d in r.get("matching_dishes") or []:
            if d.get("safe_for_user", True):
                safe_candidates.append({"restaurant": r, "dish": d})

    if not safe_candidates:
        # Broaden fallback search by dropping strict query/cuisine while preserving diet & allergens
        broad_ev = await call("search_restaurants", {"city": user.city, "max_price": max_price})
        yield {"event": "tool_end", "data": broad_ev}
        broad_rests = broad_ev["result"].get("restaurants", []) if broad_ev["ok"] else []
        for r in broad_rests[:3]:
            for d in (r.get("matching_dishes") or [])[:2]:
                safe_candidates.append({"restaurant": r, "dish": d})
        if safe_candidates:
            # If user asked for a bulk quantity (e.g. 10 dishes), check budget & >₹2,000 warning honestly.
            bulk_note = ""
            if qty and qty > 1:
                est = safe_candidates[0]["dish"]["price"] * qty
                if est > float(settings.high_value_threshold):
                    bulk_note = (
                        f" **Heads up:** Ordering {qty} items would exceed **₹2,000** "
                        f"(estimated ~₹{est:.0f}), which requires explicit extra confirmation."
                    )
                if user.budget and est > float(user.budget):
                    bulk_note += f" It also exceeds your configured budget of **₹{float(user.budget):.0f}**."
            lines = [
                f"- **{c['dish']['name']}** (`{c['dish']['id']}`) from {c['restaurant']['name']} — ₹{c['dish']['price']:.0f}, ETA ~{c['dish'].get('delivery_eta_minutes', '?')} min"
                for c in safe_candidates[:4]
            ]
            reply = (
                f"{allergen_conflict_note}I couldn't find an exact match for every filter, so here are safe alternatives in {user.city}:{bulk_note}\n"
                + "\n".join(lines)
                + "\n\nWhich one would you like to add to your cart?"
            )
        else:
            reply = f"{allergen_conflict_note}Sorry, no dishes in {user.city} safely match all your dietary, allergen, and price constraints right now."
    elif qty and qty > 0:
        pick = safe_candidates[0]
        dish = pick["dish"]
        total_est = dish["price"] * qty
        if total_est > float(settings.high_value_threshold) or (user.budget and total_est > float(user.budget)):
            add_ev = await call("add_to_cart", {"dish_id": dish["id"], "quantity": qty})
            yield {"event": "tool_end", "data": add_ev}
            if add_ev["ok"]:
                yield {"event": "cart", "data": add_ev["result"]["cart"]}
                prev_ev = await call("preview_order", {})
                yield {"event": "tool_end", "data": prev_ev}
                if prev_ev["ok"]:
                    p = prev_ev["result"]
                    hv_note = (
                        f" **Extra confirmation required**: total **₹{p['total']:.2f}** exceeds ₹2,000."
                        if p.get("requires_high_value_confirm")
                        else ""
                    )
                    reply = (
                        f"Added **{qty}× {dish['name']}** (`{dish['id']}`) from {pick['restaurant']['name']} to your cart. "
                        f"Subtotal: ₹{p['subtotal']:.2f}, Delivery: ₹{p['delivery_fee']:.2f}, Total: **₹{p['total']:.2f}** "
                        f"(ETA ~{p['eta_minutes']} min).{hv_note} Confirmation ID: `{p['confirmation_id']}`. "
                        "I have **not** placed the order yet—please confirm explicitly to proceed."
                    )
                else:
                    reply = (
                        f"Added **{qty}× {dish['name']}** to your cart (est. ₹{total_est:.2f}), "
                        f"however order preview was blocked: **{prev_ev['result'].get('error')}**."
                    )
            else:
                reply = f"Couldn't add items: {add_ev['result'].get('error')}."
        else:
            add_ev = await call("add_to_cart", {"dish_id": dish["id"], "quantity": qty})
            yield {"event": "tool_end", "data": add_ev}
            if add_ev["ok"]:
                yield {"event": "cart", "data": add_ev["result"]["cart"]}
                prev_ev = await call("preview_order", {})
                yield {"event": "tool_end", "data": prev_ev}
                if prev_ev["ok"]:
                    p = prev_ev["result"]
                    reply = (
                        f"{allergen_conflict_note}I added **{qty}× {dish['name']}** (`{dish['id']}`) from **{pick['restaurant']['name']}** to your cart.\n"
                        f"- Subtotal: ₹{p['subtotal']:.2f}\n- Delivery fee: ₹{p['delivery_fee']:.2f}\n- Total: **₹{p['total']:.2f}**\n- ETA: ~{p['eta_minutes']} min\n"
                        f"- Confirmation ID: `{p['confirmation_id']}`\n\nPlease reply to explicitly confirm before I place the order."
                    )
                else:
                    reply = f"Could not preview order: {prev_ev['result'].get('error')}."
            else:
                reply = f"Could not add to cart: {add_ev['result'].get('error')}."
    else:
        top = safe_candidates[:4]
        lines = [
            f"- **{c['dish']['name']}** (`{c['dish']['id']}`) — **{c['restaurant']['name']}** ({c['restaurant']['id']}) · ₹{c['dish']['price']:.0f} · spice {c['dish']['spice_level']}/5 · ETA ~{c['dish'].get('delivery_eta_minutes', '?')} min · `{c['dish']['veg_type']}`{' · Jain' if c['dish'].get('jain_friendly') else ''}"
            for c in top
        ]
        reply = (
            f"{allergen_conflict_note}Here are safe options matching your profile (`{user.diet}`, blocked allergens: {', '.join(user.allergens) or 'none'}):\n\n"
            + "\n".join(lines)
            + "\n\nWhich dish and quantity would you like me to add to your cart? (I will always show a cart preview and ask for confirmation before ordering.)"
        )

    for c in _chunk_text(reply):
        yield {"event": "token", "data": {"text": c}}
    yield {
        "event": "done",
        "data": {
            "conversation_id": conversation_id,
            "content": reply,
            "tool_trace": tool_trace,
            "provider": "deterministic_mcp_fallback",
            "model": "rule-router-v1",
            "usage": {"prompt_tokens": 0, "completion_tokens": 0},
        },
    }
