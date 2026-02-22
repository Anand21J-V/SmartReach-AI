"""
agents/composer_agent.py
═════════════════════════
Agent 3 — Email Composer (V4.7 Tier-Based Intelligence).

Builds a tier-aware prompt using the email framework from settings,
calls the LLM, and falls back to hardcoded tier templates on failure.
"""

import time
from typing import Dict

from config.settings import TIER_EMAIL_FRAMEWORK, TIER_ICONS
from core.state import OutreachState
from core.utils import safe_json_loads
from core.llm import llm
from langchain_core.messages import HumanMessage, SystemMessage


def _build_composer_prompt(
    client: str,
    fname: str,
    title: str,
    industry: str,
    use_case: str,
    tool: str,
    builder: str,
    our_proj: Dict,
    tier: str,
) -> str:
    fw = TIER_EMAIL_FRAMEWORK.get(tier, TIER_EMAIL_FRAMEWORK["startup"])
    return f"""You are an expert B2B cold email copywriter. Write a highly personalized, professional outreach email.

TARGET
Company     : {client}
Contact     : {fname} ({title})
Industry    : {industry}
What they do: {use_case}
Tools/Stack : {tool[:200]} (built by / in partnership with {builder})
Company Tier: {tier.upper()}

OUR SOLUTION
Project     : {our_proj.get('name', 'AI/ML solution')}
Description : {our_proj.get('description', '')[:350]}

EMAIL FRAMEWORK — {tier.upper()} TIER

TONE
{fw['tone']}

WHAT THEY CARE ABOUT
{fw['what_they_care_about']}

SUBJECT LINE STYLE
{fw['subject_style']}

4-PARAGRAPH STRUCTURE (each paragraph = 1-3 short sentences MAX)
{fw['structure']}

CTA STYLE
End with exactly this type of CTA: "{fw['cta_style']}"

WORD LIMIT
{fw['word_limit']}

ABSOLUTE RULES — NEVER BREAK THESE
- Address contact by first name: {fname}
- NO filler openers: "I hope this...", "I wanted to reach out...", "My name is..."
- NO buzzword stacking: "leverage synergies", "disruptive innovation", "cutting-edge"
- NO long paragraph walls — short punchy lines, visual breathing room
- NO bullet points inside the email body
- {fw['forbidden']}
- Each paragraph separated by a blank line
- Sign off: "Best,\\nAnand\\nSentius Tech"

OUTPUT FORMAT
Return ONLY valid JSON. Use \\n for line breaks. No markdown. No extra keys.

{{"subject": "<curiosity-driven subject, max 55 chars>", "body": "Hi {fname},\\n\\n<P1>\\n\\n<P2>\\n\\n<P3>\\n\\n<P4 with CTA>\\n\\nBest,\\nAnand\\nSentius Tech"}}"""


