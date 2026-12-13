# DemandFlow AI – Universal Business Intelligence Assistant
## Technical Architecture, Database, API, Tooling & QA Documentation

---

## 1. Executive Summary
**DemandFlow AI** is a Wholesale Sales Forecasting & Inventory Management platform integrated with the **DemandFlow Universal Business Intelligence Assistant (Copilot)**. The system unifies **internal relational data (MySQL/SQLAlchemy)**, **Machine Learning demand forecasting (XGBoost / Scikit-learn Gradient Boosting / Ridge)**, **live external market research (Google Trends RSS & Autocomplete, Google Search Suggest, Google News RSS, PIB India RSS, Amazon India public listings, ExportersIndia B2B directory, Wikipedia/DuckDuckGo)**, **validated deterministic financial modeling**, **marketing strategy generation**, and **Google Gemini (`google-genai` Interactions API)** multi-tool orchestration behind a ChatGPT-style interface.

---

## 2. System Architecture

```mermaid
flowchart LR
    U[React 18 + TypeScript + Tailwind + Chart.js] -->|JWT + SSE / REST| API[FastAPI Backend]
    API --> SEC[JWT Auth, RBAC, Rate Limiter, Prompt/SQL Guard]
    SEC --> ORCH[UniversalOrchestrator: Gemini Interactions API + Intent Fallback]
    ORCH -->|35 Approved ToolSpec Handlers| REG[ToolRegistry Allowlist & Validator]
    REG -->|Parameterized SQLAlchemy| DB[(MySQL 8.0+ / SQLite DB)]
    REG -->|ML Pipeline| ML[XGBoost / GBR / Ridge Forecaster]
    REG -->|Public HTTP RSS / HTML / JSON| EXT[External Research & Competitor/Supplier Feeds]
    REG -->|Deterministic Formulas| FIN[Opportunity Scorer, Financial & Marketing Engines]
```

### Frontend Architecture (`frontend/src/`)
- **Existing Platform Pages**: `LoginPage.tsx`, `DashboardPage.tsx`, `SalesPage.tsx`, `InventoryPage.tsx`, `ForecastingPage.tsx`.
- **Universal Assistant UI (`pages/CopilotPage.tsx`, `components/chatbot/`)**:
  - `ChatSidebar.tsx`: Conversation search, history, inline rename, delete, `Chats` / `Saved` (Products & Suppliers) / `Reports` tabs, Settings trigger, Return to Dashboard.
  - `ChatWindow.tsx`: Live SSE progress stage banner, token streaming preview, stop generation, Markdown transcript export, clear conversation.
  - `ChatMessage.tsx`: Markdown renderer (headings, bullet lists, tables, code blocks with copy, clickable citations), `ProductCards.tsx`, `CompetitorCards.tsx`, `SupplierCards.tsx`, `FinancialSummaryCard.tsx`, `ChatTables.tsx`, `ChatCharts.tsx` (Chart.js line/bar/doughnut + PNG export), `CitationList.tsx`, contextual follow-up chips, Save Product / Save Supplier / Save Report actions.
  - `ChatInput.tsx`: Multiline box (`Enter` to send, `Shift+Enter` for newline), 2,000-character limit, built-in Prompt Library, browser Web Speech API voice input.
  - `CopilotSettingsModal.tsx` & `ReportViewerModal.tsx`: Real-time SSE streaming toggle, model/tool status view, and saved Markdown report viewer.

