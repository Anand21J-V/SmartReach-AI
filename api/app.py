"""
api/app.py
══════════
FastAPI application factory.

Creates the app instance, registers CORS middleware, and mounts all
route modules. Import `app` from here in main.py (uvicorn entry point).
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api.routes import (
    email_routes,
    ledger_routes,
    pipeline_routes,
    review_routes,
    utility_routes,
)

def create_app() -> FastAPI:
    app = FastAPI(
        title="LangGraph Autonomous Client Outreach System",
        description="V4.7 — Tier-Based Email Intelligence + Zoho Mail",
        version="4.7.0",
    )

    # ── CORS ──────────────────────────────────────────────────────────
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:8080", "http://127.0.0.1:8080"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # ── Routers ───────────────────────────────────────────────────────
    app.include_router(utility_routes.router)
    app.include_router(pipeline_routes.router)
    app.include_router(review_routes.router)
    app.include_router(email_routes.router)
    app.include_router(ledger_routes.router)

    return app


app = create_app()
