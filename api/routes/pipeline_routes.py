"""
api/routes/pipeline_routes.py
══════════════════════════════
FastAPI routes for pipeline management:
  POST /run               — upload CSV, start background job
  GET  /jobs              — list all jobs
  GET  /jobs/{job_id}     — poll job status
  POST /process-client    — process a single client synchronously
"""

import io
import uuid
from datetime import datetime
from typing import Optional

import pandas as pd
from fastapi import APIRouter, BackgroundTasks, File, HTTPException, Query, UploadFile

import config.settings as settings
from api.models import SingleClientRequest
from core.ledger import append_to_ledger, result_to_row
from core.pipeline import _jobs, process_client, run_outreach_pipeline

router = APIRouter()


@router.post("/run", tags=["pipeline"])
async def run_from_csv(
    background_tasks: BackgroundTasks,
    file:      UploadFile     = File(...),
    limit:     Optional[int]  = Query(None,  description="Max clients to process"),
    delay:     int            = Query(3,     description="Seconds between clients"),
    threshold: int            = Query(5,     description="Relevancy threshold (0-10)"),
    min_score: int            = Query(70,    description="Hunter min score (0-100)"),
    auto:      bool           = Query(False, description="Skip human review, auto-send"),
    force:     bool           = Query(False, description="Reprocess already-done clients"),
):
    """
    Upload a CSV and start the outreach pipeline as a background job.
    Returns a job_id you can use to poll /jobs/{job_id}.
    """
    settings.RELEVANCY_THRESHOLD = threshold
    settings.HUNTER_MIN_SCORE    = min_score

    contents = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(contents))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"CSV parse error: {e}")

    job_id = str(uuid.uuid4())
    _jobs[job_id] = {
        "job_id":         job_id,
        "status":         "queued",
        "created":        datetime.now().isoformat(),
        "config":         {
            "limit": limit, "delay": delay, "threshold": threshold,
            "min_score": min_score, "auto": auto, "force": force,
        },
        "progress":       {},
        "summary":        {},
        "pending_review": {},
    }

    def _bg():
        run_outreach_pipeline(
            df=df, limit=limit, delay=delay, force=force,
            auto_send=auto, job_id=job_id,
        )

    background_tasks.add_task(_bg)
    return {
        "job_id":  job_id,
        "status":  "queued",
        "message": "Pipeline started in background.",
    }


@router.get("/jobs", tags=["pipeline"])
def list_jobs():
    """List all jobs (queued, running, complete)."""
    return {
        "total": len(_jobs),
        "jobs": [
            {
                "job_id":               jid,
                "status":               j["status"],
                "created":              j["created"],
                "pending_review_count": len(j.get("pending_review", {})),
            }
            for jid, j in _jobs.items()
        ],
    }


@router.get("/jobs/{job_id}", tags=["pipeline"])
def get_job_status(job_id: str):
    """Poll the status and progress of a background pipeline job."""
    if job_id not in _jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    job = _jobs[job_id]
    return {
        "job_id":               job_id,
        "status":               job["status"],
        "created":              job["created"],
        "config":               job["config"],
        "progress":             job.get("progress", {}),
        "pending_review_count": len(job.get("pending_review", {})),
        "summary":              job.get("summary", {}),
    }


@router.post("/process-client", tags=["pipeline"])
def process_single_client(req: SingleClientRequest, auto: bool = Query(False)):
    """
    Process a single client synchronously and return the full result.
    If human review is enabled and auto=False, the pipeline stops at
    'awaiting_human_review' — use POST /jobs/{job_id}/decide to continue.
    """
    client_row = req.model_dump()
    result     = process_client(client_row, auto_send=auto)

    if result.get("current_step") == "awaiting_human_review":
        key    = result["client_company"].strip().lower()
        job_id = f"single-{uuid.uuid4()}"
        _jobs[job_id] = {
            "job_id":         job_id,
            "status":         "awaiting_review",
            "created":        datetime.now().isoformat(),
            "config":         {},
            "progress":       {},
            "summary":        {},
            "pending_review": {key: result},
        }
        contact = result.get("best_contact", {})
        return {
            "status":          "awaiting_human_review",
            "job_id":          job_id,
            "client_key":      key,
            "email_subject":   result.get("email_subject"),
            "email_body":      result.get("email_body"),
            "contact_name":    contact.get("name"),
            "contact_email":   contact.get("email"),
            "contact_title":   contact.get("title"),
            "hunter_score":    contact.get("hunter_score"),
            "relevancy_score": result.get("relevancy_score"),
            "matched_project": result.get("matched_our_project", {}).get("name"),
            "message":         f"POST /jobs/{job_id}/decide to approve, edit, or discard.",
        }

    row = result_to_row(result)
    append_to_ledger(row, first=False)
    return {
        "status": result["status"],
        "result": row,
        "errors": result.get("errors", []),
    }
