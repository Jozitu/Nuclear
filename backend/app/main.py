"""FastAPI application entry point for RFQ Normalizer MVP."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import ALLOWED_ORIGINS
from app.db import get_connection, init_db
from app.models import HealthResponse
from app.routers import items, lines, matrix, ncm, projects, quotes


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Initialize SQLite schema and apply migrations on application startup."""
    init_db()
    yield


app = FastAPI(
    title="RFQ Normalizer API",
    version="0.2.0",
    description="API determinística para normalização de cotações B2B e cálculo de Landed Cost.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health", response_model=HealthResponse, tags=["system"])
def healthcheck() -> HealthResponse:
    """Verify API and SQLite database availability."""
    init_db()
    with get_connection() as conn:
        conn.execute("SELECT 1").fetchone()
    return HealthResponse(status="ok", service="rfq-normalizer-backend", database="ok")


app.include_router(projects.router)
app.include_router(items.router)
app.include_router(quotes.router)
app.include_router(lines.router)
app.include_router(ncm.router)
app.include_router(matrix.router)