### Backend Architecture (`backend/app/assistant/`)
- `router.py`: Authenticated REST + SSE streaming endpoints under `/api/assistant`.
- `service.py`: Sliding-window per-user rate limiter (`CHAT_RATE_LIMIT_PER_MINUTE = 30`) and SSE event emitter (`status`, `meta`, `delta`, `done`).
- `orchestrator.py`: Central `UniversalOrchestrator` implementing prompt/SQL injection inspection, bounded conversation context loading (`MAX_HISTORY_MESSAGES = 12`), Gemini multi-turn tool orchestration, fallback delegation, and structured JSON memory persistence (`last_products`, `selected_product`, `last_suppliers`, `last_competitors`).
- `gemini_client.py`: Official `google-genai` SDK (`client.interactions.create`) supporting up to 6 sequential multi-tool turns, `previous_interaction_id` chaining, bounded fallback prompt reconstruction, model failover, and error classification.
- `intent_router.py`: Deterministic multi-tool fallback engine supporting composite workflows, INR/USD currency extraction, region/season extraction, and ordinal/pronoun follow-up resolution.
- `tool_registry.py` & `tools.py`: Extensible `ToolRegistry` enforcing strict schema sanitization, allowlist verification, and RBAC permission checks across all **35 tools**.
- `external_research.py`, `market_intelligence.py`, `financial_engine.py`, `marketing_engine.py`, `conversation_service.py`, `research_repository.py`.

---

## 3. Database Documentation (`database/schema.sql`)

DemandFlow preserves all 8 original operational tables and adds 6 indexed assistant tables (14 tables total):

### Existing Operational Tables (Preserved)
1. `users`: `id`, `username`, `email`, `full_name`, `password_hash`, `role`, `is_active`, `created_at`
2. `suppliers`: `id`, `name`, `contact_name`, `email`, `phone`, `lead_time_days`, `reliability_score`, `location`, `created_at`
3. `products`: `id`, `sku`, `name`, `category`, `unit`, `unit_cost`, `selling_price`, `supplier_id` (FK -> `suppliers.id`), `is_active`, `created_at`
4. `inventory`: `id`, `product_id` (FK -> `products.id`), `current_stock`, `reorder_threshold`, `max_stock`, `warehouse_location`, `last_restocked_at`, `updated_at`
5. `sales`: `id`, `invoice_number`, `customer_name`, `customer_segment`, `sale_date`, `total_amount`, `total_cost`, `payment_status`, `created_by` (FK -> `users.id`), `created_at`
6. `sale_items`: `id`, `sale_id` (FK -> `sales.id`), `product_id` (FK -> `products.id`), `quantity`, `unit_price`, `unit_cost`, `line_total`
7. `demand_forecasts`: `id`, `product_id` (FK -> `products.id`), `forecast_date`, `horizon_days`, `predicted_quantity`, `confidence_lower`, `confidence_upper`, `model_name`, `trend_direction`, `generated_at`
8. `restock_recommendations`: `id`, `product_id` (FK -> `products.id`), `current_stock`, `predicted_demand_30d`, `recommended_qty`, `estimated_cost`, `priority`, `status`, `reason`, `generated_at`

### Assistant & Research Tables
9. `chatbot_conversations`: `id`, `user_id` (FK -> `users.id`), `title`, `last_interaction_id`, `context_summary` (JSON), `created_at`, `updated_at`
10. `chatbot_messages`: `id`, `conversation_id` (FK -> `chatbot_conversations.id`), `role`, `message`, `structured_data_json`, `intent`, `tokens_used`, `created_at`
11. `saved_products`: `id`, `user_id` (FK -> `users.id`), `conversation_id`, `name`, `category`, `opportunity_score`, `confidence`, price/margin/investment bands, `estimated_demand`, `risk_level`, `notes`, `created_at`
12. `research_reports`: `id`, `user_id` (FK -> `users.id`), `conversation_id`, `title`, `summary`, `report_markdown`, `structured_data_json`, `created_at`
13. `research_sources`: `id`, `report_id` (FK -> `research_reports.id`), `title`, `source_name`, `url`, `findings`, `published_at`, `retrieved_at`
14. `saved_suppliers`: `id`, `user_id` (FK -> `users.id`), `conversation_id`, `supplier_name`, `product`, `location`, `listed_price`, `moq`, `website`, `contact_info`, `source_url`, `source_name`, `verification_status`, `notes`, `created_at`

---

## 4. REST & SSE API Documentation

