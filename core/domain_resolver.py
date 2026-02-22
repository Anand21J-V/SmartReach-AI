"""
core/domain_resolver.py
════════════════════════
Dynamic company → domain resolution via Serper search.
Includes in-memory cache and batch prefetch helper.
"""

import re
import json
import time
from typing import Dict, List, Optional

import requests

from config.settings import SERPER_API_KEY

# ── In-memory cache ───────────────────────────────────────────────────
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
    """
    Resolve a company name to its official domain via Serper search.
    Falls back to a naive <cleanedname>.com guess if lookup fails.
    """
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
                sitelinks = (
                    data.get("sitelinks", [])
                    or data.get("knowledgeGraph", {}).get("sitelinks", [])
                )
                for sl in sitelinks:
                    link = sl.get("link") or sl.get("sitelink", "")
                    if link:
                        d = _extract_domain_from_url(link)
                        if d and not _is_noise_domain(d):
                            domain = d
                            break
                if not domain:
                    for result in data.get("organic", [])[:5]:
                        d = _extract_domain_from_url(result.get("link", ""))
                        if d and not _is_noise_domain(d):
                            domain = d
                            break
        except Exception as e:
            print(f"      ⚠️  Domain lookup failed for '{company_name}': {e}")

    if not domain:
        domain = re.sub(r"[^a-z0-9]", "", key) + ".com"
        print(f"      ⚠️  Domain fallback for '{company_name}' → {domain}")

    _DOMAIN_CACHE[key] = domain
    return domain


def prefetch_domains(company_names: List[str], delay: float = 0.4) -> Dict[str, str]:
    """
    Pre-resolve a batch of company names to their domains before the
    main pipeline loop starts — avoids repeated lookups per-client.
    """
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

    fallbacks = sum(
        1 for d in results.values()
        if d.endswith(".com") and d.replace(".com", "").isalpha()
    )
    print(f"\n   ✅ Resolved : {len(results)} companies")
    print(f"   ⚠️  Fallbacks: {fallbacks} (naive .com guess)")
    print("─" * 65)
    return results
