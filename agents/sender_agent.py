"""
agents/sender_agent.py
═══════════════════════
Agent 4 — Email Sender.

Dispatches the composed email via Zoho Mail and records the outcome.
"""

from datetime import datetime

from config.settings import TIER_ICONS
from core.state import OutreachState
from core.zoho_mailer import send_zoho_email


def sender_agent(state: OutreachState) -> OutreachState:
    print("\n" + "=" * 70)
    print("📤 SENDER — Zoho Mail (Real Send)")
    print("=" * 70)

    contact  = state["best_contact"]
    to_email = contact.get("email", "")
    subject  = state["email_subject"]
    body     = state["email_body"]
    h_score  = contact.get("hunter_score")
    verified = contact.get("verified", False)
    score_str = (
        f" [Hunter:{h_score}% {'✅verified' if verified else '⚠️unverified'}]"
        if h_score else ""
    )

    print(f"   To      : {to_email}{score_str}")
    print(f"   Subject : {subject}")
    print(f"   Body    : {len(body)} chars")
    print(f"   Time    : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()

    if not to_email or "@" not in to_email:
        err = f"Invalid or empty recipient email: '{to_email}'"
        print(f"   ❌ {err}")
        state["errors"].append(f"Sender: {err}")
        state["sent_successfully"] = False
        state["send_timestamp"]    = ""
        state["status"]            = "failed"
        state["current_step"]      = "complete"
        return state

    result = send_zoho_email(to_email=to_email, subject=subject, body=body)

    if result["success"]:
        print(f"\n   ✅ EMAIL SENT via Zoho Mail  →  {to_email}")
        state["sent_successfully"] = True
        state["send_timestamp"]    = datetime.now().isoformat()
        state["status"]            = "success"
    else:
        err_msg = result.get("error", "Unknown Zoho error")
        print(f"\n   ❌ SEND FAILED: {err_msg}")
        state["errors"].append(f"Sender/Zoho: {err_msg}")
        state["sent_successfully"] = False
        state["send_timestamp"]    = ""
        state["status"]            = "failed"

    state["current_step"] = "complete"
    return state
