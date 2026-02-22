"""
config/settings.py
══════════════════
All environment variables, global constants, and shared configuration.
"""

import os
from typing import List, Dict
from dotenv import load_dotenv

load_dotenv()

# ── API Keys ──────────────────────────────────────────────────────────
GROQ_API_KEY   = os.getenv("GROQ_API_KEY")
SERPER_API_KEY = os.getenv("SERPER_API_KEY")
HUNTER_API_KEY = os.getenv("HUNTER_API_KEY")

# ── Supabase ──────────────────────────────────────────────────────────
SUPABASE_URL   = os.getenv("SUPABASE_URL")
SUPABASE_KEY   = os.getenv("SUPABASE_KEY")
SUPABASE_TABLE = os.getenv("SUPABASE_TABLE", "outreach_ledger")

# ── Zoho Mail ─────────────────────────────────────────────────────────
ZOHO_CLIENT_ID     = os.getenv("ZOHO_CLIENT_ID")
ZOHO_CLIENT_SECRET = os.getenv("ZOHO_CLIENT_SECRET")
ZOHO_REFRESH_TOKEN = os.getenv("ZOHO_REFRESH_TOKEN")
ZOHO_REGION        = os.getenv("ZOHO_REGION", "com")
ZOHO_FROM_EMAIL    = os.getenv("ZOHO_FROM_EMAIL")
ZOHO_ACCOUNT_ID    = os.getenv("ZOHO_ACCOUNT_ID")

# ── Pipeline Flags ────────────────────────────────────────────────────
HUMAN_REVIEW_ENABLED: bool = True
HUNTER_MIN_SCORE:     int  = 70
RELEVANCY_THRESHOLD:  int  = 5

# ── Our Projects ──────────────────────────────────────────────────────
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

# ── Ledger ────────────────────────────────────────────────────────────
LEDGER_PATH    = "outreach_ledger_backup.csv"
LEDGER_COLUMNS = [
    "Client_Company", "Company_Tier", "Status", "Relevancy_Score", "Our_Matched_Project",
    "Relevancy_Reason", "Context_Project_Builder", "Context_Tool_Used",
    "Contact_Name", "Contact_Title", "Contact_Email", "Email_Source",
    "Email_Subject", "Email_Body", "Sent_At",
    "GitHub_Contacts", "Serper_Contacts", "Hunter_Contacts",
    "Processed_At", "Errors",
]

# ── Tier Config ───────────────────────────────────────────────────────
TIER_ORDER: Dict[str, int] = {"startup": 0, "mid-size": 1, "enterprise": 2}
TIER_ICONS: Dict[str, str] = {"startup": "🌱", "mid-size": "🏢", "enterprise": "🏦"}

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

# ── Email Framework ───────────────────────────────────────────────────
TIER_EMAIL_FRAMEWORK: Dict[str, Dict[str, str]] = {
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

# ── Source / Title Ranking ────────────────────────────────────────────
SOURCE_RANK: Dict[str, int] = {
    "hunter.io": 0, "serper": 1, "github_member": 2, "github_org": 3,
    "pattern": 4, "hunter.io_pattern": 5, "generic": 6,
}

TITLE_RANK_BY_TIER: Dict[str, List[str]] = {
    "startup":    ["founder","co-founder","ceo","cto","coo","vp","director","head","manager","lead","member"],
    "mid-size":   ["ceo","coo","vp","vice president","director","head","founder","manager","lead","member"],
    "enterprise": ["vp","vice president","director","head","chief","cto","ceo","manager","lead","member"],
}
