"""
api/routes/email_routes.py
═══════════════════════════
FastAPI routes for email utilities:
  POST /email/edit  — apply LLM edit instruction to a draft
  POST /email/send  — send an email directly via Zoho (bypasses pipeline)
"""

from fastapi import APIRouter, HTTPException, Query

from api.models import EmailEditRequest
from agents.human_review_agent import _apply_edit_instruction
from core.zoho_mailer import send_zoho_email

router = APIRouter()


@router.post("/email/edit", tags=["email"])
def edit_email(req: EmailEditRequest):
    """Apply a freeform LLM edit instruction to an email subject and body."""
    new_subject, new_body = _apply_edit_instruction(req.subject, req.body, req.instruction)
    return {"subject": new_subject, "body": new_body}


@router.post("/email/send", tags=["email"])
def send_email_direct(
    to_email: str = Query(..., description="Recipient email address"),
    subject:  str = Query(..., description="Email subject line"),
    body:     str = Query(..., description="Plain-text email body"),
):
    """
    Send an email directly via Zoho Mail API, bypassing the full pipeline.
    Useful for testing Zoho credentials or sending one-off messages.
    """
    result = send_zoho_email(to_email=to_email, subject=subject, body=body)
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result.get("error", "Send failed"))
    return {"success": True, "to": to_email, "subject": subject}
