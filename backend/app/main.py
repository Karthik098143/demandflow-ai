from __future__ import annotations

from contextlib import asynccontextmanager
import logging
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import inspect, text

from app.assistant.router import router as assistant_router
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.models import *  # noqa: F401, F403 — ensure all models are registered
from app.routers.auth import router as auth_router
from app.routers.dashboard import router as dashboard_router
from app.routers.products import router as products_router
from app.services.seed_service import seed_database_if_empty

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    Base.metadata.create_all(bind=engine)
    try:
        insp = inspect(engine)
        prod_cols = {c["name"] for c in insp.get_columns("products")}
        if "image_url" not in prod_cols:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE products ADD COLUMN image_url TEXT"))
        for tbl in ("users", "suppliers", "products", "sales"):
            cols = {c["name"] for c in insp.get_columns(tbl)}
            if "workspace_id" not in cols:
                with engine.begin() as conn:
                    conn.execute(text(f"ALTER TABLE {tbl} ADD COLUMN workspace_id INTEGER NOT NULL DEFAULT 1"))
                    if tbl == "users":
                        conn.execute(
                            text(
                                "UPDATE users SET workspace_id = id + 1000 "
                                "WHERE email NOT IN ('admin@demandflow.ai', 'analyst@demandflow.ai') AND workspace_id = 1"
                            )
                        )
    except Exception:
        pass
    db = SessionLocal()
    try:
        seed_database_if_empty(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="DemandFlow AI & Copilot API",
    description="AI-Powered Wholesale Sales Forecasting, Inventory Management & DemandFlow Copilot Assistant",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(dashboard_router)
app.include_router(products_router)
app.include_router(assistant_router)


@app.get("/api/health", tags=["Health"])
def health_check():
    return {
        "status": "ok",
        "service": settings.APP_NAME,
        "gemini_configured": bool((settings.GEMINI_API_KEY or "").strip()),
        "gemini_model": settings.GEMINI_MODEL,
    }
