# DemandFlow AI & DemandFlow Copilot

AI-Powered Wholesale Sales Forecasting, Inventory Management, and Universal Business Intelligence Assistant.

## Architecture Overview

- **Frontend (`frontend/`)**: React 18, TypeScript, Vite, Tailwind CSS, Axios, Lucide React, Chart.js (`react-chartjs-2`).
- **Backend (`backend/`)**: FastAPI, SQLAlchemy 2.x, Pydantic v2, Scikit-learn, XGBoost, Official Google Gen AI Python SDK (`google-genai`), **35 allowlisted BI/ML/External Research tools**.
- **Database (`database/schema.sql`)**: MySQL 8.0+ / MariaDB 14-table schema (`8` core DemandFlow operational tables + `6` Copilot tables), with automatic SQLite fallback for local development.

See [docs/ACADEMIC_PROJECT_REPORT.md](docs/ACADEMIC_PROJECT_REPORT.md) for full architecture diagrams, complete 35-tool documentation, security audit, and demo script.

## Quick Start

### 1. Backend Setup

```powershell
cd backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env
# Set GEMINI_API_KEY in backend/.env and optionally DATABASE_URL=mysql+pymysql://root:@localhost:3306/demandflow_ai
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 2. Frontend Setup

```powershell
cd frontend
npm.cmd install
npm.cmd run dev -- --host 127.0.0.1 --port 5173
```

Open `http://127.0.0.1:5173`.

### 3. Demo Credentials

- **Admin**: `admin@demandflow.ai` / `Admin@123`
- **Analyst**: `analyst@demandflow.ai` / `Analyst@123`

## Key Environment Variables (`backend/.env`)

- `DATABASE_URL` — MySQL (`mysql+pymysql://...`) or SQLite (`sqlite:///./demandflow.db`)
- `JWT_SECRET_KEY` — HS256 signing key
- `GEMINI_API_KEY` — Google Gemini API key (backend-only, never placed in React)
- `GEMINI_MODEL` — e.g. `gemini-3.5-flash-lite`
- `CHAT_RATE_LIMIT_PER_MINUTE` — `30` (sliding window per user)

## DemandFlow Copilot Endpoints

- `GET /api/assistant/status` — Gemini status, active model, and all 35 verified tools
- `POST /api/assistant/chat` — Send message & receive grounded response with structured cards/tables/charts
- `POST /api/assistant/chat/stream` — SSE streaming response (`status`, `meta`, `delta`, `done`)
- `POST /api/assistant/conversations` — Create conversation
- `GET /api/assistant/conversations` — List & search user conversations
- `GET /api/assistant/conversations/{conversation_id}` — Load conversation & messages
- `PATCH /api/assistant/conversations/{conversation_id}` — Rename conversation
- `DELETE /api/assistant/conversations/{conversation_id}` — Delete conversation
- `DELETE /api/assistant/conversations/{conversation_id}/messages` — Clear messages
- `GET /api/assistant/conversations/{conversation_id}/messages` — List messages
- `GET / POST / DELETE /api/assistant/saved-products` — Manage saved product opportunities
- `GET / POST / DELETE /api/assistant/saved-suppliers` — Manage saved B2B suppliers
- `GET / POST / DELETE /api/assistant/reports` — Manage saved research reports & citations

## Running Automated Verification

```powershell
# Backend QA & Security Suite (15 tests)
cd backend
.\.venv\Scripts\python.exe -m pytest -v

# Frontend TypeScript + Production Build
cd frontend
npm.cmd run build
```