def _tier_fallback(fname: str, client: str, industry: str, tool: str, tier: str):
    """Hardcoded fallback email templates when LLM fails, one per tier."""
    if tier == "startup":
        subject = f"Turning {client}'s video content into a knowledge engine"[:55]
        body = (
            f"Hi {fname},\n\n"
            f"Noticed {client} is pushing hard on AI-powered experiences — "
            f"the work with {tool[:50]} caught our attention.\n\n"
            f"We built a YouTube Summarizer + RAG system that turns any video content "
            f"into a searchable, queryable knowledge base your team can ship in days.\n\n"
            f"Concrete outcome: users stop scrubbing through recordings and start "
            f"getting instant answers — big engagement lift with zero extra content work.\n\n"
            f"Worth a quick 15-min chat?\n\n"
            f"Best,\nAnand\nSentius Tech"
        )
    elif tier == "mid-size":
        subject = f"Cut video research time at {client} with AI"[:55]
        body = (
            f"Hi {fname},\n\n"
            f"{client}'s focus on {industry} puts you in a strong position "
            f"to capitalize on AI-driven efficiency gains right now.\n\n"
            f"We built a RAG-powered video intelligence system — it indexes all your video "
            f"content and lets your team query it in plain English. No more scrubbing recordings.\n\n"
            f"Teams using this cut video research time by 60%+ and improve knowledge "
            f"retention across departments measurably.\n\n"
            f"Would a 15-min call make sense this week?\n\n"
            f"Best,\nAnand\nSentius Tech"
        )
    else:  # enterprise
        subject = f"AI-native video knowledge infrastructure — {client}"[:55]
        body = (
            f"Hi {fname},\n\n"
            f"Enterprise AI strategies increasingly depend on unlocking unstructured content — "
            f"and video remains largely unsearchable at scale.\n\n"
            f"We've built an enterprise-grade RAG system for video that integrates with "
            f"existing infrastructure and enables natural language Q&A across your entire "
            f"video library, with full governance controls.\n\n"
            f"The result is a scalable knowledge layer that compounds in value as your "
            f"content library grows — and maps cleanly to most enterprise AI roadmaps.\n\n"
            f"Happy to share more if it's relevant to your roadmap.\n\n"
            f"Best,\nAnand\nSentius Tech"
        )
    return subject, body


def email_composer_agent(state: OutreachState) -> OutreachState:
    print("\n" + "=" * 70)
    print("✉️  COMPOSER: Writing personalized email")
    print("=" * 70)

    client   = state["client_company"]
    builder  = state["context_project_builder"]
    tool     = state["context_tool_used"]
    industry = state["context_industry"]
    use_case = state["context_use_case"]
    our_proj = state["matched_our_project"]
    contact  = state["best_contact"]
    tier     = state.get("company_tier", "startup")
    icon     = TIER_ICONS.get(tier, "🌱")
    name     = contact.get("name", "there")
    title    = contact.get("title", "")
    fname    = name.split()[0] if name not in ("there", "") else "there"

    print(f"   🏢 Target   : {client}")
    print(f"   🔧 They use : {tool[:60]}")
    print(f"   🎯 Our pitch: {our_proj.get('name', '')}")
    print(f"   {icon} Tier    : {tier.upper()} — applying tier-based tone & structure")

    prompt = _build_composer_prompt(
        client=client, fname=fname, title=title, industry=industry,
        use_case=use_case, tool=tool, builder=builder, our_proj=our_proj, tier=tier,
    )

    subject, body, err = None, None, ""
    for attempt in range(1, 3):
        try:
            print(f"   🤖 Attempt {attempt}/2...")
            r = llm.invoke([
                SystemMessage(content=(
                    "You are an expert B2B cold email copywriter. "
                    "Output ONLY valid JSON with keys 'subject' and 'body'. "
                    "Use \\n for line breaks in body. Never use markdown or extra keys."
                )),
                HumanMessage(content=prompt),
            ])
            res     = safe_json_loads(r.content)
            subject = res.get("subject", "").strip()
            body    = res.get("body", "").strip()
            if not subject or not body:
                raise ValueError("Empty subject or body")
            body = body.replace("\\n", "\n").replace("\\t", "\t").replace("\\r", "")
            break
        except Exception as e:
            err = str(e)
            print(f"   ⚠️  Attempt {attempt}: {e}")
            time.sleep(1)

    if not subject or not body:
        state["errors"].append(f"Composer failed ({err}) — tier template used")
        subject, body = _tier_fallback(fname, client, industry, tool, tier)

    print(f"\n   📧 Subject : {subject}")
    print(f"   📝 Length  : {len(body.split())} words / {len(body)} chars")
    print(f"\n{'─' * 60}")
    print("   EMAIL PREVIEW:")
    print(f"{'─' * 60}")
    for line in body.split("\n"):
        print(f"   {line}")
    print(f"{'─' * 60}\n")

    state["email_subject"]     = subject
    state["email_body"]        = body
    state["human_review_done"] = False
    state["human_decision"]    = ""
    state["current_step"]      = "email_complete"
    return state
