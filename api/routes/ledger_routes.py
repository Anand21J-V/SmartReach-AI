"""
api/routes/ledger_routes.py
════════════════════════════
FastAPI routes for the outreach ledger:
  GET /ledger         — filtered paginated view
  GET /ledger/export  — download full ledger as CSV
"""

import io
from typing import Optional

from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse

from core.ledger import load_ledger

router = APIRouter()


@router.get("/ledger", tags=["ledger"])
def get_ledger(
    status: Optional[str] = Query(None, description="Filter: success / skipped / failed / discarded"),
    tier:   Optional[str] = Query(None, description="Filter: startup / mid-size / enterprise"),
    limit:  int           = Query(100,  description="Max rows to return"),
):
    """Return the outreach ledger from Supabase (or CSV backup), with optional filters."""
    df = load_ledger()
    if df.empty:
        return {"total": 0, "rows": []}
    if status:
        df = df[df["Status"].str.lower() == status.lower()]
    if tier:
        df = df[df["Company_Tier"].str.lower() == tier.lower()]
    df = df.tail(limit)
    return {"total": len(df), "rows": df.to_dict(orient="records")}


@router.get("/ledger/export", tags=["ledger"])
def export_ledger_csv():
    """Download the full ledger as a CSV file attachment."""
    df     = load_ledger()
    stream = io.StringIO()
    df.to_csv(stream, index=False)
    stream.seek(0)
    return StreamingResponse(
        iter([stream.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=outreach_ledger.csv"},
    )
