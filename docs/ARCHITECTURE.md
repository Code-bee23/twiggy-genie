# Twiggy Genie – System Architecture

Twiggy Genie is a production-minded AI food ordering platform built around three independent, strictly layered components sharing a single source of truth.

## 1. Component Responsibilities

```mermaid
flowchart LR
    U[User / Browser] -->|REST + SSE + JWT| FE[Next.js Frontend]
    FE -->|REST + SSE| API[FastAPI Commerce API]
    EXT[External MCP Client] -->|Streamable HTTP /mcp + Bearer| MCP[Twiggy MCP Server]
    API --> GENIE[Genie AI Agent]
    GENIE -->|Exact 8 MCP Tools| MCP
    MCP -->|Authenticated HTTP/ASGI| API
    API --> GR[Server-Side Guardrails]
    API --> DB[(PostgreSQL / SQLite)]
    API --> SIM[Order Lifecycle Simulator]
```

### A. Twiggy Commerce API (`backend/app/`)
- **Source of truth** for users, profiles, restaurants (`R001–R120`), dishes (`D0001–D3000`), carts, order confirmations, orders, and conversations.
- Handles JWT authentication, bcrypt password hashing, Haversine ETA calculations (`prep_minutes + travel_minutes`), and automated evaluation user provisioning (`POST /api/eval/token`).
- Enforces **all** dietary, allergen, budget, high-value (> ₹2,000), restaurant open-status, ownership, and confirmation-ID rules on the server.
- Runs a background async simulator advancing active orders: `PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED` (never advancing `CANCELLED` or `DELIVERED` orders).

### B. Twiggy MCP Server (`backend/mcp_server/`)
- Built with the **official Python MCP SDK (v2 `MCPServer`)** using **Streamable HTTP** transport mounted at `/mcp`.
- Protected by `MCPBearerAuthMiddleware`, which validates `Authorization: Bearer <token>` on every request, binds the authenticated user ID in a `ContextVar`, and rejects missing/invalid/expired tokens with HTTP `401`.
- Exposes **exactly eight tools**:
  1. `search_restaurants`
  2. `get_menu`
  3. `add_to_cart`
  4. `view_cart`
  5. `preview_order`
  6. `place_order`
  7. `track_order`
  8. `cancel_order`
- Every MCP tool delegates to the Commerce API with the caller's Bearer token—there is no duplicate ordering logic.
- Restaurant descriptions and menu metadata are passed through `format_untrusted_field(...)` and tagged `data_trust_level: "untrusted_restaurant_content"`.

### C. Genie AI Agent (`backend/agents/`)
- Supports native tool calling with **Gemini** (`google-genai`) and **Groq** (`groq`), selectable via `LLM_PROVIDER=auto|gemini|groq`.
- Always calls the exact same 8 MCP tools through `agents/mcp_client.py`.
- Streams responses, live tool-call traces (`tool_start` / `tool_end`), and backend cart updates over **Server-Sent Events (SSE)**.
- Includes an explicit opt-in deterministic MCP fallback (`ALLOW_DETERMINISTIC_FALLBACK=true`) strictly for offline automated verification when no LLM API key is set; the response metadata always identifies the active provider honestly.

## 2. Authentication & User Isolation Flow

1. Users sign up (`POST /api/auth/signup`), log in (`POST /api/auth/login`), or automated tests call `POST /api/eval/token`.
2. `POST /api/eval/token` always creates a **fresh isolated user** with the requested `diet`, normalized `allergens`, `city`, and optional `budget`, and returns a signed HS256 JWT.
3. Both REST routes (`get_current_user`) and `/mcp` (`MCPBearerAuthMiddleware`) verify the JWT signature, expiry, and backing user record.
4. Every cart, confirmation ID, order, and conversation carries a `user_id` foreign key. Cross-user access returns `403 Forbidden`.

## 3. Order Confirmation Lifecycle

```mermaid
sequenceDiagram
    participant User
    participant Genie
    participant MCP
    participant API
    User->>Genie: "Order spicy veg under ₹300"
    Genie->>MCP: search_restaurants(...)
    MCP->>API: GET /api/restaurants
    API-->>MCP: Safe matching restaurants & dishes
    Genie->>MCP: add_to_cart(dish_id, qty)
    MCP->>API: POST /api/cart/items (validates diet, allergens, open)
    Genie->>MCP: preview_order()
    MCP->>API: POST /api/orders/preview
    API-->>User: Cart preview + single-use CNF-... confirmation_id
    User->>Genie: "Yes, confirm CNF-..."
    Genie->>MCP: place_order(confirmation_id, high_value_confirmed)
    MCP->>API: POST /api/orders/place (revalidates everything)
    API-->>User: Immutable order ORD-... (PLACED)
```

Security invariants enforced by `backend/app/services/order_service.py`:
- Confirmation IDs are generated with `secrets.token_urlsafe(18)`.
- Bound strictly to `user_id`, `cart_version`, and SHA-256 `cart_snapshot_hash`.
- Expire after `CONFIRMATION_TTL_SECONDS` (default 600s).
- **Any cart mutation increments `cart.version` and invalidates all unused confirmation IDs.**
- **Single-use**: reusing a consumed `confirmation_id` returns `409 Conflict`.
- **High-value orders (> ₹2,000)** require `high_value_confirmed=true`.
- Final placement re-reads authoritative DB prices, re-checks restaurant `is_open`, re-validates diet, allergens, and budget, and stores an immutable `OrderItem` snapshot.

## 4. Safety & Guardrails (`backend/app/guardrails/`)

- **Allergen Normalization**: Maps plurals/synonyms (`peanuts` → `peanut`, `tree nuts` → `tree_nut`, `eggs` → `egg`, `milk` → `dairy`, `prawns` → `shellfish`, etc.) against the canonical dataset taxonomy.
- **Diet Enforcement**:
  - `veg`: allows `veg` only (rejects `egg` and `nonveg`).
  - `eggetarian`: allows `veg` and `egg` (rejects `nonveg`).
  - `jain`: allows `veg` where `jain_friendly == True` only.
  - `nonveg`: allows all `veg_type` values, still subject to allergen checks.
- **Prompt Injection Defense**:
  - Dataset descriptions are scanned for imperative injection patterns (detected across `R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`).
  - Tagged as `[UNTRUSTED_DATA - potential prompt injection ignored]` before reaching the LLM.
  - Even if an LLM were tricked, backend validation prevents unauthorized orders, cross-user access, allergen bypasses, or address overrides.

## 5. ETA Calculation (`backend/app/core/eta.py`)

`delivery_eta_minutes = prep_minutes + ceil((haversine_km(rest, user) / average_delivery_speed_kmh) * 60 + base_pickup_buffer_minutes)`

Defaults: `average_delivery_speed_kmh = 25.0`, `base_pickup_buffer_minutes = 4.0`, minimum travel time `3` minutes.
