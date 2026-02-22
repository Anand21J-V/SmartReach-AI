"""
═══════════════════════════════════════════════════════════════════════
LANGGRAPH AUTONOMOUS CLIENT OUTREACH SYSTEM — VERSION 4.7
FastAPI Edition
═══════════════════════════════════════════════════════════════════════

CHANGES FROM V4.6:
──────────────────────────────────────────────────────────────────────
★ TIER-BASED EMAIL INTELLIGENCE in email_composer_agent()

  Emails dynamically adapt tone, structure, and CTA based on tier:

  🌱 Startup   → Direct, high-energy, vision-driven, bold
  🏢 Mid-size  → Value-oriented, operational, ROI-focused
  🏦 Enterprise → Executive, clean, strategic, non-salesy

  Enforced 4-paragraph structure for all tiers:
    P1 → Personalization + credibility hook
    P2 → Specific value proposition
    P3 → Concrete outcome for THEIR company
    P4 → Low-friction CTA

  Hard constraints:
    - 120-140 words max
    - No filler openers, no buzzword stacking
    - Short punchy lines, visual breathing room
    - Curiosity-driven subject lines

★ HTML email rendering: paragraphs with proper spacing (not <br> soup)

═══════════════════════════════════════════════════════════════════════
"""

import os, re, sys, json, time, operator, io
import pandas as pd
import requests
import asyncio
from typing import TypedDict, Annotated, List, Dict, Any, Optional
from datetime import datetime
from dotenv import load_dotenv

from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks, Query
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from supabase import create_client, Client as SupabaseClient
from langgraph.graph import StateGraph, END
from langchain_groq import ChatGroq
from langchain_core.messages import HumanMessage, SystemMessage

load_dotenv()

GROQ_API_KEY   = os.getenv("GROQ_API_KEY")
SERPER_API_KEY = os.getenv("SERPER_API_KEY")
HUNTER_API_KEY = os.getenv("HUNTER_API_KEY")
SUPABASE_URL   = os.getenv("SUPABASE_URL")
SUPABASE_KEY   = os.getenv("SUPABASE_KEY")
SUPABASE_TABLE = os.getenv("SUPABASE_TABLE", "outreach_ledger")
ZOHO_CLIENT_ID     = os.getenv("ZOHO_CLIENT_ID")
ZOHO_CLIENT_SECRET = os.getenv("ZOHO_CLIENT_SECRET")
ZOHO_REFRESH_TOKEN = os.getenv("ZOHO_REFRESH_TOKEN")
ZOHO_REGION        = os.getenv("ZOHO_REGION", "com")
ZOHO_FROM_EMAIL    = os.getenv("ZOHO_FROM_EMAIL")
ZOHO_ACCOUNT_ID    = os.getenv("ZOHO_ACCOUNT_ID")

_supabase: Optional[SupabaseClient] = None

def get_supabase() -> SupabaseClient:
    global _supabase
    if _supabase is None:
        if not SUPABASE_URL or not SUPABASE_KEY:
            raise RuntimeError("SUPABASE_URL and SUPABASE_KEY must be set in .env")
        _supabase = create_client(SUPABASE_URL, SUPABASE_KEY)
    return _supabase

HUMAN_REVIEW_ENABLED: bool = True
HUNTER_MIN_SCORE:     int  = 70
RELEVANCY_THRESHOLD:  int  = 5

llm = ChatGroq(model="llama-3.3-70b-versatile", api_key=GROQ_API_KEY, temperature=0.3)

OUR_PROJECTS: List[Dict[str, str]] = [
    {
        "name": "YouTube Summarizer & RAG & Talk System",
        "description": (
            "AI system that ingests YouTube videos, generates smart summaries, "
            "builds a RAG (Retrieval-Augmented Generation) knowledge base, and allows "
            "users to 'talk' to video content via natural language Q&A. "
            "Useful for education, training, media, and e-learning platforms."
        ),
        "keywords": ["video", "summarize", "rag", "education", "content", "media",
                     "e-learning", "youtube", "nlp", "knowledge base", "training"],
    },
    {
        "name": "Vision Similarity Search with best ReRanking Logic",
        "description": (
            "Computer vision pipeline for image and product similarity search with "
            "advanced reranking. Finds visually similar items from large catalogues. "
            "Ideal for e-commerce, retail, fashion, marketplaces, and visual discovery."
        ),
        "keywords": ["vision", "image", "similarity", "search", "ecommerce", "retail",
                     "fashion", "product", "catalogue", "visual", "reranking", "cv"],
    },
    {
        "name": "Travel Vehicles Scraper — Buses, Trains & Flights",
        "description": (
            "Automated data scraping and aggregation system for travel vehicle data — "
            "buses, trains, flights. Provides real-time price comparison, seat availability, "
            "and route intelligence for travel platforms, OTAs, and trip planners."
        ),
        "keywords": ["travel", "bus", "train", "flight", "scraper", "ota", "booking",
                     "price", "aggregation", "transport", "trip", "route"],
    },
]

LEDGER_PATH    = "outreach_ledger_backup.csv"
LEDGER_COLUMNS = [
    "Client_Company", "Company_Tier", "Status", "Relevancy_Score", "Our_Matched_Project",
    "Relevancy_Reason", "Context_Project_Builder", "Context_Tool_Used",
    "Contact_Name", "Contact_Title", "Contact_Email", "Email_Source",
    "Email_Subject", "Email_Body", "Sent_At",
    "GitHub_Contacts", "Serper_Contacts", "Hunter_Contacts",
    "Processed_At", "Errors",
]

# ═══════════════════════════════════════════════════════════════════════
# FASTAPI APP
# ═══════════════════════════════════════════════════════════════════════

app = FastAPI(
    title="LangGraph Autonomous Client Outreach System",
    description="V4.7 — Tier-Based Email Intelligence + Zoho Mail",
    version="4.7.0",
)

# ← ADD THIS BLOCK RIGHT HERE
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:8080", "http://127.0.0.1:8080"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ─── In-memory job store ───────────────────────────────────────────────
_jobs: Dict[str, Dict[str, Any]] = {}

# ═══════════════════════════════════════════════════════════════════════
# PYDANTIC REQUEST/RESPONSE MODELS
# ═══════════════════════════════════════════════════════════════════════

class RunRequest(BaseModel):
    limit:     Optional[int]  = None
    delay:     int            = 3
    threshold: int            = 5
    min_score: int            = 70
    auto:      bool           = False   # True = skip human review
    force:     bool           = False

class SingleClientRequest(BaseModel):
    client_company:          str
    context_project_builder: str
    context_tool_used:       str
    context_industry:        str
    context_use_case:        str
    company_tier:            Optional[str] = "startup"

class HumanDecisionRequest(BaseModel):
    job_id:      str
    client_key:  str
    decision:    str              # "send" | "discard" | "edit"
    new_subject: Optional[str] = None
    new_body:    Optional[str] = None
    edit_instruction: Optional[str] = None

class EmailEditRequest(BaseModel):
    subject:     str
    body:        str
    instruction: str

# ═══════════════════════════════════════════════════════════════════════
# TIER-BASED EMAIL FRAMEWORK
# ═══════════════════════════════════════════════════════════════════════

_TIER_EMAIL_FRAMEWORK: Dict[str, Dict[str, str]] = {
    "startup": {
        "tone": (
            "Direct, high-energy, vision-driven, slightly bold. "
            "Founders move fast — match their energy. "
            "No corporate speak. Sound like a peer who gets it."
        ),
        "what_they_care_about": "Speed to ship, competitive edge, growth, doing more with less.",
        "subject_style": (
            "Bold and curiosity-driven. Make them think 'I need to read this.' "
            "Examples: 'Turning your video content into a knowledge engine', "
            "'The AI layer your platform is missing', 'Ship faster with RAG-powered video Q&A'"
        ),
        "structure": (
            "P1: Hook on what they're building or the problem they're solving.\n"
            "P2: What we built and why it's relevant to them specifically.\n"
            "P3: Concrete outcome — what changes for them after this.\n"
            "P4: Micro-CTA. Keep it casual and low-friction."
        ),
        "cta_style": "Worth a quick 15-min chat?",
        "word_limit": "110-130 words max",
        "forbidden": (
            "No 'I hope this finds you well'. No 'I wanted to reach out'. "
            "No buzzword stacking. No long paragraphs. No passive voice."
        ),
    },
    "mid-size": {
        "tone": (
            "Value-oriented, operational, structured. "
            "Directors and VPs care about ROI, team efficiency, and measurable outcomes. "
            "Sound credible and results-focused."
        ),
        "what_they_care_about": (
            "Scaling systems, department-level ROI, reducing operational friction, "
            "integration with existing workflows."
        ),
        "subject_style": (
            "ROI or efficiency-framed. Clear benefit signal. "
            "Examples: 'Cut video research time by 60% with AI', "
            "'Searchable video knowledge — built for your team', "
            "'Your video content, now fully queryable'"
        ),
        "structure": (
            "P1: Acknowledge what their team/department is doing (show you know them).\n"
            "P2: The operational gap our solution fills.\n"
            "P3: Specific measurable outcome or efficiency gain.\n"
            "P4: Clear, professional CTA."
        ),
        "cta_style": "Would a 15-min call make sense this week?",
        "word_limit": "120-140 words max",
        "forbidden": (
            "No vague claims. No 'synergy'. No 'leverage'. "
            "No generic AI pitch. Be specific about impact."
        ),
    },
    "enterprise": {
        "tone": (
            "Executive, clean, strategic, non-salesy. "
            "C-suite and VPs care about strategic alignment, risk, governance, scalability. "
            "Sound like a strategic partner — not a vendor. Never pushy."
        ),
        "what_they_care_about": (
            "Strategic roadmap alignment, risk reduction, enterprise-grade scalability, "
            "governance, integration with existing infrastructure."
        ),
        "subject_style": (
            "Strategic and executive-level. Thought-leadership adjacent. "
            "Examples: 'AI-native video knowledge infrastructure for enterprise', "
            "'Scalable RAG architecture for your content ecosystem', "
            "'Extending your AI stack with video intelligence'"
        ),
        "structure": (
            "P1: Strategic observation about their industry or AI direction.\n"
            "P2: What we've built and how it maps to enterprise-scale needs.\n"
            "P3: Strategic outcome — competitive positioning or operational scale.\n"
            "P4: Soft, executive-appropriate CTA. No pressure."
        ),
        "cta_style": "Happy to share more if it's relevant to your roadmap.",
        "word_limit": "120-140 words max",
        "forbidden": (
            "No cold-sales tone. No urgency pressure. No 'just following up'. "
            "No feature-dumping. No buzzword overload. "
            "Do NOT start with 'I' — start with the company or an insight."
        ),
    },
}