### Authentication & Existing Platform Endpoints
- `GET /api/health` — Service & Gemini configuration health check
- `POST /api/auth/login` — Email + password login returning JWT Bearer token (`HS256`)
- `POST /api/auth/register` — Register new analyst account
- `GET /api/auth/me` — Current authenticated user profile
- `GET /api/dashboard/overview` — KPIs, 30-day revenue trend, top products, inventory & forecast highlights
- `GET /api/inventory` — Inventory levels, reorder thresholds, stock alerts
- `GET /api/products` — Product catalog
- `GET /api/sales` — Sales ledger
- `GET /api/forecasts/{product_id}` — Product-level ML forecast
- `GET /api/restocking` — Prioritized restocking purchase plan

### DemandFlow Copilot Endpoints (`/api/assistant/*`, requires `use_copilot`)
- `GET /api/assistant/status` — Gemini readiness, active model, tool count (`35`), tool names, user role
- `POST /api/assistant/chat` — Synchronous universal BI chat endpoint
- `POST /api/assistant/chat/stream` — SSE stream emitting `status`, `meta`, `delta`, and `done` events
- `POST /api/assistant/conversations` — Create conversation
- `GET /api/assistant/conversations` — Search & paginate user conversations (`search`, `limit`, `offset`)
- `GET /api/assistant/conversations/{conversation_id}` — Load conversation & messages (user-isolated)
- `PATCH /api/assistant/conversations/{conversation_id}` — Rename conversation
- `DELETE /api/assistant/conversations/{conversation_id}` — Delete conversation
- `DELETE /api/assistant/conversations/{conversation_id}/messages` — Clear messages
- `GET /api/assistant/conversations/{conversation_id}/messages` — List conversation messages
- `GET / POST / DELETE /api/assistant/saved-products` — Manage saved product opportunities
- `GET / POST / DELETE /api/assistant/saved-suppliers` — Manage saved B2B suppliers
- `GET / POST / DELETE /api/assistant/reports` — Manage saved Markdown research reports & citations

---

## 5. AI Tool Registry Documentation (`35` Tools)

All tool executions pass through `ToolRegistry.execute()` in `backend/app/assistant/tool_registry.py`.

| # | Tool Name | Required Permission | Purpose |
|---|---|---|---|
| 1 | `get_business_overview` | `view_sales` | Executive KPIs (`6` metrics), daily revenue line chart & top products bar chart |
| 2 | `get_sales_summary` | `view_sales` | Revenue, gross profit, order count, AOV, category breakdown for date range |
| 3 | `get_top_selling_products` | `view_sales` | Top or lowest selling SKUs by revenue & units |
| 4 | `get_product_details` | `view_inventory` | Full SKU pricing, margin, current stock, sales & supplier metadata |
| 5 | `get_inventory_summary` | `view_inventory` | Stock status distribution across all active SKUs |
| 6 | `get_low_stock_products` | `view_inventory` | SKUs at or below configured reorder thresholds |
| 7 | `get_out_of_stock_products` | `view_inventory` | Zero-stock alert list |
| 8 | `get_overstocked_products` | `view_inventory` | SKUs exceeding `max_stock` capacity and tied excess capital |
| 9 | `get_inventory_value` | `view_costs` | Total inventory valuation at cost vs. wholesale retail value |
| 10 | `get_demand_forecast` | `view_forecasts` | ML demand forecast (`1–365` days with history gating, MAE & 90% CI) |
| 11 | `get_forecast_comparison` | `view_forecasts` | Recent actual daily sales vs. ML predictions & MAE backtest |
| 12 | `get_restock_recommendations` | `view_restocking` | Priority restocking plan (`critical`/`high`/`medium`), quantities & costs |
| 13 | `get_supplier_details` | `view_inventory` | Internal supplier contact details, lead times, reliability & SKUs |
| 14 | `get_seasonal_analysis` | `view_forecasts` | Product trend direction (`increasing`/`declining`/`stable`) & weekday peaks |
| 15 | `get_monthly_performance` | `view_sales` | Month-over-month revenue, profit & growth rate |
| 16 | `get_customer_analysis` | `view_sales` | Wholesale customer segments, order volume & spend |
| 17 | `get_payment_summary` | `view_sales` | Paid vs. pending invoice breakdown |
| 18 | `compare_products` | `view_sales` | Side-by-side comparison of 2–5 internal SKUs |
| 19 | `get_inventory_risk_matrix` | `view_inventory` | Days of cover, lead-time shortage risk & excess capital matrix |
| 20 | `get_profitability_and_margin_analysis` | `view_costs` | Gross profit & margin contribution across catalog |
| 21 | `simulate_restock_budget` | `view_restocking` | Greedy prioritized purchase allocation within dollar budget cap |
| 22 | `research_external_market` | `use_copilot` | Live Google Trends RSS, Google News RSS & reference lookups |
| 23 | `discover_product_opportunities` | `use_copilot` | Scored market opportunities (`0–100`) filtered by budget/region/season |
| 24 | `analyze_regional_seasonality` | `use_copilot` | Indian seasons & festivals mapped to state/city demand profiles |
| 25 | `research_competitors_and_market` | `use_copilot` | Live Amazon India competitor pricing, ratings, features & market gaps |
| 26 | `research_suppliers_and_sourcing` | `use_copilot` | Live ExportersIndia B2B suppliers + internal wholesale partners & MOQs |
| 27 | `generate_marketing_strategy` | `use_copilot` | Personas, positioning, USP, selective channel allocation & 30-day calendar |
| 28 | `calculate_investment_and_financials` | `use_copilot` | Exact revenue, COGS, net profit, margin %, ROI %, break-even & 3 scenarios |
| 29 | `compare_product_profitability` | `use_copilot` | Financial profitability & ROI comparison between 2+ products on equal capital |
| 30 | `predict_growth_scenarios` | `use_copilot` | Internal ML forecast or transparent Conservative/Expected/Optimistic trajectories |
| 31 | `research_google_trends` | `use_copilot` | Google Trends entity autocomplete, daily RSS & search intent comparisons |
| 32 | `generate_product_research_report` | `use_copilot` | Full 11-section structured external Product Research Report with citations |
| 33 | `compare_market_products` | `use_copilot` | Side-by-side comparison of 2–4 external products/categories |
| 34 | `compare_wholesale_suppliers` | `use_copilot` | Multi-supplier comparison across price, MOQ, location, shipping & suitability |
| 35 | `get_demand_trends_and_velocity` | `view_forecasts` | Portfolio SKU velocity scanner (`declining`, `increasing`, `fast_moving`, `slow_moving`) |

