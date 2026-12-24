"""Run the Twiggy Genie MCP server standalone over Streamable HTTP."""

from __future__ import annotations

import uvicorn

from app.core.config import settings
from mcp_server.server import create_authenticated_mcp_app

app = create_authenticated_mcp_app()


if __name__ == "__main__":
    uvicorn.run(
        "mcp_server.__main__:app",
        host=settings.api_host,
        port=settings.mcp_port,
        reload=False,
    )