def _build_composer_prompt(client, fname, title, industry, use_case, tool, builder, our_proj, tier):
    fw = _TIER_EMAIL_FRAMEWORK.get(tier, _TIER_EMAIL_FRAMEWORK["startup"])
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


# ═══════════════════════════════════════════════════════════════════════
# ZOHO MAIL
# ═══════════════════════════════════════════════════════════════════════

def get_zoho_access_token() -> str:
    url = f"https://accounts.zoho.{ZOHO_REGION}/oauth/v2/token"
    print(f"      🔑 Fetching Zoho access token  [{ZOHO_REGION}]...")
    response = requests.post(url, data={
        "refresh_token": ZOHO_REFRESH_TOKEN,
        "client_id": ZOHO_CLIENT_ID,
        "client_secret": ZOHO_CLIENT_SECRET,
        "grant_type": "refresh_token",
    }, timeout=15)
    data = response.json()
    if "access_token" not in data:
        raise Exception(f"Zoho token error — response: {data}")
    print("      ✅ Zoho access token obtained")
    return data["access_token"]


def send_zoho_email(to_email: str, subject: str, body: str) -> Dict[str, Any]:
    missing = [n for n, v in [
        ("ZOHO_CLIENT_ID", ZOHO_CLIENT_ID), ("ZOHO_CLIENT_SECRET", ZOHO_CLIENT_SECRET),
        ("ZOHO_REFRESH_TOKEN", ZOHO_REFRESH_TOKEN), ("ZOHO_FROM_EMAIL", ZOHO_FROM_EMAIL),
        ("ZOHO_ACCOUNT_ID", ZOHO_ACCOUNT_ID),
    ] if not v]
    if missing:
        return {"success": False, "status_code": 0, "response": {},
                "error": f"Missing Zoho env vars: {', '.join(missing)}"}
    try:
        access_token = get_zoho_access_token()
    except Exception as e:
        return {"success": False, "status_code": 0, "response": {}, "error": str(e)}

    url = f"https://mail.zoho.{ZOHO_REGION}/api/accounts/{ZOHO_ACCOUNT_ID}/messages"
    headers = {"Authorization": f"Zoho-oauthtoken {access_token}", "Content-Type": "application/json"}

    # Convert plain-text body to clean HTML with proper paragraph spacing
    paragraphs = body.split("\n\n")
    html_parts = []
    for para in paragraphs:
        lines = para.strip().split("\n")
        html_line = "<br>".join(lines)
        html_parts.append(f"<p style='margin:0 0 16px 0;'>{html_line}</p>")
    html_body = (
        "<div style='font-family:Arial,sans-serif;font-size:14px;"
        "line-height:1.7;color:#222;max-width:560px;'>"
        + "".join(html_parts) + "</div>"
    )

    payload = {
        "fromAddress": ZOHO_FROM_EMAIL,
        "toAddress": to_email,
        "subject": subject,
        "content": html_body,
        "mailFormat": "html",
    }
    print(f"      📤 Calling Zoho Mail API...")
    print(f"         From    : {ZOHO_FROM_EMAIL}")
    print(f"         To      : {to_email}")
    print(f"         Subject : {subject[:60]}")
    try:
        response = requests.post(url, headers=headers, data=json.dumps(payload), timeout=20)
        resp_data = response.json()
        success = response.status_code in (200, 201)
        if success:
            print(f"      ✅ Zoho: Email sent!  (HTTP {response.status_code})")
        else:
            print(f"      ❌ Zoho: Failed  (HTTP {response.status_code})")
            print(f"         Response: {resp_data}")
        return {"success": success, "status_code": response.status_code,
                "response": resp_data, "error": "" if success else str(resp_data)}
    except requests.exceptions.Timeout:
        err = "Zoho API request timed out (>20 s)"
        print(f"      ❌ {err}")
        return {"success": False, "status_code": 0, "response": {}, "error": err}
    except Exception as e:
        err = f"Zoho request exception: {e}"
        print(f"      ❌ {err}")
        return {"success": False, "status_code": 0, "response": {}, "error": err}


# ═══════════════════════════════════════════════════════════════════════
# DYNAMIC DOMAIN RESOLVER
# ═══════════════════════════════════════════════════════════════════════

_DOMAIN_CACHE: Dict[str, str] = {}
_SKIP_DOMAINS = {
    "wikipedia.org", "linkedin.com", "crunchbase.com", "bloomberg.com",
    "forbes.com", "techcrunch.com", "reuters.com", "businesswire.com",
    "prnewswire.com", "sec.gov", "glassdoor.com", "indeed.com",
    "twitter.com", "x.com", "facebook.com", "instagram.com",
    "youtube.com", "github.com", "pitchbook.com", "owler.com",
    "zoominfo.com", "dnb.com", "g2.com", "trustpilot.com",
    "reddit.com", "quora.com", "medium.com",
}

def _is_noise_domain(domain: str) -> bool:
    return any(skip in domain.lower() for skip in _SKIP_DOMAINS)

def _extract_domain_from_url(url: str) -> Optional[str]:
    try:
        from urllib.parse import urlparse
        parsed = urlparse(url if url.startswith("http") else "https://" + url)
        netloc = parsed.netloc or parsed.path
        domain = netloc.replace("www.", "").strip().lower()
        if "." in domain and " " not in domain and len(domain) > 3:
            return domain
    except Exception:
        pass
    return None

def resolve_domain(company_name: str) -> str:
    key = company_name.strip().lower()
    if key in _DOMAIN_CACHE:
        return _DOMAIN_CACHE[key]
    domain = None
    if SERPER_API_KEY:
        try:
            resp = requests.post(
                "https://google.serper.dev/search",
                headers={"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"},
                data=json.dumps({"q": f"{company_name} official website", "num": 5}),
                timeout=8,
            )
            if resp.status_code == 200:
                data = resp.json()
                sitelinks = data.get("sitelinks", []) or data.get("knowledgeGraph", {}).get("sitelinks", [])
                for sl in sitelinks:
                    link = sl.get("link") or sl.get("sitelink", "")
                    if link:
                        d = _extract_domain_from_url(link)
                        if d and not _is_noise_domain(d):
                            domain = d; break
                if not domain:
                    for result in data.get("organic", [])[:5]:
                        d = _extract_domain_from_url(result.get("link", ""))
                        if d and not _is_noise_domain(d):
                            domain = d; break
        except Exception as e:
            print(f"      ⚠️  Domain lookup failed for '{company_name}': {e}")
    if not domain:
        domain = re.sub(r"[^a-z0-9]", "", key) + ".com"
        print(f"      ⚠️  Domain fallback for '{company_name}' → {domain}")
    _DOMAIN_CACHE[key] = domain
    return domain

def prefetch_domains(company_names: List[str], delay: float = 0.4) -> Dict[str, str]:
    print("\n" + "─" * 65)
    print("🌐 PRE-FETCHING DOMAINS via Serper  (dynamic, no hardcoding)")
    print("─" * 65)
    results: Dict[str, str] = {}
    total = len(company_names)
    for i, name in enumerate(company_names, 1):
        key = name.strip().lower()
        if key in _DOMAIN_CACHE:
            results[name] = _DOMAIN_CACHE[key]
            print(f"   [{i:>3}/{total}] ✅ cache  {name:<30} → {_DOMAIN_CACHE[key]}")
            continue
        domain = resolve_domain(name)
        results[name] = domain
        icon = "🌐" if not domain.endswith(".com") or "." in domain.split(".")[0] else "🔵"
        print(f"   [{i:>3}/{total}] {icon} live   {name:<30} → {domain}")
        if i < total:
            time.sleep(delay)
    fallbacks = sum(1 for d in results.values() if d.endswith(".com") and d.replace(".com", "").isalpha())
    print(f"\n   ✅ Resolved : {len(results)} companies")
    print(f"   ⚠️  Fallbacks: {fallbacks} (naive .com guess)")
    print("─" * 65)
    return results


# ═══════════════════════════════════════════════════════════════════════
# UTILITY
# ═══════════════════════════════════════════════════════════════════════

def safe_json_loads(text: str) -> Any:
    text = re.sub(r"```json\s*|```\s*", "", text).strip()
    first_brace   = text.find("{")
    first_bracket = text.find("[")
    if first_brace == -1 and first_bracket == -1:
        raise ValueError("No JSON found")
    if first_brace != -1 and (first_bracket == -1 or first_brace < first_bracket):
        open_ch, close_ch, start = "{", "}", first_brace
    else:
        open_ch, close_ch, start = "[", "]", first_bracket
    depth, end = 0, start
    for i, ch in enumerate(text[start:], start):
        if ch == open_ch:   depth += 1
        elif ch == close_ch:
            depth -= 1
            if depth == 0: end = i + 1; break
    raw = text[start:end]
    def _repair(s):
        result, in_string, i = [], False, 0
        while i < len(s):
            ch = s[i]
            if ch == "\\" and in_string:
                result.append(ch); i += 1
                if i < len(s): result.append(s[i])
            elif ch == '"':
                in_string = not in_string; result.append(ch)
            elif in_string:
                if   ch == "\n": result.append("\\n")
                elif ch == "\r": result.append("\\r")
                elif ch == "\t": result.append("\\t")
                elif ord(ch) < 0x20: result.append(f"\\u{ord(ch):04x}")
                else: result.append(ch)
            else:
                result.append(ch)
            i += 1
        return "".join(result)
    return json.loads(_repair(raw))

