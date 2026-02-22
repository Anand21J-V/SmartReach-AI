"""
core/state.py
═════════════
LangGraph OutreachState TypedDict definition.
"""

import operator
from typing import TypedDict, Annotated, List, Dict


class OutreachState(TypedDict):
    client_company:          str
    context_project_builder: str
    context_tool_used:       str
    context_industry:        str
    context_use_case:        str
    matched_our_project:     Dict[str, str]
    relevancy_score:         int
    relevancy_reasoning:     str
    is_relevant:             bool
    company_tier:            str
    contacts_found:          List[Dict[str, str]]
    contact_sources:         List[str]
    github_contacts:         List[Dict[str, str]]
    serper_contacts:         List[Dict[str, str]]
    hunter_contacts:         List[Dict[str, str]]
    best_contact:            Dict[str, str]
    selection_reasoning:     str
    email_subject:           str
    email_body:              str
    human_decision:          str
    human_review_done:       bool
    sent_successfully:       bool
    send_timestamp:          str
    errors:                  Annotated[List[str], operator.add]
    current_step:            str
    status:                  str
