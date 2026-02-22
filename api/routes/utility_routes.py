"""
api/routes/utility_routes.py
═════════════════════════════
FastAPI routes for system utilities:
  GET /             — health check + system info
  GET /projects     — list our matchable projects
  GET /resolve-domain — resolve a company name to its domain
"""

from fastapi import APIRouter, Query

import config.settings as settings
from core.domain_resolver import resolve_domain

router = APIRouter()


@router.get("/", tags=["health"])
def root():
    """Health check — returns system info and current configuration."""
    return {
        "system":              "LangGraph Autonomous Client Outreach System",
        "version":             "4.7 — FastAPI Edition",
        "mode":                "human_review" if settings.HUMAN_REVIEW_ENABLED else "auto_send",
        "hunter_min_score":    settings.HUNTER_MIN_SCORE,
        "relevancy_threshold": settings.RELEVANCY_THRESHOLD,
        "zoho_configured":     all([
            settings.ZOHO_CLIENT_ID,
            settings.ZOHO_CLIENT_SECRET,
            settings.ZOHO_REFRESH_TOKEN,
            settings.ZOHO_FROM_EMAIL,
            settings.ZOHO_ACCOUNT_ID,
        ]),
        "projects": [p["name"] for p in settings.OUR_PROJECTS],
    }


@router.get("/projects", tags=["utilities"])
def list_projects():
    """List the projects used for relevancy matching against client profiles."""
    return {"projects": settings.OUR_PROJECTS}


@router.get("/resolve-domain", tags=["utilities"])
def api_resolve_domain(company: str = Query(..., description="Company name to resolve")):
    """Resolve a company name to its official website domain via Serper search."""
    domain = resolve_domain(company)
    return {"company": company, "domain": domain}