def search_google(query: str, num: int = 10) -> List[Dict]:
    if not SERPER_API_KEY: return []
    try:
        r = requests.post(
            "https://google.serper.dev/search",
            headers={"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"},
            data=json.dumps({"q": query, "num": num}), timeout=10,
        )
        if r.status_code == 200: return r.json().get("organic", [])
    except Exception as e:
        print(f"      ❌ Serper: {e}")
    return []

def extract_emails(text: str) -> List[str]:
    return re.findall(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b", text)

def email_variations(name: str, domain: str) -> List[str]:
    parts = name.lower().replace(",", "").split()
    if len(parts) >= 2:
        f, l = parts[0], parts[-1]
        return [f"{f}@{domain}", f"{f}.{l}@{domain}", f"{f[0]}{l}@{domain}"]
    return [f"{parts[0]}@{domain}"] if parts else []

def github_search(company: str) -> List[Dict]:
    contacts = []
    headers = {"Accept": "application/vnd.github.v3+json", "User-Agent": "Mozilla/5.0"}
    try:
        r = requests.get("https://api.github.com/search/users",
                         params={"q": f"{company} type:org", "per_page": 3},
                         headers=headers, timeout=10)
        if r.status_code == 200 and r.json().get("items"):
            org = r.json()["items"][0]["login"]
            org_r = requests.get(f"https://api.github.com/orgs/{org}", headers=headers, timeout=10)
            if org_r.status_code == 200 and org_r.json().get("email"):
                contacts.append({"name": f"{company} Team", "title": "Organization",
                                  "email": org_r.json()["email"], "source": "github_org"})
            mem_r = requests.get(f"https://api.github.com/orgs/{org}/public_members",
                                 headers=headers, params={"per_page": 5}, timeout=10)
            if mem_r.status_code == 200:
                for m in mem_r.json()[:3]:
                    ur = requests.get(f"https://api.github.com/users/{m['login']}", headers=headers, timeout=10)
                    if ur.status_code == 200:
                        ud = ur.json()
                        if ud.get("email"):
                            bio = (ud.get("bio") or "").lower()
                            t = ("CEO/Founder" if any(w in bio for w in ["ceo","founder"])
                                 else "CTO" if "cto" in bio else "Member")
                            contacts.append({"name": ud.get("name", m["login"]),
                                             "title": t, "email": ud["email"], "source": "github_member"})
                    time.sleep(0.3)
        time.sleep(0.5)
    except Exception as e:
        print(f"      ❌ GitHub: {e}")
    return contacts


# ═══════════════════════════════════════════════════════════════════════
# HUNTER.IO
# ═══════════════════════════════════════════════════════════════════════

def _hunter_api_call(domain=None, company=None, first_name=None, last_name=None, full_name=None, max_duration=10):
    if not HUNTER_API_KEY: return None
    params: Dict[str, Any] = {"api_key": HUNTER_API_KEY, "max_duration": max_duration}
    if domain:    params["domain"] = domain
    elif company: params["company"] = company
    else:         return None
    if first_name and last_name:
        params["first_name"] = first_name; params["last_name"] = last_name
    elif full_name:
        params["full_name"] = full_name
    else:
        return None
    try:
        r = requests.get("https://api.hunter.io/v2/email-finder", params=params, timeout=12)
        if r.status_code != 200:
            err = r.json().get("errors", [{}])
            detail = err[0].get("details", str(r.status_code)) if err else str(r.status_code)
            print(f"      ⚠️  Hunter API error: {detail}")
            return None
        return r.json()
    except Exception as e:
        print(f"      ❌ Hunter request failed: {e}")
        return None

def hunter_find(name: str, domain: str, company: Optional[str] = None, min_score: int = HUNTER_MIN_SCORE) -> Optional[Dict]:
    if not HUNTER_API_KEY or not name.strip(): return None
    parts = name.strip().split()
    first = parts[0] if len(parts) >= 1 else None
    last  = parts[-1] if len(parts) >= 2 else None
    full  = name.strip()
    result = None
    if first and last and first != last:
        raw = _hunter_api_call(domain=domain, first_name=first, last_name=last)
        if raw and raw.get("data", {}).get("email"): result = raw["data"]
    if not result:
        raw = _hunter_api_call(domain=domain, full_name=full)
        if raw and raw.get("data", {}).get("email"): result = raw["data"]
    if not result and company:
        raw = _hunter_api_call(company=company, full_name=full)
        if raw and raw.get("data", {}).get("email"): result = raw["data"]
    if not result: return None
    score = result.get("score") or 0
    if score < min_score:
        print(f"      ⚠️  Hunter found {result.get('email')} but score {score} < threshold {min_score} — filtered")
        return {"_below_threshold": True, "email": result.get("email"), "hunter_score": score, "threshold": min_score}
    verification = (result.get("verification", {}).get("status")
                    or result.get("verification", {}).get("result") or "unknown")
    verified = verification in ("deliverable", "valid")
    conf = "🟢 HIGH" if score >= 90 else "🟡 MED" if score >= 70 else "🔴 LOW"
    print(f"      ✅ Hunter: {result['email']} | score={score} {conf} | "
          f"pos={result.get('position', '?')} | verify={verification}")
    return {"email": result["email"], "source": "hunter.io", "hunter_score": score,
            "hunter_position": result.get("position", ""),
            "hunter_verification": verification, "verified": verified}


# ═══════════════════════════════════════════════════════════════════════
# STATE
# ═══════════════════════════════════════════════════════════════════════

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


# ═══════════════════════════════════════════════════════════════════════
# PRE-PROCESSING
# ═══════════════════════════════════════════════════════════════════════

def score_relevancy_fast(project_name: str, industry: str, use_case: str) -> int:
    text = f"{project_name} {industry} {use_case}".lower()
    return max(sum(1 for kw in p["keywords"] if kw in text) for p in OUR_PROJECTS)

TIER_ORDER = {"startup": 0, "mid-size": 1, "enterprise": 2}

_ENTERPRISE_HINTS = [
    "microsoft", "google", "amazon", "meta", "apple", "ibm", "oracle",
    "salesforce", "sap", "adobe", "intel", "nvidia", "tesla", "uber",
    "airbnb", "netflix", "twitter", "linkedin", "stripe", "shopify",
    "enterprise", "fortune 500", "fortune500", "global", "multinational",
    "publicly traded", "listed", "nyse", "nasdaq",
]
_MID_HINTS = [
    "series b", "series c", "series d", "scaleup", "scale-up",
    "100 employees", "500 employees", "1000 employees", "mid-size",
    "midsize", "growth stage", "established",
]

def classify_tier(company_name: str, context_text: str = "") -> str:
    text = f"{company_name} {context_text}".lower()
    if any(h in text for h in _ENTERPRISE_HINTS): return "enterprise"
    if any(h in text for h in _MID_HINTS):        return "mid-size"
    return "startup"

def extract_client_list(client_str: str, limit: int = 10) -> List[str]:
    if not client_str or pd.isna(client_str): return []
    raw = str(client_str)
    skip_patterns = [
        "open source", "github stars", "community", "researchers", "developers",
        "students", "users", "enterprises", "n/a", "none", "—", "-",
        "knowledge workers", "daily active", "professionals", "million",
        "ai builders", "ai startups", "consumers worldwide", "data teams",
        "energy sector", "fortune 500", "manufacturing", "pharmaceutical",
        "podcasters", "research institutions", "smart building", "tiktok content",
    ]
    if any(p in raw.lower() for p in skip_patterns): return []
    parts = re.split(r"[,;/|&\n]+", raw)
    clients = []
    for p in parts:
        p = p.strip().strip('"\'').strip()
        p = re.sub(r"\(.*?\)", "", p).strip()
        if len(p) >= 2 and len(p) <= 60:
            clients.append(p)
        if len(clients) >= limit: break
    return clients

def build_client_outreach_list(df: pd.DataFrame) -> List[Dict]:
    print("\n" + "=" * 70)
    print("📋 PRE-PROCESSING: Building Client Outreach List from CSV")
    print("   Priority: 🌱 Startup → 🏢 Mid-size → 🏦 Enterprise")
    print("=" * 70)
    client_map: Dict[str, Dict] = {}
    total_rows, relevant_rows, total_clients, deduped = len(df), 0, 0, 0
    for _, row in df.iterrows():
        proj_name  = str(row.get("Project Name", ""))
        industry   = str(row.get("Industry_Vertical", ""))
        use_case   = str(row.get("Use_Case", ""))
        builder    = str(row.get("Company Name", ""))
        client_str = str(row.get("Client", ""))
        score = score_relevancy_fast(proj_name, industry, use_case)
        if score == 0: continue
        relevant_rows += 1
        clients = extract_client_list(client_str, limit=10)
        for client in clients:
            total_clients += 1
            key  = client.strip().lower()
            tier = classify_tier(client, f"{industry} {use_case}")
            if key not in client_map:
                client_map[key] = {
                    "client_company": client, "context_project_builder": builder,
                    "context_tool_used": proj_name[:120], "context_industry": industry,
                    "context_use_case": use_case, "keyword_score": score, "company_tier": tier,
                }
            else:
                deduped += 1
                existing_tier = client_map[key].get("company_tier", "enterprise")
                if score > client_map[key]["keyword_score"] or (
                    score == client_map[key]["keyword_score"]
                    and TIER_ORDER.get(tier, 2) < TIER_ORDER.get(existing_tier, 2)
                ):
                    client_map[key].update({
                        "context_project_builder": builder, "context_tool_used": proj_name[:120],
                        "context_industry": industry, "context_use_case": use_case,
                        "keyword_score": score, "company_tier": tier,
                    })
    result = sorted(client_map.values(), key=lambda c: TIER_ORDER.get(c.get("company_tier", "enterprise"), 2))
    tier_counts = {"startup": 0, "mid-size": 0, "enterprise": 0}
    for c in result:
        t = c.get("company_tier", "enterprise")
        tier_counts[t] = tier_counts.get(t, 0) + 1
    print(f"   CSV rows total            : {total_rows}")
    print(f"   Rows with relevant domain : {relevant_rows}")
    print(f"   Raw client mentions       : {total_clients}")
    print(f"   Duplicates merged         : {deduped}")
    print(f"   ✅ Unique clients         : {len(result)}")
    print(f"      🌱 Startups   : {tier_counts['startup']}")
    print(f"      🏢 Mid-size   : {tier_counts['mid-size']}")
    print(f"      🏦 Enterprise : {tier_counts['enterprise']}")
    return result


# ═══════════════════════════════════════════════════════════════════════
# AGENT 1 — SCRAPER
# ═══════════════════════════════════════════════════════════════════════

TIER_QUERIES: Dict[str, List[str]] = {
    "startup": [
        "{target} founder CEO email contact",
        "{target} co-founder startup linkedin",
        "{target} startup founder site:linkedin.com",
        'site:crunchbase.com "{target}" founder CEO',
        '"{target}" founder email angel.co OR crunchbase',
    ],
    "mid-size": [
        "{target} CEO CTO VP email contact",
        "{target} leadership team director email",
        "{target} head of partnerships business development email",
        'site:linkedin.com "{target}" CEO OR CTO OR VP',
        "{target} company executives contact page",
    ],
    "enterprise": [
        "{target} VP director partnerships email contact",
        "{target} innovation team AI strategy contact",
        "{target} chief technology officer email",
        'site:linkedin.com "{target}" VP director',
        "{target} enterprise partnerships business development",
    ],
}

TIER_SERPER_NUM: Dict[str, int] = {"startup": 8, "mid-size": 7, "enterprise": 6}
TIER_ICONS:      Dict[str, str] = {"startup": "🌱", "mid-size": "🏢", "enterprise": "🏦"}


def scraper_agent(state: OutreachState) -> OutreachState:
    print("\n" + "=" * 70)
    print("🔍 SCRAPER: Finding contacts at CLIENT company")
    print("=" * 70)
    target = state["client_company"]
    tier   = state.get("company_tier", "startup")
    icon   = TIER_ICONS.get(tier, "🏢")
    domain = resolve_domain(target)
    print(f"\n   {icon} Tier     : {tier.upper()}")
    print(f"   🏢 Company  : {target}")
    print(f"   🌐 Domain   : {domain}")
    all_c, gh_c, se_c, hu_c = [], [], [], []

    # ── Phase 1: GitHub ──────────────────────────────────────────────
    print(f"\n   📧 Phase 1 — GitHub")
    gh = github_search(target)
    if gh:
        for c in gh: c["tier"] = tier
        gh_c = gh; all_c.extend(gh)
        print(f"      ✅ {len(gh)} contacts")
    else:
        print("      ⚠️  No contacts")

    # ── Phase 2: Serper — collect NAMES & TITLES, strip emails ───────
    print(f"\n   📧 Phase 2 — Serper ({tier} queries)")
    queries   = [q.format(target=target) for q in TIER_QUERIES[tier]]
    num_per_q = TIER_SERPER_NUM[tier]
    raw = []
    for q in queries:
        print(f"      🔎 {q[:65]}...")
        raw.extend(search_google(q, num_per_q))
        time.sleep(0.7)
    snippet_blob = " ".join(r.get("snippet", "") + " " + r.get("title", "") for r in raw)
    found_emails = [e for e in set(extract_emails(snippet_blob))
                    if not any(p in e.lower() for p in
                               ["support@","info@","contact@","help@","sales@","hello@","noreply@","admin@","team@"])]
    print(f"      ✅ {len(found_emails)} person email(s) in snippets")
    if raw:
        ctx = "\n".join(f"Title: {r.get('title','')}\nSnippet: {r.get('snippet','')}" for r in raw[:10])
        prompt = f"""Extract DECISION-MAKER contacts for "{target}" (tier: {tier}).
Search results:
{ctx}
Person emails spotted: {', '.join(found_emails) or 'none'}
Priority for {tier}:
{"- Prefer Founder / Co-founder / CEO" if tier=="startup" else "- Prefer VP / Director / Head-of" if tier=="mid-size" else "- Prefer VP Partnerships / Director Innovation / Chief AI Officer"}
Return JSON array (NAMED individuals only):
[{{"name":"Full Name","title":"CEO","email":"email@domain.com","source":"serper","tier":"{tier}"}}]
If none found: []"""
        try:
            resp = llm.invoke([SystemMessage(content="Extract contacts. JSON only."), HumanMessage(content=prompt)])
            se_c = safe_json_loads(resp.content)
            if isinstance(se_c, list):
                for c in se_c:
                    c["tier"] = tier
                    # ★ KEY CHANGE: strip Serper-provided emails — Hunter will verify/override
                    c["_serper_email"] = c.get("email", "")  # save for fallback
                    c["email"] = ""                           # clear — Hunter gets priority
                    c["source"] = "serper"
                all_c.extend(se_c)
                print(f"      ✅ {len(se_c)} structured contacts from LLM (emails held for Hunter)")
        except Exception as e:
            print(f"      ⚠️ LLM parse: {e}")

    # ── Phase 3: Hunter — ALWAYS runs on ALL named contacts ───────────
    if HUNTER_API_KEY:
        print(f"\n   📧 Phase 3 — Hunter.io (PRIORITY, min_score={HUNTER_MIN_SCORE})")
        for c in all_c:
            name = c.get("name", "").strip()
            if not name or name.lower() in ("team", "bd", "organization"):
                continue
            print(f"      🎯 Hunter lookup: {name} @ {domain}")
            h = hunter_find(name=name, domain=domain, company=target, min_score=HUNTER_MIN_SCORE)
            if h and not h.get("_below_threshold"):
                # Hunter found a verified/scored email — override everything
                c.update(h)
                c["tier"] = tier
                if c not in hu_c:
                    hu_c.append(c)
                print(f"      ✅ Hunter OVERRIDE: {c['email']} [{c.get('hunter_score')}%]")
            elif h and h.get("_below_threshold"):
                state["errors"].append(
                    f"Hunter filtered: {name} @ {domain} score={h['hunter_score']} < {HUNTER_MIN_SCORE}"
                )
                # Restore serper email as fallback since Hunter scored too low
                if not c.get("email") and c.get("_serper_email"):
                    c["email"] = c["_serper_email"]
                    print(f"      ⚠️  Hunter below threshold — restoring Serper email: {c['email']}")
            else:
                # Hunter found nothing — restore serper email as fallback
                if not c.get("email") and c.get("_serper_email"):
                    c["email"] = c["_serper_email"]
                    print(f"      ℹ️  Hunter no result — restoring Serper email: {c['email']}")

        if hu_c:
            print(f"      ✅ {len(hu_c)} contacts enriched/verified via Hunter")
        else:
            print(f"      ℹ️  No Hunter matches above score threshold — Serper emails used as fallback")
    else:
        # No Hunter key — restore all serper emails
        for c in all_c:
            if not c.get("email") and c.get("_serper_email"):
                c["email"] = c["_serper_email"]

    # ── Phase 4: Pattern fallback for still-emailless contacts ────────
    for c in all_c:
        if not c.get("email") or "@" not in c.get("email", ""):
            pats = email_variations(c.get("name", ""), domain)
            if pats:
                c["email"] = pats[0]
                c["source"] = "pattern"
                c["tier"] = tier

    # ── Generic fallback if nobody has an email ────────────────────────
    valid = [c for c in all_c if c.get("email") and "@" in c.get("email", "")]
    if not valid:
        print("   ⚠️  Generic fallback")
        fallback_role = "founder" if tier == "startup" else "director" if tier == "mid-size" else "partnerships"
        all_c = [
            {"name": f"{target} {fallback_role.title()}", "title": fallback_role.title(),
             "email": f"{fallback_role}@{domain}", "source": "generic", "tier": tier},
            {"name": f"{target} BD", "title": "Business Development",
             "email": f"bd@{domain}", "source": "generic", "tier": tier},
        ]

    state["contacts_found"]  = all_c
    state["contact_sources"] = [c.get("source", "unknown") for c in all_c]
    state["github_contacts"] = gh_c
    state["serper_contacts"] = se_c
    state["hunter_contacts"] = hu_c
    state["current_step"]    = "scraper_complete"

    print(f"\n   📊 Total: {len(all_c)} | GH:{len(gh_c)} Serper:{len(se_c)} Hunter:{len(hu_c)}")
    for i, c in enumerate(all_c[:6], 1):
        ok    = "✅" if c.get("email") and "@" in c.get("email", "") else "❌"
        t     = TIER_ICONS.get(c.get("tier", tier), "")
        score = f" [{c['hunter_score']}%]" if c.get("hunter_score") else ""
        print(f"   {i}. {t} {c.get('name')} [{c.get('title')}] {ok} {c.get('email','NO EMAIL')}{score} ({c.get('source')})")
    return state


# ═══════════════════════════════════════════════════════════════════════
# AGENT 2 — ANALYZER  (Hunter always wins)
# ═══════════════════════════════════════════════════════════════════════

SOURCE_RANK = {
    "hunter.io": 0, "serper": 1, "github_member": 2, "github_org": 3,
    "pattern": 4, "hunter.io_pattern": 5, "generic": 6,
}
TITLE_RANK_BY_TIER: Dict[str, List[str]] = {
    "startup":    ["founder","co-founder","ceo","cto","coo","vp","director","head","manager","lead","member"],
    "mid-size":   ["ceo","coo","vp","vice president","director","head","founder","manager","lead","member"],
    "enterprise": ["vp","vice president","director","head","chief","cto","ceo","manager","lead","member"],
}

def _best_contact_rules(valid: List[Dict], tier: str = "startup") -> Dict:
    title_rank = TITLE_RANK_BY_TIER.get(tier, TITLE_RANK_BY_TIER["startup"])
    def ts(t):
        t = (t or "").lower()
        for i, kw in enumerate(title_rank):
            if kw in t: return i
        return len(title_rank)
    def ss(s): return SOURCE_RANK.get((s or "").lower(), 5)
    def hb(c): return -1 if c.get("verified") else 0
    return min(valid, key=lambda c: (ss(c.get("source","")), hb(c), ts(c.get("title",""))))

def _pick_best_hunter(hunter_contacts: List[Dict]) -> Dict:
    def rank(c):
        return (0 if c.get("verified") else 1, -(c.get("hunter_score") or 0))
    return min(hunter_contacts, key=rank)

def analyzer_agent(state: OutreachState) -> OutreachState:
    print("\n" + "=" * 70)
    print("🎯 ANALYZER: Selecting best contact")
    print("=" * 70)
    tier = state.get("company_tier", "startup")
    icon = TIER_ICONS.get(tier, "🏢")
    print(f"   {icon} Tier: {tier.upper()}")
    valid = [c for c in state["contacts_found"] if c.get("email") and "@" in c.get("email", "")]
    if not valid:
        domain = resolve_domain(state["client_company"])
        valid  = [{"name": f"{state['client_company']} Team", "title": "BD",
                   "email": f"bd@{domain}", "source": "emergency", "tier": tier}]
    print(f"\n   {len(valid)} valid contact(s):")
    for i, c in enumerate(valid, 1):
        t     = TIER_ICONS.get(c.get("tier", tier), "")
        score = f" [Hunter:{c['hunter_score']}%]" if c.get("hunter_score") else ""
        print(f"   {i}. {t} {c.get('name')} [{c.get('title')}] <{c.get('email')}>{score} ({c.get('source')})")

    # RULE 1: Hunter wins automatically
    hunter_valid = [c for c in valid if c.get("source") == "hunter.io"]
    if hunter_valid:
        best   = _pick_best_hunter(hunter_valid)
        score  = best.get("hunter_score", "?")
        ver    = "✅ verified" if best.get("verified") else "⚠️ unverified"
        reason = f"Hunter.io auto-selected (score={score}, {ver}). Hunter always takes priority."
        print(f"\n   🏆 Hunter.io AUTO-SELECTED: {best.get('name')} [{score}% {ver}] — skipping LLM")
        print(f"   ✅ Final: {best.get('name')} | {best.get('email')}")
        state["best_contact"] = best; state["selection_reasoning"] = reason
        state["current_step"] = "analyzer_complete"; return state

    # RULE 2: Only one contact
    if len(valid) == 1:
        state["best_contact"] = valid[0]; state["selection_reasoning"] = "Only one contact available"
        print(f"   ✅ Auto-selected (only option): {valid[0].get('name')}")
        state["current_step"] = "analyzer_complete"; return state

    # RULE 3: LLM tiebreaker
    print(f"   🤖 No Hunter contact — LLM picking among {len(valid)} contacts...")
    summary = "\n".join(
        f"  Index {i}: {c.get('name')} | {c.get('title')} | {c.get('email')} | "
        f"{c.get('source')} | hunter_score={c.get('hunter_score','N/A')} | verified={c.get('verified','N/A')}"
        for i, c in enumerate(valid)
    )
    tier_rule = ("STARTUP — strongly prefer Founder / Co-founder / CEO." if tier == "startup"
                 else "MID-SIZE — prefer VP / Director / Head-of." if tier == "mid-size"
                 else "ENTERPRISE — prefer VP Partnerships / Director Innovation / Chief AI Officer.")
    prompt = f"""Pick the BEST contact to cold-email at {state['client_company']}.
Tier: {tier_rule}
Contacts:
{summary}
Source priority (lower = better): serper > github_member > github_org > pattern > generic
Return ONLY: {{"selected_index": <int 0-{len(valid)-1}>, "reasoning": "<one sentence>"}}"""

    best, reason, err = None, "", ""
    for attempt in range(1, 3):
        try:
            r = llm.invoke([SystemMessage(content="JSON-only responder."), HumanMessage(content=prompt)])
            res  = safe_json_loads(r.content)
            idx  = max(0, min(int(res.get("selected_index", 0)), len(valid) - 1))
            best = valid[idx]; reason = res.get("reasoning", "LLM selected")
            print(f"   ✅ LLM picked {idx}: {best.get('name')} — {reason}"); break
        except Exception as e:
            err = str(e); print(f"   ⚠️  Attempt {attempt}: {e}"); time.sleep(1)
    if best is None:
        best = _best_contact_rules(valid, tier); reason = f"Rule-based fallback ({tier} tier)"
        state["errors"].append(f"Analyzer LLM failed ({err}) — rules used")

    print(f"\n   ✅ Final: {best.get('name')} | {best.get('email')}")
    state["best_contact"] = best; state["selection_reasoning"] = reason
    state["current_step"] = "analyzer_complete"; return state


# ═══════════════════════════════════════════════════════════════════════
# AGENT 3 — EMAIL COMPOSER  (V4.7 — Tier-Based Intelligence)
# ═══════════════════════════════════════════════════════════════════════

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
            res = safe_json_loads(r.content)
            subject = res.get("subject", "").strip()
            body    = res.get("body", "").strip()
            if not subject or not body: raise ValueError("Empty subject or body")
            body = body.replace("\\n", "\n").replace("\\t", "\t").replace("\\r", "")
            break
        except Exception as e:
            err = str(e); print(f"   ⚠️  Attempt {attempt}: {e}"); time.sleep(1)

    # Tier-aware fallback templates
    if not subject or not body:
        state["errors"].append(f"Composer failed ({err}) — tier template used")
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


# ═══════════════════════════════════════════════════════════════════════
# HUMAN REVIEW — API-BASED (replaces interactive stdin version)
# ═══════════════════════════════════════════════════════════════════════

def _apply_edit_instruction(subject: str, body: str, instruction: str) -> tuple:
    prompt = f"""Apply the edit instruction to the email below.
Return ONLY JSON with \\n for line breaks.
Subject: {subject}
Body: {body}
Instruction: {instruction}
Return ONLY: {{"subject": "...", "body": "line1\\nline2\\n..."}}"""
    try:
        r = llm.invoke([SystemMessage(content="Precise email editor. JSON only."), HumanMessage(content=prompt)])
        res = safe_json_loads(r.content)
        new_subject = res.get("subject", subject).strip() or subject
        new_body = (res.get("body", body).strip() or body).replace("\\n", "\n")
        return new_subject, new_body
    except Exception as e:
        print(f"  ⚠️  Edit failed ({e}) — keeping original")
        return subject, body

def human_review_agent_api(state: OutreachState) -> OutreachState:
    """
    API-based human review: instead of blocking stdin, set state to
    'awaiting_human_review' so the API caller can supply a decision.
    The graph pauses here; decision is applied by /review/decide endpoint.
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

    # Mark as awaiting — the graph will pause; decision injected via API
    state["human_decision"]    = "pending"
    state["human_review_done"] = False
    state["current_step"]      = "awaiting_human_review"
    return state

def human_review_router(state: OutreachState) -> str:
    decision = state.get("human_decision", "")
    if decision == "send":
        return "sender"
    elif decision == "discard":
        return "discard_after_review"
    else:
        # pending / unknown — route to discard to avoid stuck graph
        return "discard_after_review"

def discard_after_review_agent(state: OutreachState) -> OutreachState:
    print(f"   🗑️  Discarded — {state['client_company']}")
    state["status"] = "discarded"; state["current_step"] = "discarded"; return state


# ═══════════════════════════════════════════════════════════════════════
# AGENT 4 — SENDER
# ═══════════════════════════════════════════════════════════════════════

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
    score_str = (f" [Hunter:{h_score}% {'✅verified' if verified else '⚠️unverified'}]" if h_score else "")
    print(f"   To      : {to_email}{score_str}")
    print(f"   Subject : {subject}")
    print(f"   Body    : {len(body)} chars")
    print(f"   Time    : {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print()
    if not to_email or "@" not in to_email:
        err = f"Invalid or empty recipient email: '{to_email}'"
        print(f"   ❌ {err}")
        state["errors"].append(f"Sender: {err}")
        state["sent_successfully"] = False; state["send_timestamp"] = ""
        state["status"] = "failed"; state["current_step"] = "complete"; return state
    result = send_zoho_email(to_email=to_email, subject=subject, body=body)
    if result["success"]:
        print(f"\n   ✅ EMAIL SENT via Zoho Mail  →  {to_email}")
        state["sent_successfully"] = True; state["send_timestamp"] = datetime.now().isoformat()
        state["status"] = "success"
    else:
        err_msg = result.get("error", "Unknown Zoho error")
        print(f"\n   ❌ SEND FAILED: {err_msg}")
        state["errors"].append(f"Sender/Zoho: {err_msg}")
        state["sent_successfully"] = False; state["send_timestamp"] = ""; state["status"] = "failed"
    state["current_step"] = "complete"; return state


# ═══════════════════════════════════════════════════════════════════════
# RELEVANCY AGENT
# ═══════════════════════════════════════════════════════════════════════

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
        r   = llm.invoke([SystemMessage(content="JSON-only relevancy scorer."), HumanMessage(content=prompt)])
        res = safe_json_loads(r.content)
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
            state["matched_our_project"] = {}; state["relevancy_score"] = score
            state["relevancy_reasoning"] = reason; state["is_relevant"] = False
            print(f"\n   ⛔ NOT RELEVANT ({score}/10)")
    except Exception as e:
        state["errors"].append(f"Relevancy: {e}")
        state["is_relevant"] = False; state["matched_our_project"] = {}
        state["relevancy_score"] = 0; state["relevancy_reasoning"] = f"Error: {e}"
    state["current_step"] = "relevancy_complete"; return state

def relevancy_router(state: OutreachState) -> str:
    return "scraper" if state.get("is_relevant") else "skip"

def skip_agent(state: OutreachState) -> OutreachState:
    print(f"   ⛔ SKIPPING {state['client_company']} — not relevant")
    state["status"] = "skipped"; state["current_step"] = "skipped"
    state["sent_successfully"] = False; state["send_timestamp"] = ""; return state


# ═══════════════════════════════════════════════════════════════════════
# GRAPH
# ═══════════════════════════════════════════════════════════════════════

def create_graph(auto_send: bool = False):
    wf = StateGraph(OutreachState)
    wf.add_node("relevancy", relevancy_agent)
    wf.add_node("skip",      skip_agent)
    wf.add_node("scraper",   scraper_agent)
    wf.add_node("analyzer",  analyzer_agent)
    wf.add_node("composer",  email_composer_agent)
    wf.add_node("sender",    sender_agent)
    wf.set_entry_point("relevancy")
    wf.add_conditional_edges("relevancy", relevancy_router, {"scraper": "scraper", "skip": "skip"})
    wf.add_edge("skip", END)
    wf.add_edge("scraper", "analyzer")
    wf.add_edge("analyzer", "composer")
    if HUMAN_REVIEW_ENABLED and not auto_send:
        wf.add_node("human_review", human_review_agent_api)
        wf.add_node("discard_after_review", discard_after_review_agent)
        wf.add_edge("composer", "human_review")
        wf.add_conditional_edges("human_review", human_review_router,
                                 {"sender": "sender", "discard_after_review": "discard_after_review"})
        wf.add_edge("discard_after_review", END)
    else:
        wf.add_edge("composer", "sender")
    wf.add_edge("sender", END)
    return wf.compile()

def process_client(client_row: Dict, auto_send: bool = False) -> Dict:
    tier = client_row.get("company_tier", "startup")
    icon = TIER_ICONS.get(tier, "")
    print("\n" + "█" * 70)
    print(f"🚀 TARGETING: {client_row['client_company']}  {icon} {tier.upper()}")
    print(f"   Context : {client_row['context_tool_used'][:60]}")
    print(f"   Domain  : {resolve_domain(client_row['client_company'])}")
    print("█" * 70)
    state: OutreachState = {
        "client_company": client_row["client_company"],
        "context_project_builder": client_row["context_project_builder"],
        "context_tool_used": client_row["context_tool_used"],
        "context_industry": client_row["context_industry"],
        "context_use_case": client_row["context_use_case"],
        "company_tier": tier,
        "matched_our_project": {}, "relevancy_score": 0, "relevancy_reasoning": "",
        "is_relevant": False, "contacts_found": [], "contact_sources": [],
        "github_contacts": [], "serper_contacts": [], "hunter_contacts": [],
        "best_contact": {}, "selection_reasoning": "", "email_subject": "", "email_body": "",
        "human_decision": "", "human_review_done": False, "sent_successfully": False,
        "send_timestamp": "", "errors": [], "current_step": "starting", "status": "pending",
    }
    graph = create_graph(auto_send=auto_send)
    try:
        return graph.invoke(state)
    except Exception as e:
        print(f"❌ Graph error: {e}")
        state["status"] = "failed"; state["errors"].append(f"Graph: {e}"); return state


# ═══════════════════════════════════════════════════════════════════════
# LEDGER HELPERS
# ═══════════════════════════════════════════════════════════════════════

_COL_MAP: Dict[str, str] = {
    "Client_Company": "client_company", "Company_Tier": "company_tier",
    "Status": "status", "Relevancy_Score": "relevancy_score",
    "Our_Matched_Project": "our_matched_project", "Relevancy_Reason": "relevancy_reason",
    "Context_Project_Builder": "context_project_builder", "Context_Tool_Used": "context_tool_used",
    "Contact_Name": "contact_name", "Contact_Title": "contact_title",
    "Contact_Email": "contact_email", "Email_Source": "email_source",
    "Email_Subject": "email_subject", "Email_Body": "email_body", "Sent_At": "sent_at",
    "GitHub_Contacts": "github_contacts", "Serper_Contacts": "serper_contacts",
    "Hunter_Contacts": "hunter_contacts", "Processed_At": "processed_at", "Errors": "errors",
}

def result_to_row(r: Dict) -> Dict:
    contact = r.get("best_contact", {})
    source  = contact.get("source", "N/A")
    if contact.get("hunter_score"):
        v = "✅" if contact.get("verified") else "⚠️"
        source = f"{source} [{contact['hunter_score']}%{v}]"
    return {
        "Client_Company":          r["client_company"],
        "Company_Tier":            r.get("company_tier", "startup"),
        "Status":                  r["status"],
        "Relevancy_Score":         r["relevancy_score"],
        "Our_Matched_Project":     r["matched_our_project"].get("name", "N/A"),
        "Relevancy_Reason":        r["relevancy_reasoning"],
        "Context_Project_Builder": r["context_project_builder"],
        "Context_Tool_Used":       r["context_tool_used"][:80],
        "Contact_Name":            contact.get("name",  "N/A"),
        "Contact_Title":           contact.get("title", "N/A"),
        "Contact_Email":           contact.get("email", "N/A"),
        "Email_Source":            source,
        "Email_Subject":           r["email_subject"].replace("\n"," ").replace("\r",""),
        "Email_Body":              r["email_body"].replace("\r",""),
        "Sent_At":                 r["send_timestamp"],
        "GitHub_Contacts":         len(r.get("github_contacts", [])),
        "Serper_Contacts":         len(r.get("serper_contacts", [])),
        "Hunter_Contacts":         len(r.get("hunter_contacts", [])),
        "Processed_At":            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "Errors":                  "; ".join(r["errors"]) if r["errors"] else "None",
    }

def _row_to_db(row: Dict) -> Dict:
    return {_COL_MAP[k]: v for k, v in row.items() if k in _COL_MAP}

def load_ledger(path: str = LEDGER_PATH) -> pd.DataFrame:
    try:
        sb   = get_supabase()
        resp = sb.table(SUPABASE_TABLE).select("*").order("processed_at", desc=False).execute()
        rows = resp.data or []
        if not rows:
            print(f"   🗄️  Supabase [{SUPABASE_TABLE}]: 0 rows")
            return pd.DataFrame(columns=LEDGER_COLUMNS)
        rev_map = {v: k for k, v in _COL_MAP.items()}
        records = [{rev_map.get(k, k): v for k, v in r.items()} for r in rows]
        df = pd.DataFrame(records)
        for col in LEDGER_COLUMNS:
            if col not in df.columns: df[col] = ""
        print(f"   🗄️  Supabase [{SUPABASE_TABLE}]: {len(df)} rows loaded")
        return df[LEDGER_COLUMNS]
    except Exception as e:
        print(f"   ⚠️  Supabase load failed ({e}) — trying CSV backup")
    import csv as _csv
    if not os.path.exists(path):
        print("   📂 No backup — starting fresh")
        return pd.DataFrame(columns=LEDGER_COLUMNS)
    try:
        df = pd.read_csv(path, quoting=_csv.QUOTE_ALL, on_bad_lines="skip")
        for col in LEDGER_COLUMNS:
            if col not in df.columns: df[col] = ""
        print(f"   📂 CSV backup: {path} ({len(df)} rows)")
        return df[LEDGER_COLUMNS]
    except Exception as e2:
        print(f"   ⚠️  CSV backup failed ({e2}) — starting fresh")
        return pd.DataFrame(columns=LEDGER_COLUMNS)

def get_already_processed(ledger_df: pd.DataFrame) -> set:
    col = "Client_Company"
    if ledger_df.empty or col not in ledger_df.columns: return set()
    return set(ledger_df[col].str.strip().str.lower().dropna())

def append_to_ledger(row: Dict, path: str = LEDGER_PATH, first: bool = False):
    db_row = _row_to_db(row); sb_ok = False
    try:
        sb = get_supabase()
        sb.table(SUPABASE_TABLE).upsert(db_row, on_conflict="client_company").execute()
        print(f"   🗄️  Supabase ✅  {row['Client_Company']} → [{row['Status']}]")
        sb_ok = True
    except Exception as e:
        print(f"   ⚠️  Supabase write failed ({e}) — CSV only")
    try:
        import csv
        pd.DataFrame([row])[LEDGER_COLUMNS].to_csv(
            path, mode="a", header=first, index=False,
            quoting=csv.QUOTE_ALL, lineterminator="\n",
        )
        if not sb_ok: print(f"   💾  CSV backup: {path}")
    except Exception as e:
        print(f"   ⚠️  CSV write failed ({e})")


# ═══════════════════════════════════════════════════════════════════════
# CORE ORCHESTRATION (extracted from main() for reuse by API)
# ═══════════════════════════════════════════════════════════════════════

def run_outreach_pipeline(
    df: pd.DataFrame,
    limit: Optional[int] = None,
    delay: int = 3,
    force: bool = False,
    auto_send: bool = False,
    job_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Core pipeline logic — callable both from CLI main() and from FastAPI.
    Returns a summary dict with results.
    """
    global RELEVANCY_THRESHOLD, HUNTER_MIN_SCORE

    if job_id and job_id in _jobs:
        _jobs[job_id]["status"] = "running"

    client_list = build_client_outreach_list(df)
    if not client_list:
        return {"error": "No clients extracted from CSV."}

    ledger_df = load_ledger()
    already   = get_already_processed(ledger_df)
    all_clients = client_list[:limit] if limit else client_list
    new_clients = all_clients if force else [
        c for c in all_clients if c["client_company"].strip().lower() not in already
    ]
    skipped_existing = len(all_clients) - len(new_clients)

    if not new_clients:
        return {
            "message": "All clients already in ledger. Use force=true to reprocess.",
            "total_unique": len(client_list),
            "already_done": skipped_existing,
            "new_to_process": 0,
        }

    prefetch_domains([c["client_company"] for c in new_clients], delay=0.4)

    results, first_write = [], ledger_df.empty
    total = len(new_clients)

    for idx, client_row in enumerate(new_clients, 1):
        tier = client_row.get("company_tier", "startup")
        icon = TIER_ICONS.get(tier, "")
        print(f"\n{'─'*70}")
        print(f"   [{idx}/{total}] {icon} {tier.upper()} → {client_row['client_company']}")
        print(f"{'─'*70}")

        result = process_client(client_row, auto_send=auto_send)
        results.append(result)
        row_data = result_to_row(result)
        append_to_ledger(row_data, path=LEDGER_PATH, first=first_write)
        first_write = False

        done      = len(results)
        emailed   = sum(1 for r in results if r["status"] == "success")
        skipped   = sum(1 for r in results if r["status"] == "skipped")
        discarded = sum(1 for r in results if r["status"] == "discarded")
        failed    = sum(1 for r in results if r["status"] == "failed")
        awaiting  = sum(1 for r in results if r.get("current_step") == "awaiting_human_review")

        if job_id and job_id in _jobs:
            _jobs[job_id]["progress"] = {
                "done": done, "total": total, "sent": emailed,
                "skipped": skipped, "discarded": discarded, "failed": failed,
                "awaiting_review": awaiting,
            }
            # Store results needing review
            if result.get("current_step") == "awaiting_human_review":
                key = result["client_company"].strip().lower()
                _jobs[job_id].setdefault("pending_review", {})[key] = result

        print(f"   📊 [{done}/{total}] ✅{emailed} sent | ⛔{skipped} skipped | "
              f"🗑️{discarded} discarded | ❌{failed} failed | 🕐{awaiting} awaiting review")

        if idx < total:
            time.sleep(delay)

    emailed   = sum(1 for r in results if r["status"] == "success")
    skipped   = sum(1 for r in results if r["status"] == "skipped")
    discarded = sum(1 for r in results if r["status"] == "discarded")
    failed    = sum(1 for r in results if r["status"] == "failed")
    awaiting  = sum(1 for r in results if r.get("current_step") == "awaiting_human_review")

    summary = {
        "total_processed": len(results),
        "sent": emailed,
        "skipped": skipped,
        "discarded": discarded,
        "failed": failed,
        "awaiting_review": awaiting,
        "results": [result_to_row(r) for r in results],
    }

    if job_id and job_id in _jobs:
        _jobs[job_id]["status"]  = "complete"
        _jobs[job_id]["summary"] = summary

    return summary


# ═══════════════════════════════════════════════════════════════════════
# FASTAPI ROUTES
# ═══════════════════════════════════════════════════════════════════════

@app.get("/", tags=["health"])
def root():
    """Health check / system info."""
    return {
        "system": "LangGraph Autonomous Client Outreach System",
        "version": "4.7 — FastAPI Edition",
        "mode": "human_review" if HUMAN_REVIEW_ENABLED else "auto_send",
        "hunter_min_score": HUNTER_MIN_SCORE,
        "relevancy_threshold": RELEVANCY_THRESHOLD,
        "zoho_configured": all([ZOHO_CLIENT_ID, ZOHO_CLIENT_SECRET,
                                ZOHO_REFRESH_TOKEN, ZOHO_FROM_EMAIL, ZOHO_ACCOUNT_ID]),
        "projects": [p["name"] for p in OUR_PROJECTS],
    }


# ─── Upload CSV & run in background ───────────────────────────────────

@app.post("/run", tags=["pipeline"])
async def run_from_csv(
    background_tasks: BackgroundTasks,
    file:      UploadFile = File(...),
    limit:     Optional[int]  = Query(None,  description="Max clients to process"),
    delay:     int            = Query(3,     description="Seconds between clients"),
    threshold: int            = Query(5,     description="Relevancy threshold (0-10)"),
    min_score: int            = Query(70,    description="Hunter min score (0-100)"),
    auto:      bool           = Query(False, description="Skip human review, auto-send"),
    force:     bool           = Query(False, description="Reprocess already-done clients"),
):
    """
    Upload a CSV (same format as FINAL_CLUSTER_MAIN.csv) and start the
    outreach pipeline as a background job.  Returns a job_id to poll.
    """
    global RELEVANCY_THRESHOLD, HUNTER_MIN_SCORE
    RELEVANCY_THRESHOLD = threshold
    HUNTER_MIN_SCORE    = min_score

    contents = await file.read()
    try:
        df = pd.read_csv(io.BytesIO(contents))
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"CSV parse error: {e}")

    import uuid
    job_id = str(uuid.uuid4())
    _jobs[job_id] = {
        "job_id":  job_id,
        "status":  "queued",
        "created": datetime.now().isoformat(),
        "config":  {"limit": limit, "delay": delay, "threshold": threshold,
                    "min_score": min_score, "auto": auto, "force": force},
        "progress": {},
        "summary":  {},
        "pending_review": {},
    }

    def _bg():
        run_outreach_pipeline(
            df=df, limit=limit, delay=delay, force=force,
            auto_send=auto, job_id=job_id,
        )

    background_tasks.add_task(_bg)
    return {"job_id": job_id, "status": "queued", "message": "Pipeline started in background."}


