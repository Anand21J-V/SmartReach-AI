"""
core/preprocessor.py
════════════════════
CSV ingestion, tier classification, and client outreach list builder.
"""

import re
from typing import List, Dict

import pandas as pd

from config.settings import (
    OUR_PROJECTS, TIER_ORDER, TIER_ICONS,
    _ENTERPRISE_HINTS, _MID_HINTS,
)


def score_relevancy_fast(project_name: str, industry: str, use_case: str) -> int:
    """Quick keyword-based relevancy score — used for pre-filtering before LLM call."""
    text = f"{project_name} {industry} {use_case}".lower()
    return max(sum(1 for kw in p["keywords"] if kw in text) for p in OUR_PROJECTS)


def classify_tier(company_name: str, context_text: str = "") -> str:
    """Classify a company into startup / mid-size / enterprise based on name + context hints."""
    text = f"{company_name} {context_text}".lower()
    if any(h in text for h in _ENTERPRISE_HINTS): return "enterprise"
    if any(h in text for h in _MID_HINTS):        return "mid-size"
    return "startup"


def extract_client_list(client_str: str, limit: int = 10) -> List[str]:
    """Parse a CSV 'Client' cell into a list of individual company names."""
    if not client_str or pd.isna(client_str):
        return []
    raw = str(client_str)
    skip_patterns = [
        "open source", "github stars", "community", "researchers", "developers",
        "students", "users", "enterprises", "n/a", "none", "—", "-",
        "knowledge workers", "daily active", "professionals", "million",
        "ai builders", "ai startups", "consumers worldwide", "data teams",
        "energy sector", "fortune 500", "manufacturing", "pharmaceutical",
        "podcasters", "research institutions", "smart building", "tiktok content",
    ]
    if any(p in raw.lower() for p in skip_patterns):
        return []
    parts = re.split(r"[,;/|&\n]+", raw)
    clients = []
    for p in parts:
        p = p.strip().strip('"\'').strip()
        p = re.sub(r"\(.*?\)", "", p).strip()
        if 2 <= len(p) <= 60:
            clients.append(p)
        if len(clients) >= limit:
            break
    return clients


def build_client_outreach_list(df: pd.DataFrame) -> List[Dict]:
    """
    Parse the full CSV DataFrame into a deduplicated, tier-sorted list of
    client dicts ready for the outreach pipeline.
    """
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
        if score == 0:
            continue
        relevant_rows += 1

        clients = extract_client_list(client_str, limit=10)
        for client in clients:
            total_clients += 1
            key  = client.strip().lower()
            tier = classify_tier(client, f"{industry} {use_case}")

            if key not in client_map:
                client_map[key] = {
                    "client_company":          client,
                    "context_project_builder": builder,
                    "context_tool_used":       proj_name[:120],
                    "context_industry":        industry,
                    "context_use_case":        use_case,
                    "keyword_score":           score,
                    "company_tier":            tier,
                }
            else:
                deduped += 1
                existing_tier = client_map[key].get("company_tier", "enterprise")
                if score > client_map[key]["keyword_score"] or (
                    score == client_map[key]["keyword_score"]
                    and TIER_ORDER.get(tier, 2) < TIER_ORDER.get(existing_tier, 2)
                ):
                    client_map[key].update({
                        "context_project_builder": builder,
                        "context_tool_used":       proj_name[:120],
                        "context_industry":        industry,
                        "context_use_case":        use_case,
                        "keyword_score":           score,
                        "company_tier":            tier,
                    })

    result = sorted(
        client_map.values(),
        key=lambda c: TIER_ORDER.get(c.get("company_tier", "enterprise"), 2),
    )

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
