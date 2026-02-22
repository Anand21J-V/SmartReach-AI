"""
agents/hunter_client.py
════════════════════════
Hunter.io email-finder API wrapper.
Handles first+last name, full-name, and company fallback strategies.
"""

from typing import Dict, Any, Optional

import requests

from config.settings import HUNTER_API_KEY, HUNTER_MIN_SCORE


def _hunter_api_call(
    domain: Optional[str] = None,
    company: Optional[str] = None,
    first_name: Optional[str] = None,
    last_name: Optional[str] = None,
    full_name: Optional[str] = None,
    max_duration: int = 10,
) -> Optional[Dict]:
    """Low-level Hunter.io /v2/email-finder API call."""
    if not HUNTER_API_KEY:
        return None
    params: Dict[str, Any] = {"api_key": HUNTER_API_KEY, "max_duration": max_duration}
    if domain:
        params["domain"] = domain
    elif company:
        params["company"] = company
    else:
        return None
    if first_name and last_name:
        params["first_name"] = first_name
        params["last_name"]  = last_name
    elif full_name:
        params["full_name"] = full_name
    else:
        return None
    try:
        r = requests.get("https://api.hunter.io/v2/email-finder", params=params, timeout=12)
        if r.status_code != 200:
            err    = r.json().get("errors", [{}])
            detail = err[0].get("details", str(r.status_code)) if err else str(r.status_code)
            print(f"      ⚠️  Hunter API error: {detail}")
            return None
        return r.json()
    except Exception as e:
        print(f"      ❌ Hunter request failed: {e}")
        return None


def hunter_find(
    name: str,
    domain: str,
    company: Optional[str] = None,
    min_score: int = HUNTER_MIN_SCORE,
) -> Optional[Dict]:
    """
    Try to find and verify a person's email via Hunter.io.

    Strategy (in order):
      1. first + last name against domain
      2. full name against domain
      3. full name against company name (fallback)

    Returns:
      - Full enrichment dict if score >= min_score
      - {"_below_threshold": True, ...} if found but score too low
      - None if not found at all
    """
    if not HUNTER_API_KEY or not name.strip():
        return None

    parts  = name.strip().split()
    first  = parts[0]  if len(parts) >= 1 else None
    last   = parts[-1] if len(parts) >= 2 else None
    full   = name.strip()
    result = None

    # Strategy 1: first + last
    if first and last and first != last:
        raw = _hunter_api_call(domain=domain, first_name=first, last_name=last)
        if raw and raw.get("data", {}).get("email"):
            result = raw["data"]

    # Strategy 2: full name against domain
    if not result:
        raw = _hunter_api_call(domain=domain, full_name=full)
        if raw and raw.get("data", {}).get("email"):
            result = raw["data"]

    # Strategy 3: full name against company
    if not result and company:
        raw = _hunter_api_call(company=company, full_name=full)
        if raw and raw.get("data", {}).get("email"):
            result = raw["data"]

    if not result:
        return None

    score = result.get("score") or 0
    if score < min_score:
        print(f"      ⚠️  Hunter found {result.get('email')} but score {score} "
              f"< threshold {min_score} — filtered")
        return {
            "_below_threshold": True,
            "email":        result.get("email"),
            "hunter_score": score,
            "threshold":    min_score,
        }

    verification = (
        result.get("verification", {}).get("status")
        or result.get("verification", {}).get("result")
        or "unknown"
    )
    verified = verification in ("deliverable", "valid")
    conf     = "🟢 HIGH" if score >= 90 else "🟡 MED" if score >= 70 else "🔴 LOW"
    print(f"      ✅ Hunter: {result['email']} | score={score} {conf} | "
          f"pos={result.get('position', '?')} | verify={verification}")

    return {
        "email":                result["email"],
        "source":               "hunter.io",
        "hunter_score":         score,
        "hunter_position":      result.get("position", ""),
        "hunter_verification":  verification,
        "verified":             verified,
    }
