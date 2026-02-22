"""
core/zoho_mailer.py
════════════════════
Zoho Mail OAuth2 token refresh and email sending via Zoho Mail API.
"""

import json
from typing import Dict, Any

import requests

from config.settings import (
    ZOHO_CLIENT_ID, ZOHO_CLIENT_SECRET, ZOHO_REFRESH_TOKEN,
    ZOHO_REGION, ZOHO_FROM_EMAIL, ZOHO_ACCOUNT_ID,
)


def get_zoho_access_token() -> str:
    """Refresh and return a Zoho OAuth2 access token."""
    url = f"https://accounts.zoho.{ZOHO_REGION}/oauth/v2/token"
    print(f"      🔑 Fetching Zoho access token  [{ZOHO_REGION}]...")
    response = requests.post(url, data={
        "refresh_token": ZOHO_REFRESH_TOKEN,
        "client_id":     ZOHO_CLIENT_ID,
        "client_secret": ZOHO_CLIENT_SECRET,
        "grant_type":    "refresh_token",
    }, timeout=15)
    data = response.json()
    if "access_token" not in data:
        raise Exception(f"Zoho token error — response: {data}")
    print("      ✅ Zoho access token obtained")
    return data["access_token"]


def send_zoho_email(to_email: str, subject: str, body: str) -> Dict[str, Any]:
    """
    Send an HTML email via Zoho Mail API.
    Converts plain-text body (paragraph-separated by \\n\\n) to clean HTML.
    """
    missing = [n for n, v in [
        ("ZOHO_CLIENT_ID",     ZOHO_CLIENT_ID),
        ("ZOHO_CLIENT_SECRET", ZOHO_CLIENT_SECRET),
        ("ZOHO_REFRESH_TOKEN", ZOHO_REFRESH_TOKEN),
        ("ZOHO_FROM_EMAIL",    ZOHO_FROM_EMAIL),
        ("ZOHO_ACCOUNT_ID",    ZOHO_ACCOUNT_ID),
    ] if not v]
    if missing:
        return {
            "success": False, "status_code": 0, "response": {},
            "error": f"Missing Zoho env vars: {', '.join(missing)}",
        }

    try:
        access_token = get_zoho_access_token()
    except Exception as e:
        return {"success": False, "status_code": 0, "response": {}, "error": str(e)}

    url     = f"https://mail.zoho.{ZOHO_REGION}/api/accounts/{ZOHO_ACCOUNT_ID}/messages"
    headers = {
        "Authorization": f"Zoho-oauthtoken {access_token}",
        "Content-Type":  "application/json",
    }

    # Convert plain-text body → clean HTML (paragraphs with breathing room)
    paragraphs = body.split("\n\n")
    html_parts = []
    for para in paragraphs:
        lines     = para.strip().split("\n")
        html_line = "<br>".join(lines)
        html_parts.append(f"<p style='margin:0 0 16px 0;'>{html_line}</p>")
    html_body = (
        "<div style='font-family:Arial,sans-serif;font-size:14px;"
        "line-height:1.7;color:#222;max-width:560px;'>"
        + "".join(html_parts) + "</div>"
    )

    payload = {
        "fromAddress": ZOHO_FROM_EMAIL,
        "toAddress":   to_email,
        "subject":     subject,
        "content":     html_body,
        "mailFormat":  "html",
    }

    print(f"      📤 Calling Zoho Mail API...")
    print(f"         From    : {ZOHO_FROM_EMAIL}")
    print(f"         To      : {to_email}")
    print(f"         Subject : {subject[:60]}")

    try:
        response  = requests.post(url, headers=headers, data=json.dumps(payload), timeout=20)
        resp_data = response.json()
        success   = response.status_code in (200, 201)
        if success:
            print(f"      ✅ Zoho: Email sent!  (HTTP {response.status_code})")
        else:
            print(f"      ❌ Zoho: Failed  (HTTP {response.status_code})")
            print(f"         Response: {resp_data}")
        return {
            "success":     success,
            "status_code": response.status_code,
            "response":    resp_data,
            "error":       "" if success else str(resp_data),
        }
    except requests.exceptions.Timeout:
        err = "Zoho API request timed out (>20 s)"
        print(f"      ❌ {err}")
        return {"success": False, "status_code": 0, "response": {}, "error": err}
    except Exception as e:
        err = f"Zoho request exception: {e}"
        print(f"      ❌ {err}")
        return {"success": False, "status_code": 0, "response": {}, "error": err}
