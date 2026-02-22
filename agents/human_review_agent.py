"""
agents/human_review_agent.py
═════════════════════════════
Agent 3.5 — Human Review (API-based).

Instead of blocking on stdin, this agent marks the state as
'awaiting_human_review' and pauses the graph. The FastAPI
/jobs/{job_id}/decide endpoint injects the human decision later.

Also contains _apply_edit_instruction() used by the API routes.
"""

from config.settings import HUMAN_REVIEW_ENABLED
from core.state import OutreachState
from core.utils import safe_json_loads
from core.llm import llm
from langchain_core.messages import HumanMessage, SystemMessage


def _apply_edit_instruction(subject: str, body: str, instruction: str) -> tuple:
    """
    Ask the LLM to apply a freeform edit instruction to an email draft.
    Returns (new_subject, new_body). Falls back to originals on failure.
    """
    prompt = f"""Apply the edit instruction to the email below.
Return ONLY JSON with \\n for line breaks.
Subject: {subject}
Body: {body}
Instruction: {instruction}
Return ONLY: {{"subject": "...", "body": "line1\\nline2\\n..."}}"""
    try:
        r = llm.invoke([
            SystemMessage(content="Precise email editor. JSON only."),
            HumanMessage(content=prompt),
        ])
        res         = safe_json_loads(r.content)
        new_subject = res.get("subject", subject).strip() or subject
        new_body    = (res.get("body", body).strip() or body).replace("\\n", "\n")
        return new_subject, new_body
    except Exception as e:
        print(f"  ⚠️  Edit failed ({e}) — keeping original")
        return subject, body


def human_review_agent_api(state: OutreachState) -> OutreachState:
    """
    API-based human review gate.

    If HUMAN_REVIEW_ENABLED is False, auto-approves immediately.
    Otherwise marks state as 'pending' — the graph pauses here and
    waits for the /decide endpoint to inject a decision.
    """
    print("\n" + "=" * 70)
    print("👤 HUMAN REVIEW — API Mode (awaiting external decision)")
    print("=" * 70)

    if not HUMAN_REVIEW_ENABLED:
        print("  ⚠️  Human review disabled — auto-sending.")
        state["human_decision"]    = "send"
        state["human_review_done"] = True
        state["current_step"]      = "human_approved"
        return state

    # Mark as pending — decision will be injected via API
    state["human_decision"]    = "pending"
    state["human_review_done"] = False
    state["current_step"]      = "awaiting_human_review"
    return state


def human_review_router(state: OutreachState) -> str:
    """
    LangGraph conditional edge after human_review node.
    Routes to sender on approval, discard otherwise.
    """
    decision = state.get("human_decision", "")
    if decision == "send":
        return "sender"
    elif decision == "discard":
        return "discard_after_review"
    else:
        # pending / unknown — route to discard to avoid stuck graph
        return "discard_after_review"


def discard_after_review_agent(state: OutreachState) -> OutreachState:
    """Terminal agent for emails discarded during human review."""
    print(f"   🗑️  Discarded — {state['client_company']}")
    state["status"]       = "discarded"
    state["current_step"] = "discarded"
    return state