---

## 6. Setup & Environment Variable Guide

### Environment Variables (`backend/.env` copied from `backend/.env.example`)
| Variable | Default / Example | Purpose |
|---|---|---|
| `APP_NAME` | `DemandFlow AI` | FastAPI service display name |
| `ENVIRONMENT` | `development` | Runtime mode |
| `DATABASE_URL` | `sqlite:///./demandflow.db` (or `mysql+pymysql://root:@localhost:3306/demandflow_ai`) | SQLAlchemy DB connection string |
| `JWT_SECRET_KEY` | Random secret string | HS256 JWT signing secret |
| `JWT_ALGORITHM` | `HS256` | JWT signing algorithm |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | `720` | Token TTL in minutes |
| `GEMINI_API_KEY` | *(required in backend `.env` only)* | Google Gemini API key (never exposed to frontend) |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Primary Gemini model with automatic failover |
| `GEMINI_TIMEOUT_SECONDS` | `20` (recommended `35` in `.env.example`) | HTTP timeout for Gemini SDK |
| `CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Allowed frontend origins |
| `CHAT_RATE_LIMIT_PER_MINUTE` | `30` | Sliding-window chat limit per user |
| `MAX_CHAT_MESSAGE_LENGTH` | `2000` | Input validation cap |
| `MAX_HISTORY_MESSAGES` | `12` | Bounded turn memory per prompt |

### Installation & Startup
```powershell
# Backend
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000

