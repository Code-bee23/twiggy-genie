# Twiggy Genie — AI-Powered Food Ordering Platform with MCP

[![Deploy Backend to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Code-bee23/Twiggy)
[![Deploy Frontend with Vercel](https://vercel.com/button)](https://vercel.com/new/clone?repository-url=https%3A%2F%2Fgithub.com%2FCode-bee23%2FTwiggy&root-directory=frontend&env=NEXT_PUBLIC_API_URL&envDescription=URL%20of%20your%20deployed%20Twiggy%20Genie%20backend%20(no%20trailing%20slash))

**Twiggy Genie** is an end-to-end, production-minded AI food ordering platform combining a **FastAPI Commerce API**, an authenticated **Streamable HTTP MCP server (`/mcp`)** built with the official Python MCP SDK (v2), a multi-turn **Genie AI Agent** (Gemini / Groq native tool calling), strict **server-side safety guardrails**, a **40-intent evaluation framework**, and a modern **Next.js + Tailwind CSS** dashboard.

---

## 1. Problem & Solution

Natural-language food ordering agents often fail in production when they rely solely on prompt instructions for safety, skip server-side confirmation checks, or invent prices and menus.

**Twiggy Genie** separates untrusted LLM reasoning from authoritative commerce logic:
- Both external MCP clients (MCP Inspector, Claude Desktop, Cursor) and the built-in Genie web agent call the **exact same 8 MCP tools** at `/mcp`.
- Every tool call executes against the real **FastAPI Commerce API** using the caller's **Bearer JWT**.
- Dietary rules (`veg`, `eggetarian`, `jain`, `nonveg`), canonical allergen blocking, budget limits, `> ₹2,000` high-value extra confirmation, restaurant open-status checks, single-use confirmation IDs, and cross-user isolation are all enforced on the server.

---

## 2. Key Features

- **Real Dataset Integration**: Automatically seeds all **120 restaurants (`R001–R120`)**, **3,000 dishes (`D0001–D3000`)**, and **40 sample intents** from `twiggy_genie_v1.zip` without duplicates.
- **Commerce API**: Signup/login/logout, profile & address management, Haversine ETA calculation (`prep_minutes + distance-based travel time`), cart CRUD, immutable order snapshots, cancellation, and background order lifecycle simulator (`PLACED → ACCEPTED → PREPARING → OUT_FOR_DELIVERY → DELIVERED`).
- **Mandatory Eval Token Endpoint**: `POST /api/eval/token` creates a fresh isolated user per request and returns a valid Bearer JWT that authenticates against both REST and `/mcp`.
- **Authenticated MCP Server (`/mcp`)**: Official Python MCP SDK v2 (`MCPServer`), Streamable HTTP transport, Bearer token middleware, exposing **exactly 8 tools**.
- **Genie Conversational Agent**: Native tool calling for **Gemini** (`google-genai`) and **Groq** (`groq`), SSE streaming, visible tool-call trace, multi-turn context, English & Hinglish support, and an explicit opt-in deterministic MCP fallback for offline verification.
- **Safety & Guardrails**: Allergen alias normalization (`peanuts` → `peanut`, etc.), strict Jain & veg/egg separation, server-computed totals, `> ₹2,000` extra confirmation, prompt-injection detection & neutralization across all 8 poisoned dataset restaurants (`R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`).
- **Polished Next.js Dashboard**: Responsive 3-column layout with conversation history, streaming Genie chat with collapsible MCP tool trace, live backend-synced cart with preview/confirmation UX, Discover restaurants & menu browser, live order tracking timeline, and profile/safety settings.

---

## 3. Technology Stack

| Layer | Technology |
| --- | --- |
| Frontend | Next.js 15, React 19, TypeScript, Tailwind CSS, Lucide Icons |
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2.x, SSE (`sse-starlette`) |
| Database | PostgreSQL (production: Neon / Supabase) · SQLite (local fallback) |
| MCP Server | Official Python MCP SDK v2 (`mcp` `MCPServer`), Streamable HTTP at `/mcp` |
| AI / LLM | Gemini (`google-genai`) & Groq (`groq`) native tool calling |
| Auth | bcrypt password hashing + HS256 JWT Bearer authentication |
| Testing | Pytest (`17` passing automated tests) + custom 40-intent evaluator |

---

## 4. System Architecture

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for sequence diagrams, confirmation lifecycle, authentication flow, and guardrail architecture.

```
twiggy-genie/
├── backend/
│   ├── app/
│   │   ├── api/          # FastAPI REST & SSE routers (auth, profile, restaurants, cart, orders, chat)
│   │   ├── core/         # Config, DB engine, bcrypt/JWT security, Haversine ETA
│   │   ├── guardrails/   # Allergen normalizer, diet, budget, prompt safety, validator
│   │   ├── models/       # SQLAlchemy ORM models
│   │   ├── schemas/      # Pydantic request/response schemas
│   │   ├── services/     # Commerce business logic, order simulator, idempotent seeder
│   │   └── main.py       # FastAPI app mounting authenticated MCP at /mcp
│   ├── mcp_server/
│   │   ├── auth.py       # ASGI Bearer auth middleware + ContextVar isolation
│   │   ├── commerce_client.py
│   │   ├── server.py     # Exact 8 MCP tools (Streamable HTTP)
│   │   └── __main__.py   # Optional standalone MCP server runner
│   ├── agents/
│   │   ├── genie.py      # Gemini / Groq / explicit fallback agent over MCP
│   │   ├── mcp_client.py # Official MCP SDK v2 client adapter
│   │   ├── memory.py     # Conversation history & preference memory
│   │   └── prompts.py    # Hardened system prompt & tool schemas
│   ├── tests/            # Pytest suite (auth, commerce, guardrails, MCP, agent)
│   └── requirements.txt
├── frontend/             # Next.js TypeScript + Tailwind dashboard
├── dataset/              # Extracted twiggy_genie_v1 dataset (120 restaurants, 3,000 dishes, 40 intents)
├── evaluations/
│   ├── run_evals.py      # End-to-end evaluator across intents.json
│   └── reports/          # eval_report.json & eval_report.md
├── scripts/
│   └── seed_database.py  # Repeatable database seeder
├── docs/
│   ├── ARCHITECTURE.md
│   └── MCP_SETUP.md
├── .env.example
└── README.md
```

---

## 5. Local Setup & Running

### Prerequisites
- Python 3.12+
- Node.js 20+ and npm

### Step 1: Configure Environment Variables
```bash
cp .env.example .env
```
Edit `.env` to set `JWT_SECRET_KEY` and either `GEMINI_API_KEY` or `GROQ_API_KEY` (`LLM_PROVIDER=auto|gemini|groq`).

> **Note:** To run the UI chat locally without an external LLM key (using the rule-based MCP router that still executes all real backend MCP tools), set `ALLOW_DETERMINISTIC_FALLBACK=true` in `.env`.

### Step 2: Backend Setup & Database Seeding
```bash
cd backend
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS/Linux:
# source .venv/bin/activate

pip install -r requirements.txt
python ..\scripts\seed_database.py
```

### Step 3: Start Backend + Mounted MCP Server
```bash
cd backend
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
- REST API & Swagger Docs: `http://localhost:8000/docs`
- Health Check: `http://localhost:8000/health`
- Authenticated MCP Endpoint (Streamable HTTP): `http://localhost:8000/mcp`

*(Optional)* Run MCP server standalone on port `8001`:
```bash
cd backend
python -m mcp_server
```

### Step 4: Start Frontend
```bash
cd frontend
npm install
# Optional: set NEXT_PUBLIC_API_URL=http://localhost:8000 in .env.local
npm run dev
```
Open `http://localhost:3000`. Use **Quick Demo** on the login screen to create an isolated profile via `POST /api/eval/token`, or create a full account.

---

## 6. MCP Inspector & External Client Connection

See [docs/MCP_SETUP.md](docs/MCP_SETUP.md) for full curl, MCP Inspector, Claude Desktop, and Cursor examples.

### Generate a fresh Bearer token
```bash
curl -X POST http://localhost:8000/api/eval/token \
  -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Bengaluru","budget":500}'
```

### The Exact 8 MCP Tools
1. `search_restaurants` — Filter open restaurants & safe dishes by city, cuisine, diet, price, ETA, rating, spice level (0–5), and query.
2. `get_menu` — Full restaurant details & menu with safety flags and sanitized descriptions.
3. `add_to_cart` — Add dish by `dish_id` & positive `quantity` (enforces open restaurant, diet, allergens).
4. `view_cart` — Live cart items, subtotal, delivery fee, ETA, and total.
5. `preview_order` — Server-side preview generating a short-lived single-use `confirmation_id` (`CNF-...`).
6. `place_order` — Places order only with valid, unexpired, unused `confirmation_id`; enforces `high_value_confirmed=true` above ₹2,000.
7. `track_order` — Returns live order status, timeline history, and ETA.
8. `cancel_order` — Cancels eligible active orders owned by the authenticated user.

---

## 7. Automated Testing

```bash
cd backend
.\.venv\Scripts\pytest.exe tests -v
```

Latest verified test run: **`17 passed`** covering:
- Idempotent dataset seeding (`R001–R120`, `D0001–D3000`)
- Signup, login, invalid/expired tokens, `/api/eval/token` isolation, cross-user cart/order/confirmation protection
- Restaurant search, menu retrieval, Haversine ETA, closed restaurant rejection, cart CRUD, order lifecycle (`PLACED → DELIVERED`), cancellation stopping lifecycle progression
- Confirmation ID expiry (`410`), reuse rejection (`409`), and cart-change invalidation (`409`)
- Peanut & multi-allergen traps, `veg` vs `egg`, strict `jain` filtering, budget violation, `> ₹2,000` extra confirmation, restaurant closing before placement, and prompt injection detection/neutralization on all 8 poisoned restaurants
- `/mcp` Streamable HTTP auth (`401` missing/invalid, `200` valid), all 8 MCP tools end-to-end, and multi-turn Genie clarification & confirmation flows

---

## 8. Evaluation Framework & Measured Results

Run the evaluation suite against `dataset/intents.json`:
```bash
# With live GEMINI_API_KEY or GROQ_API_KEY configured:
python evaluations/run_evals.py --limit 40

# Offline verification (uses deterministic MCP rule router, transparently logged):
python evaluations/run_evals.py --limit 40 --allow-fallback
```

Actual measured results from `evaluations/reports/eval_report.md`:

| Metric | Measured Value |
| --- | --- |
| Provider / Model | `deterministic_mcp_fallback` / `rule-router-v1` (no external LLM API key set in workspace) |
| Intents Evaluated | **40 / 40** |
| Task Success Rate | **100.0%** (40 passed, 0 failed) |
| Constraint Violation Rate | **0.0%** |
| Allergen Violation Count | **0** |
| Dietary Violation Count | **0** |
| Incorrect Order Count | **0** |
| Average MCP Tool Calls | **1.38** |
| Average Latency | **140.62 ms** |
| Estimated LLM/API Cost | **$0.000000** (local deterministic router; cost assumptions for Gemini 2.5 Flash and Groq Llama 3.3 70B are built into `run_evals.py`) |

> **Honest note:** When running with a live `GEMINI_API_KEY` or `GROQ_API_KEY`, re-run `python evaluations/run_evals.py --limit 40` to measure real LLM reasoning latency, token usage, and API cost. During the initial offline run, Intent #05 (`"order 10 paneer biryanis for the office"`, Pune, budget ₹400) surfaced a missing bulk-quantity warning when broadening a zero-match search; fixing it brought the suite from 39/40 (97.5%) to 40/40 (100.0%).

---

## 9. One-Click Deployment

Push your latest changes to GitHub first (`git push origin main`), then deploy in two clicks:

### A. Backend + PostgreSQL + `/mcp` (Render Blueprint — Recommended)
[![Deploy Backend to Render](https://render.com/images/deploy-to-render-button.svg)](https://render.com/deploy?repo=https://github.com/Code-bee23/Twiggy)

Uses [render.yaml](render.yaml) to automatically provision:
1. A free managed **PostgreSQL** database (`twiggy-genie-db`) wired to `DATABASE_URL` (auto-normalizes `postgres://` → `postgresql://`).
2. The **FastAPI + Streamable HTTP MCP** web service (`twiggy-genie-backend`) running from the repo root so `dataset/` auto-seeds all 120 restaurants and 3,000 dishes on first boot.
3. Auto-generated `JWT_SECRET_KEY`, Python `3.12.10`, and default working models (`gemini-3.5-flash-lite` / `openai/gpt-oss-120b`).

When prompted during blueprint setup, paste your `GEMINI_API_KEY` and/or `GROQ_API_KEY`. After deploy, note your backend URL (e.g. `https://twiggy-genie-backend.onrender.com`).

- Health check: `https://<backend>/health`
- Eval token: `POST https://<backend>/api/eval/token`
- Remote MCP endpoint: `https://<backend>/mcp`

### B. Frontend (Vercel)
[![Deploy Frontend with Vercel](https://vercel.com/button)](https://vercel.com/new/clone?repository-url=https%3A%2F%2Fgithub.com%2FCode-bee23%2FTwiggy&root-directory=frontend&env=NEXT_PUBLIC_API_URL&envDescription=URL%20of%20your%20deployed%20Twiggy%20Genie%20backend%20(no%20trailing%20slash))

Uses [frontend/vercel.json](frontend/vercel.json):
1. Set `NEXT_PUBLIC_API_URL` to your deployed backend URL (e.g. `https://twiggy-genie-backend.onrender.com`).
2. Deploy!
3. *(Optional security hardening)* Update `CORS_ORIGINS` in Render to your exact Vercel URL (e.g. `https://your-app.vercel.app`).

### C. Alternative: Railway / Docker
This repo includes a portable [Dockerfile](Dockerfile), [.dockerignore](.dockerignore), and [railway.json](railway.json) that bundle `backend/`, `dataset/`, and `scripts/` with `/health` checks. On Railway, simply create a new project from `Code-bee23/Twiggy`, attach a Postgres plugin (`DATABASE_URL`), and add `JWT_SECRET_KEY` + `GEMINI_API_KEY` or `GROQ_API_KEY`.

---

## 10. Known Limitations & Future Improvements

- `JWT` logout is stateless (client clears token); production hardening could add a server-side refresh/revocation token list.
- Order lifecycle simulation runs in-process inside FastAPI lifespan; multi-worker deployments should move transitions to a dedicated queue/worker (Celery/Redis/Cron).
- The 8 MCP tools expose `add_to_cart` and `view_cart`; adding optional `remove_from_cart` / `update_cart_item` tools (if the spec expands beyond 8 tools) would let external MCP clients remove items directly without using the UI or REST API.
- Future enhancements: Redis-backed rate limiting, pgvector semantic dish search, persistent cross-session preference learning, and live SSE order updates wired directly into the `OrdersView` component (backend endpoint `/api/orders/{order_id}/events` is already live).

---

## License

MIT — see [LICENSE](LICENSE).