@app.get("/jobs/{job_id}", tags=["pipeline"])
def get_job_status(job_id: str):
    """Poll the status of a background pipeline job."""
    if job_id not in _jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    job = _jobs[job_id]
    return {
        "job_id":   job_id,
        "status":   job["status"],
        "created":  job["created"],
        "config":   job["config"],
        "progress": job.get("progress", {}),
        "pending_review_count": len(job.get("pending_review", {})),
        "summary":  job.get("summary", {}),
    }


@app.get("/jobs/{job_id}/pending-review", tags=["human_review"])
def get_pending_reviews(job_id: str):
    """
    List all clients in this job that are awaiting human review.
    Returns their draft email subject, body, and contact info.
    """
    if job_id not in _jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    pending = _jobs[job_id].get("pending_review", {})
    out = []
    for key, state in pending.items():
        contact = state.get("best_contact", {})
        out.append({
            "client_key":    key,
            "client_company": state["client_company"],
            "company_tier":  state.get("company_tier", "startup"),
            "contact_name":  contact.get("name", ""),
            "contact_title": contact.get("title", ""),
            "contact_email": contact.get("email", ""),
            "email_source":  contact.get("source", ""),
            "hunter_score":  contact.get("hunter_score"),
            "verified":      contact.get("verified", False),
            "email_subject": state.get("email_subject", ""),
            "email_body":    state.get("email_body", ""),
            "relevancy_score": state.get("relevancy_score", 0),
            "matched_project": state.get("matched_our_project", {}).get("name", ""),
        })
    return {"job_id": job_id, "pending_count": len(out), "items": out}


