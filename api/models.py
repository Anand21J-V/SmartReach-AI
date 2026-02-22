"""
api/models.py
══════════════
Pydantic request and response models for all FastAPI endpoints.
"""

from typing import Optional
from pydantic import BaseModel


class RunRequest(BaseModel):
    limit:            Optional[int] = None
    delay:            int           = 3
    threshold:        int           = 5
    min_score:        int           = 70
    auto:             bool          = False   # True = skip human review, auto-send
    force:            bool          = False


class SingleClientRequest(BaseModel):
    client_company:          str
    context_project_builder: str
    context_tool_used:       str
    context_industry:        str
    context_use_case:        str
    company_tier:            Optional[str] = "startup"


class HumanDecisionRequest(BaseModel):
    job_id:           str
    client_key:       str
    decision:         str              # "send" | "discard" | "edit"
    new_subject:      Optional[str] = None
    new_body:         Optional[str] = None
    edit_instruction: Optional[str] = None


class EmailEditRequest(BaseModel):
    subject:     str
    body:        str
    instruction: str
