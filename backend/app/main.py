from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import auth, cart, chat, orders, profile, restaurants
from app.core.config import settings
from app.core.database import SessionLocal, init_db
from app.models.dish import Dish
from app.models.restaurant import Restaurant
from app.services.order_simulator import run_order_simulator
from app.services.seeder import seed_dataset
from mcp_server.commerce_client import set_in_process_app
from mcp_server.server import create_authenticated_mcp_app, mcp

logger = logging.getLogger("twiggy.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # 1. Ensure schema exists
    init_db()

    # 2. Seed dataset automatically if empty (repeatable, idempotent)
    db = SessionLocal()
    try:
        r_count = db.query(Restaurant).count()
        d_count = db.query(Dish).count()
        if r_count < 120 or d_count < 3000:
            try:
                stats = seed_dataset(db)
                logger.info("Seeded Twiggy dataset: %s", stats)
            except FileNotFoundError as exc:
                logger.warning("Dataset seed skipped: %s", exc)
    finally:
        db.close()

    # 3. Start background order lifecycle simulator
    stop_event = asyncio.Event()
    sim_task = asyncio.create_task(run_order_simulator(stop_event))

    # 4. Run MCP Streamable HTTP session manager lifespan if available
    session_mgr = getattr(mcp, "session_manager", None)
    if session_mgr is not None:
        async with session_mgr.run():
            yield
    else:
        yield

    stop_event.set()
    sim_task.cancel()
    try:
        await sim_task
    except asyncio.CancelledError:
        pass


app = FastAPI(
    title="Twiggy Genie API & MCP Server",
    version="1.0.0",
    description=(
        "AI-powered food ordering platform featuring a FastAPI Commerce API, "
        "authenticated Streamable HTTP MCP server (/mcp), and Genie conversational agent."
    ),
    lifespan=lifespan,
)

# Register in-process ASGI adapter so MCP tools mounted inside this app call the
# exact same FastAPI REST endpoints and auth dependencies cleanly.
set_in_process_app(app)

_cors_origins = settings.cors_origin_list or ["*"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    # Bearer-token auth does not require cookies; avoid Starlette wildcard+credentials issues.
    allow_credentials="*" not in _cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)

# REST API routers
app.include_router(auth.router)
app.include_router(profile.router)
app.include_router(restaurants.router)
app.include_router(cart.router)
app.include_router(orders.router)
app.include_router(chat.router)


@app.get("/health")
def health():
    db = SessionLocal()
    try:
        return {
            "status": "ok",
            "restaurants": db.query(Restaurant).count(),
            "dishes": db.query(Dish).count(),
            "llm_provider": settings.effective_llm_provider,
            "mcp_endpoint": "/mcp",
        }
    finally:
        db.close()


# Mount authenticated MCP Streamable HTTP endpoint at /mcp.
# Normalize exact /mcp (no trailing slash) -> /mcp/ via lightweight middleware so MCP
# clients posting to /mcp never hit a 307 redirect.
_mcp_asgi_app = create_authenticated_mcp_app(streamable_http_path="/")


@app.middleware("http")
async def _normalize_mcp_path(request, call_next):
    if request.scope.get("path") == "/mcp":
        request.scope["path"] = "/mcp/"
        request.scope["raw_path"] = b"/mcp/"
    return await call_next(request)


app.mount("/mcp", _mcp_asgi_app)