@app.post("/jobs/{job_id}/decide", tags=["human_review"])
def submit_human_decision(job_id: str, req: HumanDecisionRequest):
    """
    Submit a human review decision for a pending client email.

    decision: "send" | "discard" | "edit"

    For "edit": provide either:
      - new_subject + new_body  (direct override), OR
      - edit_instruction         (LLM applies the instruction)

    For "send": email is immediately dispatched via Zoho.
    For "discard": client is marked discarded and skipped.
    """
    if job_id not in _jobs:
        raise HTTPException(status_code=404, detail="Job not found")

    pending = _jobs[job_id].get("pending_review", {})
    key     = req.client_key.strip().lower()
    if key not in pending:
        raise HTTPException(status_code=404, detail=f"No pending review for client_key='{key}'")

    state = pending[key]

    if req.decision == "discard":
        state["human_decision"] = "discard"
        state["status"]         = "discarded"
        state["current_step"]   = "discarded"
        row = result_to_row(state)
        append_to_ledger(row, path=LEDGER_PATH, first=False)
        del pending[key]
        return {"message": f"Discarded: {state['client_company']}", "status": "discarded"}

    elif req.decision == "edit":
        if req.new_subject or req.new_body:
            if req.new_subject: state["email_subject"] = req.new_subject
            if req.new_body:    state["email_body"]    = req.new_body
        elif req.edit_instruction:
            s, b = _apply_edit_instruction(
                state["email_subject"], state["email_body"], req.edit_instruction
            )
            state["email_subject"] = s
            state["email_body"]    = b
        else:
            raise HTTPException(status_code=400,
                                detail="For 'edit' provide new_subject/new_body or edit_instruction")
        contact = state.get("best_contact", {})
        return {
            "message":       "Email updated. Call /decide again with decision='send' to send.",
            "email_subject": state["email_subject"],
            "email_body":    state["email_body"],
            "contact_email": contact.get("email", ""),
        }

    elif req.decision == "send":
        state["human_decision"]    = "send"
        state["human_review_done"] = True
        # Directly invoke sender
        updated_state = sender_agent(state)
        row = result_to_row(updated_state)
        append_to_ledger(row, path=LEDGER_PATH, first=False)
        del pending[key]
        return {
            "message":        f"Email sent to {updated_state['best_contact'].get('email', '')}",
            "status":         updated_state["status"],
            "sent_at":        updated_state.get("send_timestamp", ""),
            "errors":         updated_state.get("errors", []),
        }

    else:
        raise HTTPException(status_code=400, detail="decision must be 'send', 'discard', or 'edit'")


