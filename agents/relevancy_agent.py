"""
agents/relevancy_agent.py
══════════════════════════
Agent 0 — Relevancy Scorer.

Uses the LLM to match a client against our 3 projects and score 0-10.
Routes to scraper if relevant, skip agent if not.
"""

from config.settings import OUR_PROJECTS, RELEVANCY_THRESHOLD, TIER_ICONS
from core.state import OutreachState
from core.utils import safe_json_loads
from core.llm import llm
from langchain_core.messages import HumanMessage, SystemMessage


def relevancy_agent(state: OutreachState) -> OutreachState:
    print("\n" + "=" * 70)
    print("🧠 RELEVANCY: Scoring client against our projects")
    print("=" * 70)

    client   = state["client_company"]
    tool     = state["context_tool_used"]
    industry = state["context_industry"]
    use_case = state["context_use_case"]

    print(f"   🏢 Client   : {client}")
    print(f"   🔧 They use : {tool[:70]}")
    print(f"   🏭 Industry : {industry}")

    our_text = "\n\n".join(
        f"PROJECT {i+1}: {p['name']}\nDesc: {p['description']}\nKeywords: {','.join(p['keywords'])}"
        for i, p in enumerate(OUR_PROJECTS)
    )
    prompt = f"""Score which of OUR projects best fits this client.
CLIENT: {client}
  Uses/works with: {tool[:200]}
  Industry: {industry}
  Use Case: {use_case}
OUR PROJECTS:
{our_text}
Score 0-10. Return ONLY JSON:
{{"best_project_index": <0-{len(OUR_PROJECTS)-1} or -1>, "relevancy_score": <int>, "reasoning": "<one sentence>"}}"""

    try:
        r   = llm.invoke([
            SystemMessage(content="JSON-only relevancy scorer."),
            HumanMessage(content=prompt),
        ])
        res    = safe_json_loads(r.content)
        idx    = res.get("best_project_index", -1)
        score  = res.get("relevancy_score", 0)
        reason = res.get("reasoning", "")

        if 0 <= idx < len(OUR_PROJECTS) and score >= RELEVANCY_THRESHOLD:
            state["matched_our_project"] = OUR_PROJECTS[idx]
            state["relevancy_score"]     = score
            state["relevancy_reasoning"] = reason
            state["is_relevant"]         = True
            print(f"\n   ✅ MATCH ({score}/10): {OUR_PROJECTS[idx]['name']}")
            print(f"   💡 {reason}")
        else:
            state["matched_our_project"] = {}
            state["relevancy_score"]     = score
            state["relevancy_reasoning"] = reason
            state["is_relevant"]         = False
            print(f"\n   ⛔ NOT RELEVANT ({score}/10)")

    except Exception as e:
        state["errors"].append(f"Relevancy: {e}")
        state["is_relevant"]         = False
        state["matched_our_project"] = {}
        state["relevancy_score"]     = 0
        state["relevancy_reasoning"] = f"Error: {e}"

    state["current_step"] = "relevancy_complete"
    return state


def relevancy_router(state: OutreachState) -> str:
    """LangGraph conditional edge: relevant → scraper, else → skip."""
    return "scraper" if state.get("is_relevant") else "skip"


def skip_agent(state: OutreachState) -> OutreachState:
    """Terminal agent for irrelevant clients."""
    print(f"   ⛔ SKIPPING {state['client_company']} — not relevant")
    state["status"]            = "skipped"
    state["current_step"]      = "skipped"
    state["sent_successfully"] = False
    state["send_timestamp"]    = ""
    return state
