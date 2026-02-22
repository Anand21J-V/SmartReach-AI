"""
agents/scraper_agent.py
════════════════════════
Agent 1 — Contact Scraper.

Priority order (hard rule):
  1. Hunter.io   — always attempted first on every named contact
  2. Serper/LLM  — names & titles scraped; emails cleared so Hunter can override
  3. GitHub      — org emails and public member emails
  4. Pattern     — guessed from name + domain
  5. Generic     — last-resort fallback (founder@/bd@/partnerships@)
"""

import time
import json
from typing import Dict, List, Optional

import requests

from config.settings import (
    HUNTER_API_KEY, SERPER_API_KEY,
    TIER_QUERIES, TIER_SERPER_NUM, TIER_ICONS, HUNTER_MIN_SCORE,
)
from core.state import OutreachState
from core.domain_resolver import resolve_domain
from core.utils import extract_emails, email_variations, safe_json_loads
from core.llm import llm
from agents.hunter_client import hunter_find
from langchain_core.messages import HumanMessage, SystemMessage


# ── GitHub helpers ────────────────────────────────────────────────────

def _github_search(company: str) -> List[Dict]:
    """Search GitHub for an org and return public member contacts."""
    contacts = []
    headers  = {"Accept": "application/vnd.github.v3+json", "User-Agent": "Mozilla/5.0"}
    try:
        r = requests.get(
            "https://api.github.com/search/users",
            params={"q": f"{company} type:org", "per_page": 3},
            headers=headers, timeout=10,
        )
        if r.status_code == 200 and r.json().get("items"):
            org   = r.json()["items"][0]["login"]
            org_r = requests.get(
                f"https://api.github.com/orgs/{org}", headers=headers, timeout=10
            )
            if org_r.status_code == 200 and org_r.json().get("email"):
                contacts.append({
                    "name":   f"{company} Team",
                    "title":  "Organization",
                    "email":  org_r.json()["email"],
                    "source": "github_org",
                })
            mem_r = requests.get(
                f"https://api.github.com/orgs/{org}/public_members",
                headers=headers, params={"per_page": 5}, timeout=10,
            )
            if mem_r.status_code == 200:
                for m in mem_r.json()[:3]:
                    ur = requests.get(
                        f"https://api.github.com/users/{m['login']}",
                        headers=headers, timeout=10,
                    )
                    if ur.status_code == 200:
                        ud  = ur.json()
                        if ud.get("email"):
                            bio = (ud.get("bio") or "").lower()
                            t   = (
                                "CEO/Founder" if any(w in bio for w in ["ceo", "founder"])
                                else "CTO" if "cto" in bio
                                else "Member"
                            )
                            contacts.append({
                                "name":   ud.get("name", m["login"]),
                                "title":  t,
                                "email":  ud["email"],
                                "source": "github_member",
                            })
                    time.sleep(0.3)
        time.sleep(0.5)
    except Exception as e:
        print(f"      ❌ GitHub: {e}")
    return contacts


def _search_google(query: str, num: int = 10) -> List[Dict]:
    """Run a Serper search and return organic results."""
    if not SERPER_API_KEY:
        return []
    try:
        r = requests.post(
            "https://google.serper.dev/search",
            headers={"X-API-KEY": SERPER_API_KEY, "Content-Type": "application/json"},
            data=json.dumps({"q": query, "num": num}),
            timeout=10,
        )
        if r.status_code == 200:
            return r.json().get("organic", [])
    except Exception as e:
        print(f"      ❌ Serper: {e}")
    return []