# ─── Single client (synchronous, returns immediately) ─────────────────

@app.post("/process-client", tags=["pipeline"])
def process_single_client(req: SingleClientRequest, auto: bool = Query(False)):
    """
    Process a single client synchronously and return the full result.
    If human review is enabled and auto=False, the email will stop at
    'awaiting_human_review' and you'll need to use /review/decide.
    """
    client_row = req.model_dump()
    result = process_client(client_row, auto_send=auto)

    if result.get("current_step") == "awaiting_human_review":
        key = result["client_company"].strip().lower()
        # Store in a synthetic job for later review
        import uuid
        job_id = f"single-{uuid.uuid4()}"
        _jobs[job_id] = {
            "job_id":   job_id,
            "status":   "awaiting_review",
            "created":  datetime.now().isoformat(),
            "config":   {},
            "progress": {},
            "summary":  {},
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
    append_to_ledger(row, path=LEDGER_PATH, first=False)
    return {"status": result["status"], "result": row, "errors": result.get("errors", [])}


# ─── Email utilities ───────────────────────────────────────────────────

@app.post("/email/edit", tags=["email"])
def edit_email(req: EmailEditRequest):
    """Apply an LLM edit instruction to an email draft."""
    new_subject, new_body = _apply_edit_instruction(req.subject, req.body, req.instruction)
    return {"subject": new_subject, "body": new_body}


@app.post("/email/send", tags=["email"])
def send_email_direct(to_email: str, subject: str, body: str):
    """Send an email directly via Zoho (bypasses the full pipeline)."""
    result = send_zoho_email(to_email=to_email, subject=subject, body=body)
    if not result["success"]:
        raise HTTPException(status_code=500, detail=result.get("error", "Send failed"))
    return {"success": True, "to": to_email, "subject": subject}


# ─── Ledger ────────────────────────────────────────────────────────────

@app.get("/ledger", tags=["ledger"])
def get_ledger(
    status: Optional[str] = Query(None, description="Filter by status: success/skipped/failed/discarded"),
    tier:   Optional[str] = Query(None, description="Filter by tier: startup/mid-size/enterprise"),
    limit:  int           = Query(100,  description="Max rows to return"),
):
    """Return the outreach ledger (Supabase or CSV backup)."""
    df = load_ledger()
    if df.empty:
        return {"total": 0, "rows": []}
    if status:
        df = df[df["Status"].str.lower() == status.lower()]
    if tier:
        df = df[df["Company_Tier"].str.lower() == tier.lower()]
    df = df.tail(limit)
    return {"total": len(df), "rows": df.to_dict(orient="records")}


@app.get("/ledger/export", tags=["ledger"])
def export_ledger_csv():
    """Download the ledger as a CSV file."""
    df = load_ledger()
    stream = io.StringIO()
    df.to_csv(stream, index=False)
    stream.seek(0)
    return StreamingResponse(
        iter([stream.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=outreach_ledger.csv"},
    )


# ─── Domain & project info ─────────────────────────────────────────────

@app.get("/resolve-domain", tags=["utilities"])
def api_resolve_domain(company: str = Query(..., description="Company name")):
    """Resolve a company name to its website domain via Serper."""
    domain = resolve_domain(company)
    return {"company": company, "domain": domain}


@app.get("/projects", tags=["utilities"])
def list_projects():
    """List our available projects used for relevancy matching."""
    return {"projects": OUR_PROJECTS}


@app.get("/jobs", tags=["pipeline"])
def list_jobs():
    """List all jobs (active, complete, queued)."""
    return {
        "total": len(_jobs),
        "jobs": [
            {
                "job_id":  jid,
                "status":  j["status"],
                "created": j["created"],
                "pending_review_count": len(j.get("pending_review", {})),
            }
            for jid, j in _jobs.items()
        ],
    }


# ═══════════════════════════════════════════════════════════════════════
# CLI ENTRY POINT (preserved from original)
# ═══════════════════════════════════════════════════════════════════════

def main(csv_path=None, limit=None, delay=3, force=False, auto_send=False):
    global RELEVANCY_THRESHOLD, HUNTER_MIN_SCORE

    print("\n" + "=" * 70)
    print("🤖 OUTREACH SYSTEM V4.7  —  Zoho Mail Edition")
    print(f"   Mode            : {'👤 Human review' if HUMAN_REVIEW_ENABLED else '🚀 Auto-send'}")
    print(f"   Hunter min_score: {HUNTER_MIN_SCORE}%")
    print(f"   Domain resolver : 🌐 Serper live lookup (dynamic)")
    print(f"   Email sender    : 📧 Zoho Mail API")
    print(f"   Zoho from       : {ZOHO_FROM_EMAIL or '⚠️  NOT SET'}")
    print(f"   Zoho region     : {ZOHO_REGION}")
    print(f"   Force reprocess : {'✅ YES' if force else '❌ NO'}")
    print(f"   Contact priority: 🏆 Hunter.io → Serper → GitHub (hard rule)")
    print(f"   Email style     : 🎨 Tier-based tone (Startup / Mid-size / Enterprise)")
    print("=" * 70)

    zoho_missing = [n for n, v in [
        ("ZOHO_CLIENT_ID", ZOHO_CLIENT_ID), ("ZOHO_CLIENT_SECRET", ZOHO_CLIENT_SECRET),
        ("ZOHO_REFRESH_TOKEN", ZOHO_REFRESH_TOKEN), ("ZOHO_FROM_EMAIL", ZOHO_FROM_EMAIL),
        ("ZOHO_ACCOUNT_ID", ZOHO_ACCOUNT_ID),
    ] if not v]
    if zoho_missing:
        print(f"\n⚠️  WARNING — Missing Zoho env vars: {', '.join(zoho_missing)}")
        print("   Add these to your .env file or emails will fail at send step.\n")

    print("\n📋 OUR PROJECTS:")
    for i, p in enumerate(OUR_PROJECTS, 1): print(f"   {i}. {p['name']}")

    csv_path = csv_path or "data/FINAL_CLUSTER_MAIN.csv"
    try:
        df = pd.read_csv(csv_path)
        print(f"\n✅ CSV: {csv_path} ({len(df)} rows)")
    except Exception as e:
        print(f"❌ CSV error: {e}"); return

    summary = run_outreach_pipeline(
        df=df, limit=limit, delay=delay, force=force, auto_send=auto_send
    )

    final = load_ledger()
    print("\n" + "=" * 70)
    print("📊 COMPLETE")
    print(f"   ✅ Sent     : {summary.get('sent', 0)}")
    print(f"   ⛔ Skipped  : {summary.get('skipped', 0)}  (not relevant)")
    print(f"   🗑️  Discarded: {summary.get('discarded', 0)}")
    print(f"   ❌ Failed   : {summary.get('failed', 0)}")
    print(f"   🗄️  Supabase : {len(final)} total rows")

    cols = [c for c in ["Client_Company","Company_Tier","Status","Relevancy_Score",
                         "Our_Matched_Project","Contact_Email"] if c in final.columns]
    n = summary.get("total_processed", 0)
    if not final.empty and n:
        print("\n" + final.tail(n)[cols].to_string(index=False))
    print("\n🎉 Done!")


# ═══════════════════════════════════════════════════════════════════════
if __name__ == "__main__":
    import uvicorn

    # ── CLI flags ──────────────────────────────────────────────────────
    run_api  = "--api"    in sys.argv
    run_cli  = "--cli"    in sys.argv
    csv_path = None
    limit    = None
    delay    = 3
    force    = False
    auto_s   = False
    host     = "0.0.0.0"
    port     = 8000

    args = sys.argv[1:]
    for i, a in enumerate(args):
        if   a == "--all":                              limit = None
        elif a == "--limit"     and i+1 < len(args):   limit = int(args[i+1])
        elif a == "--csv"       and i+1 < len(args):   csv_path = args[i+1]
        elif a == "--delay"     and i+1 < len(args):   delay = int(args[i+1])
        elif a == "--threshold" and i+1 < len(args):   RELEVANCY_THRESHOLD = int(args[i+1])
        elif a == "--min-score" and i+1 < len(args):   HUNTER_MIN_SCORE = int(args[i+1])
        elif a == "--auto":    auto_s = True; HUMAN_REVIEW_ENABLED = False
        elif a == "--review":  HUMAN_REVIEW_ENABLED = True
        elif a == "--force":   force = True
        elif a == "--host"     and i+1 < len(args):   host = args[i+1]
        elif a == "--port"     and i+1 < len(args):   port = int(args[i+1])

    print(f"\n⚙️  Config: limit={limit or 'ALL'} | delay={delay}s | "
          f"rel={RELEVANCY_THRESHOLD}/10 | hunter_min={HUNTER_MIN_SCORE}% | "
          f"review={'ON 👤' if HUMAN_REVIEW_ENABLED else 'OFF 🚀'} | "
          f"force={'ON ⚡' if force else 'OFF'}")

    if run_cli:
        # ── Original CLI mode ──────────────────────────────────────────
        main(csv_path=csv_path, limit=limit, delay=delay,
             force=force, auto_send=auto_s)
    else:
        # ── FastAPI server mode (default) ──────────────────────────────
        print(f"\n🚀 Starting FastAPI server on {host}:{port}")
        print(f"   Docs: http://{host}:{port}/docs")
        print(f"   Use --cli flag to run in original CLI mode instead\n")
        uvicorn.run(app, host=host, port=port)