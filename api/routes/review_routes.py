"""
api/routes/review_routes.py
════════════════════════════
FastAPI routes for human review workflow:
  GET  /jobs/{job_id}/pending-review  — list emails awaiting review
  POST /jobs/{job_id}/decide          — send / discard / edit a pending email
"""

from fastapi import APIRouter, HTTPException

from api.models import HumanDecisionRequest
from agents.human_review_agent import _apply_edit_instruction
from agents.sender_agent import sender_agent
from core.ledger import append_to_ledger, result_to_row
from core.pipeline import _jobs

router = APIRouter()


@router.get("/jobs/{job_id}/pending-review", tags=["human_review"])
def get_pending_reviews(job_id: str):
    """
    List all clients in this job that are awaiting human review.
    Returns draft subject, body, and contact details for each.
    """
    if job_id not in _jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    pending = _jobs[job_id].get("pending_review", {})
    out = []
    for key, state in pending.items():
        contact = state.get("best_contact", {})
        out.append({
            "client_key":      key,
            "client_company":  state["client_company"],
            "company_tier":    state.get("company_tier", "startup"),
            "contact_name":    contact.get("name", ""),
            "contact_title":   contact.get("title", ""),
            "contact_email":   contact.get("email", ""),
            "email_source":    contact.get("source", ""),
            "hunter_score":    contact.get("hunter_score"),
            "verified":        contact.get("verified", False),
            "email_subject":   state.get("email_subject", ""),
            "email_body":      state.get("email_body", ""),
            "relevancy_score": state.get("relevancy_score", 0),
            "matched_project": state.get("matched_our_project", {}).get("name", ""),
        })
    return {"job_id": job_id, "pending_count": len(out), "items": out}


@router.post("/jobs/{job_id}/decide", tags=["human_review"])
def submit_human_decision(job_id: str, req: HumanDecisionRequest):
    """
    Submit a human review decision for a pending client email.

    decision: "send" | "discard" | "edit"

    For "edit": provide either:
      - new_subject + new_body  (direct field override), OR
      - edit_instruction         (LLM applies the instruction)

    Call /decide again with decision="send" after editing to dispatch.

    For "send":    email is immediately dispatched via Zoho Mail.
    For "discard": client is marked discarded, written to ledger, removed from queue.
    """
    if job_id not in _jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    pending = _jobs[job_id].get("pending_review", {})
    key     = req.client_key.strip().lower()
    if key not in pending:
        raise HTTPException(
            status_code=404,
            detail=f"No pending review for client_key='{key}'",
        )

    state = pending[key]

    # ── Discard ───────────────────────────────────────────────────────
    if req.decision == "discard":
        state["human_decision"] = "discard"
        state["status"]         = "discarded"
        state["current_step"]   = "discarded"
        row = result_to_row(state)
        append_to_ledger(row, first=False)
        del pending[key]
        return {
            "message": f"Discarded: {state['client_company']}",
            "status":  "discarded",
        }

    # ── Edit ──────────────────────────────────────────────────────────
    elif req.decision == "edit":
        if req.new_subject or req.new_body:
            if req.new_subject:
                state["email_subject"] = req.new_subject
            if req.new_body:
                state["email_body"] = req.new_body
        elif req.edit_instruction:
            s, b = _apply_edit_instruction(
                state["email_subject"], state["email_body"], req.edit_instruction
            )
            state["email_subject"] = s
            state["email_body"]    = b
        else:
            raise HTTPException(
                status_code=400,
                detail="For 'edit' provide new_subject/new_body or edit_instruction",
            )
        contact = state.get("best_contact", {})
        return {
            "message":       "Email updated. Call /decide again with decision='send' to send.",
            "email_subject": state["email_subject"],
            "email_body":    state["email_body"],
            "contact_email": contact.get("email", ""),
        }

    # ── Send ──────────────────────────────────────────────────────────
    elif req.decision == "send":
        state["human_decision"]    = "send"
        state["human_review_done"] = True
        updated_state = sender_agent(state)
        row = result_to_row(updated_state)
        append_to_ledger(row, first=False)
        del pending[key]
        return {
            "message": f"Email sent to {updated_state['best_contact'].get('email', '')}",
            "status":  updated_state["status"],
            "sent_at": updated_state.get("send_timestamp", ""),
            "errors":  updated_state.get("errors", []),
        }

    else:
        raise HTTPException(
            status_code=400,
            detail="decision must be 'send', 'discard', or 'edit'",
        )