# ── Main Agent ────────────────────────────────────────────────────────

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

    all_c: List[Dict] = []
    gh_c:  List[Dict] = []
    se_c:  List[Dict] = []
    hu_c:  List[Dict] = []

    # ── Phase 1: GitHub ───────────────────────────────────────────────
    print(f"\n   📧 Phase 1 — GitHub")
    gh = _github_search(target)
    if gh:
        for c in gh:
            c["tier"] = tier
        gh_c = gh
        all_c.extend(gh)
        print(f"      ✅ {len(gh)} contacts")
    else:
        print("      ⚠️  No contacts")

    # ── Phase 2: Serper — names & titles only, emails cleared ─────────
    print(f"\n   📧 Phase 2 — Serper ({tier} queries)")
    queries   = [q.format(target=target) for q in TIER_QUERIES[tier]]
    num_per_q = TIER_SERPER_NUM[tier]
    raw: List[Dict] = []
    for q in queries:
        print(f"      🔎 {q[:65]}...")
        raw.extend(_search_google(q, num_per_q))
        time.sleep(0.7)

    snippet_blob = " ".join(
        r.get("snippet", "") + " " + r.get("title", "") for r in raw
    )
    found_emails = [
        e for e in set(extract_emails(snippet_blob))
        if not any(p in e.lower() for p in [
            "support@", "info@", "contact@", "help@",
            "sales@", "hello@", "noreply@", "admin@", "team@",
        ])
    ]
    print(f"      ✅ {len(found_emails)} person email(s) in snippets")

    if raw:
        ctx    = "\n".join(
            f"Title: {r.get('title','')}\nSnippet: {r.get('snippet','')}"
            for r in raw[:10]
        )
        priority_hint = (
            "- Prefer Founder / Co-founder / CEO" if tier == "startup"
            else "- Prefer VP / Director / Head-of" if tier == "mid-size"
            else "- Prefer VP Partnerships / Director Innovation / Chief AI Officer"
        )
        prompt = f"""Extract DECISION-MAKER contacts for "{target}" (tier: {tier}).
Search results:
{ctx}
Person emails spotted: {', '.join(found_emails) or 'none'}
Priority for {tier}:
{priority_hint}
Return JSON array (NAMED individuals only):
[{{"name":"Full Name","title":"CEO","email":"email@domain.com","source":"serper","tier":"{tier}"}}]
If none found: []"""
        try:
            resp = llm.invoke([
                SystemMessage(content="Extract contacts. JSON only."),
                HumanMessage(content=prompt),
            ])
            se_c = safe_json_loads(resp.content)
            if isinstance(se_c, list):
                for c in se_c:
                    c["tier"]          = tier
                    c["_serper_email"] = c.get("email", "")   # save for fallback
                    c["email"]         = ""                    # cleared — Hunter gets priority
                    c["source"]        = "serper"
                all_c.extend(se_c)
                print(f"      ✅ {len(se_c)} structured contacts from LLM "
                      f"(emails held for Hunter)")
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
            h = hunter_find(
                name=name, domain=domain, company=target, min_score=HUNTER_MIN_SCORE
            )

            if h and not h.get("_below_threshold"):
                # Hunter wins — override whatever email source had
                c.update(h)
                c["tier"] = tier
                if c not in hu_c:
                    hu_c.append(c)
                print(f"      ✅ Hunter OVERRIDE: {c['email']} "
                      f"[{c.get('hunter_score')}%]")

            elif h and h.get("_below_threshold"):
                state["errors"].append(
                    f"Hunter filtered: {name} @ {domain} "
                    f"score={h['hunter_score']} < {HUNTER_MIN_SCORE}"
                )
                # Restore Serper email as fallback (score too low but better than nothing)
                if not c.get("email") and c.get("_serper_email"):
                    c["email"] = c["_serper_email"]
                    print(f"      ⚠️  Hunter below threshold — "
                          f"restoring Serper email: {c['email']}")
            else:
                # Hunter found nothing — restore Serper email as fallback
                if not c.get("email") and c.get("_serper_email"):
                    c["email"] = c["_serper_email"]
                    print(f"      ℹ️  Hunter no result — "
                          f"restoring Serper email: {c['email']}")

        if hu_c:
            print(f"      ✅ {len(hu_c)} contacts enriched/verified via Hunter")
        else:
            print(f"      ℹ️  No Hunter matches above threshold — "
                  f"Serper emails used as fallback")
    else:
        # No Hunter key — restore all Serper emails
        for c in all_c:
            if not c.get("email") and c.get("_serper_email"):
                c["email"] = c["_serper_email"]

    # ── Phase 4: Pattern fallback for still-emailless contacts ────────
    for c in all_c:
        if not c.get("email") or "@" not in c.get("email", ""):
            pats = email_variations(c.get("name", ""), domain)
            if pats:
                c["email"]  = pats[0]
                c["source"] = "pattern"
                c["tier"]   = tier

    # ── Phase 5: Generic last-resort fallback ─────────────────────────
    valid = [c for c in all_c if c.get("email") and "@" in c.get("email", "")]
    if not valid:
        print("   ⚠️  Generic fallback")
        fallback_role = (
            "founder"      if tier == "startup"
            else "director" if tier == "mid-size"
            else "partnerships"
        )
        all_c = [
            {
                "name":   f"{target} {fallback_role.title()}",
                "title":  fallback_role.title(),
                "email":  f"{fallback_role}@{domain}",
                "source": "generic",
                "tier":   tier,
            },
            {
                "name":   f"{target} BD",
                "title":  "Business Development",
                "email":  f"bd@{domain}",
                "source": "generic",
                "tier":   tier,
            },
        ]

    # ── Commit to state ───────────────────────────────────────────────
    state["contacts_found"]  = all_c
    state["contact_sources"] = [c.get("source", "unknown") for c in all_c]
    state["github_contacts"] = gh_c
    state["serper_contacts"] = se_c
    state["hunter_contacts"] = hu_c
    state["current_step"]    = "scraper_complete"

    print(f"\n   📊 Total: {len(all_c)} | GH:{len(gh_c)} "
          f"Serper:{len(se_c)} Hunter:{len(hu_c)}")
    for i, c in enumerate(all_c[:6], 1):
        ok    = "✅" if c.get("email") and "@" in c.get("email", "") else "❌"
        t     = TIER_ICONS.get(c.get("tier", tier), "")
        score = f" [{c['hunter_score']}%]" if c.get("hunter_score") else ""
        print(f"   {i}. {t} {c.get('name')} [{c.get('title')}] "
              f"{ok} {c.get('email','NO EMAIL')}{score} ({c.get('source')})")
    return state
