# Twiggy Genie – MCP Server Setup & Client Guide

The Twiggy MCP Server uses the **official Python MCP SDK (`mcp` v2 `MCPServer`)** with **Streamable HTTP** transport and **Bearer token authentication**.

## Endpoint

- Mounted in FastAPI backend: `http://localhost:8000/mcp`
- Optional standalone MCP server (`python -m mcp_server`): `http://localhost:8001/mcp`

## 1. Generate a Bearer Token

```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Bengaluru","budget":500}'
```

Response:
```json
{ "token": "<YOUR_BEARER_JWT>" }
```

## 2. Connect with MCP Inspector

```bash
npx @modelcontextprotocol/inspector
```

1. Select transport: **Streamable HTTP**.
2. URL: `http://localhost:8000/mcp`.
3. Add Header: `Authorization: Bearer <YOUR_BEARER_JWT>`.
4. Click **Connect** and list tools — you should see exactly 8 tools:
   `search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`, `preview_order`, `place_order`, `track_order`, `cancel_order`.

## 3. Claude Desktop / Cursor Configuration

```json
{
  "mcpServers": {
    "twiggy-genie": {
      "url": "https://your-backend-host/mcp",
      "headers": {
        "Authorization": "Bearer <YOUR_BEARER_JWT>"
      }
    }
  }
}
```

## 4. Sample JSON-RPC Calls

### Initialize
```bash
curl -X POST http://localhost:8000/mcp \
  -H "Authorization: Bearer <YOUR_BEARER_JWT>" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{
    "jsonrpc": "2.0",
    "id": 1,
    "method": "initialize",
    "params": {
      "protocolVersion": "2025-03-26",
      "capabilities": {},
      "clientInfo": { "name": "curl-test", "version": "1.0" }
    }
  }'
```

### Call `search_restaurants`
```bash
curl -X POST http://localhost:8000/mcp \
  -H "Authorization: Bearer <YOUR_BEARER_JWT>" \
  -H "Content-Type: application/json" \
  -H "Accept: application/json, text/event-stream" \
  -d '{
    "jsonrpc": "2.0",
    "id": 2,
    "method": "tools/call",
    "params": {
      "name": "search_restaurants",
      "arguments": { "city": "Bengaluru", "max_price": 300, "max_delivery_minutes": 30 }
    }
  }'
```