# Frontend
cd frontend
npm.cmd install
npm.cmd run dev -- --host 127.0.0.1 --port 5173
```

---

## 7. Security & QA Testing Report

### Security Controls Verified
- **Authentication**: PBKDF2-HMAC-SHA256 (`120,000` iterations, 16-byte random salt) + HS256 JWT tokens.
- **Authorization (RBAC)**: Role matrix (`admin`, `manager`, `analyst`, `viewer`); `viewer` is denied cost (`view_costs`) and restocking (`view_restocking`) tools.
- **API Key Isolation**: `GEMINI_API_KEY` exists solely in `backend/.env` and is excluded from `/api/assistant/status`, `/api/health`, and `frontend/src/`.
- **Input & Query Safety**: Pydantic schema bounds (`min_length=1`, `max_length=2000`), parameterized SQLAlchemy ORM queries, `ToolRegistry` schema allowlist sanitization, and `inspect_prompt_security()` blocking raw SQL / `.env` extraction / instruction override prompts.
- **Isolation & Rate Limiting**: Strict `user_id` ownership checks returning `404` across users on conversations/saved items/reports, plus `429 Too Many Requests` beyond `30` chat requests/minute.

### Automated Verification Summary (`backend/tests/test_copilot_and_api.py`)
Ran `.venv\Scripts\python.exe -m pytest -v`:
- **Result**: **15 passed, 0 failed, 0 skipped** (`248.12s`).
- Covered test suites:
  1. `test_dashboard_and_existing_apis`
  2. `test_ten_required_business_queries_against_sql_ground_truth`
  3. `test_twelve_universal_bi_scenarios_and_contextual_followups`
  4. `test_saved_products_reports_and_real_sse_progress`
  5. `test_phase3_orchestrator_registry_security_and_ordinal_memory`
  6. `test_conversation_memory_and_crud_isolation`
  7. `test_security_edge_cases_and_gemini_failure_resilience`
  8. `test_empty_database_handling`
  9. `test_phase4_product_discovery_trends_reports_and_comparison`
  10. `test_phase5_competitor_supplier_comparison_and_saved_suppliers`
  11. `test_phase6_seasonal_festival_and_regional_demand`
  12. `test_phase7_financial_engine_exact_math_scenarios_and_api`
  13. `test_phase8_marketing_strategy_engine`
  14. `test_phase9_ml_forecasting_inventory_velocity_and_dashboard_parity`
  15. `test_phase10_multi_tool_workflows_security_and_integration`

Frontend TypeScript & Vite build (`npm.cmd run build`):
- **Result**: `tsc -b && vite build` exited with code `0` (`✓ 1663 modules transformed`, `✓ built in 11.92s`).

---

## 8. Final Demonstration Guide

1. Open `http://127.0.0.1:5173/` and sign in with `admin@demandflow.ai` / `Admin@123`.
2. Navigate through existing DemandFlow tabs (`Overview`, `Sales`, `Inventory`, `Forecasting`) to verify preserved core metrics.
3. Switch to **DemandFlow Copilot** and demonstrate the 5 multi-tool workflows:
   - **Workflow 1 (Budget Discovery + Sourcing + Financials):** *"Find profitable products in India under ₹1 lakh."*
   - **Workflow 2 (Festival Seasonality + Profitability):** *"Find products for Diwali and calculate their potential profitability."*
   - **Workflow 3 (Context Comparison + Winner GTM Plan):** *"Compare these products and create a marketing strategy for the best one."*
   - **Workflow 4 (Contextual Ordinal Sourcing + Batch Unit Calc):** *"Find suppliers for the second product and calculate the profit if I purchase 500 units."*
   - **Workflow 5 (Internal Sales DB + ML Forecast + Restocking):** *"Analyze my sales and recommend products to restock."*
4. Save a Product card, Supplier card, and full Markdown Research Report to inspect persistent tabs in the sidebar, export a conversation as `.md`, and test Chart.js PNG export & CSV table downloads.

---

## 9. Limitations & Future Scope
- **Limitations**: Rate-limiter buckets (`_RATE_BUCKETS`) are stored in-memory per FastAPI worker process; non-catalog market wholesale price bands represent indicative estimates clearly labeled alongside live public citations; Google Trends Explore CSV/JSON endpoints may rate-limit (`HTTP 429`) unauthenticated scraping, cleanly triggering permitted Google Trends RSS + Search Suggest + Google News RSS fallbacks.
- **Future Scope**: Redis-backed distributed rate limiting across multiple Uvicorn workers, official marketplace API credentials, and explicit human-confirmed Purchase Order creation workflows.
