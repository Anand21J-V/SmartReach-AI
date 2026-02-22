"""
agents/analyzer_agent.py
═════════════════════════
Agent 2 — Contact Analyzer / Selector.

Selection rules (in order):
  1. Hunter.io contacts → auto-selected by score + verification (no LLM needed)
  2. Single contact → auto-selected
  3. Multiple non-Hunter contacts → LLM tiebreaker, rule-based fallback
"""

import time
from typing import Dict, List, Optional

from config.settings import TIER_ICONS, SOURCE_RANK, TITLE_RANK_BY_TIER
from core.state import OutreachState
from core.domain_resolver import resolve_domain
from core.utils import safe_json_loads
from core.llm import llm
from langchain_core.messages import HumanMessage, SystemMessage


def _best_contact_rules(valid: List[Dict], tier: str = "startup") -> Dict:
    """Rule-based contact selection when LLM is unavailable."""
    title_rank = TITLE_RANK_BY_TIER.get(tier, TITLE_RANK_BY_TIER["startup"])

    def ts(t: str) -> int:
        t = (t or "").lower()
        for i, kw in enumerate(title_rank):
            if kw in t:
                return i
        return len(title_rank)

    def ss(s: str) -> int:
        return SOURCE_RANK.get((s or "").lower(), 5)

    def hb(c: Dict) -> int:
        return -1 if c.get("verified") else 0

    return min(valid, key=lambda c: (ss(c.get("source", "")), hb(c), ts(c.get("title", ""))))


def _pick_best_hunter(hunter_contacts: List[Dict]) -> Dict:
    """From Hunter.io contacts, prefer verified and highest score."""
    def rank(c: Dict):
        return (0 if c.get("verified") else 1, -(c.get("hunter_score") or 0))
    return min(hunter_contacts, key=rank)


def analyzer_agent(state: OutreachState) -> OutreachState:
    print("\n" + "=" * 70)
    print("🎯 ANALYZER: Selecting best contact")
    print("=" * 70)

    tier = state.get("company_tier", "startup")
    icon = TIER_ICONS.get(tier, "🏢")
    print(f"   {icon} Tier: {tier.upper()}")

    valid = [
        c for c in state["contacts_found"]
        if c.get("email") and "@" in c.get("email", "")
    ]
    if not valid:
        domain = resolve_domain(state["client_company"])
        valid  = [{
            "name":   f"{state['client_company']} Team",
            "title":  "BD",
            "email":  f"bd@{domain}",
            "source": "emergency",
            "tier":   tier,
        }]

    print(f"\n   {len(valid)} valid contact(s):")
    for i, c in enumerate(valid, 1):
        t     = TIER_ICONS.get(c.get("tier", tier), "")
        score = f" [Hunter:{c['hunter_score']}%]" if c.get("hunter_score") else ""
        print(f"   {i}. {t} {c.get('name')} [{c.get('title')}] "
              f"<{c.get('email')}>{score} ({c.get('source')})")

    # ── Rule 1: Hunter.io auto-wins ───────────────────────────────────
    hunter_valid = [c for c in valid if c.get("source") == "hunter.io"]
    if hunter_valid:
        best   = _pick_best_hunter(hunter_valid)
        score  = best.get("hunter_score", "?")
        ver    = "✅ verified" if best.get("verified") else "⚠️ unverified"
        reason = (f"Hunter.io auto-selected (score={score}, {ver}). "
                  f"Hunter always takes priority.")
        print(f"\n   🏆 Hunter.io AUTO-SELECTED: {best.get('name')} "
              f"[{score}% {ver}] — skipping LLM")
        print(f"   ✅ Final: {best.get('name')} | {best.get('email')}")
        state["best_contact"]       = best
        state["selection_reasoning"] = reason
        state["current_step"]        = "analyzer_complete"
        return state

    # ── Rule 2: Only one contact ──────────────────────────────────────
    if len(valid) == 1:
        print(f"   ✅ Auto-selected (only option): {valid[0].get('name')}")
        state["best_contact"]       = valid[0]
        state["selection_reasoning"] = "Only one contact available"
        state["current_step"]        = "analyzer_complete"
        return state

    # ── Rule 3: LLM tiebreaker ────────────────────────────────────────
    print(f"   🤖 No Hunter contact — LLM picking among {len(valid)} contacts...")
    summary = "\n".join(
        f"  Index {i}: {c.get('name')} | {c.get('title')} | {c.get('email')} | "
        f"{c.get('source')} | hunter_score={c.get('hunter_score','N/A')} | "
        f"verified={c.get('verified','N/A')}"
        for i, c in enumerate(valid)
    )
    tier_rule = (
        "STARTUP — strongly prefer Founder / Co-founder / CEO."    if tier == "startup"
        else "MID-SIZE — prefer VP / Director / Head-of."          if tier == "mid-size"
        else "ENTERPRISE — prefer VP Partnerships / Director Innovation / Chief AI Officer."
    )
    prompt = f"""Pick the BEST contact to cold-email at {state['client_company']}.
Tier: {tier_rule}
Contacts:
{summary}
Source priority (lower = better): serper > github_member > github_org > pattern > generic
Return ONLY: {{"selected_index": <int 0-{len(valid)-1}>, "reasoning": "<one sentence>"}}"""

    best, reason, err = None, "", ""
    for attempt in range(1, 3):
        try:
            r    = llm.invoke([
                SystemMessage(content="JSON-only responder."),
                HumanMessage(content=prompt),
            ])
            res  = safe_json_loads(r.content)
            idx  = max(0, min(int(res.get("selected_index", 0)), len(valid) - 1))
            best = valid[idx]
            reason = res.get("reasoning", "LLM selected")
            print(f"   ✅ LLM picked {idx}: {best.get('name')} — {reason}")
            break
        except Exception as e:
            err = str(e)
            print(f"   ⚠️  Attempt {attempt}: {e}")
            time.sleep(1)

    if best is None:
        best   = _best_contact_rules(valid, tier)
        reason = f"Rule-based fallback ({tier} tier)"
        state["errors"].append(f"Analyzer LLM failed ({err}) — rules used")

    print(f"\n   ✅ Final: {best.get('name')} | {best.get('email')}")
    state["best_contact"]       = best
    state["selection_reasoning"] = reason
    state["current_step"]        = "analyzer_complete"
    return state
