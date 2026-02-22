"""
core/ledger.py
══════════════
Ledger helpers: load from Supabase/CSV, append rows, result → row mapping.
"""

import os
import csv
import json
from datetime import datetime
from typing import Dict, Any, Set

import pandas as pd

from config.settings import (
    SUPABASE_TABLE, LEDGER_PATH, LEDGER_COLUMNS,
)
from core.database import get_supabase


# ── Column mapping: CSV column → Supabase column ─────────────────────
_COL_MAP: Dict[str, str] = {
    "Client_Company":          "client_company",
    "Company_Tier":            "company_tier",
    "Status":                  "status",
    "Relevancy_Score":         "relevancy_score",
    "Our_Matched_Project":     "our_matched_project",
    "Relevancy_Reason":        "relevancy_reason",
    "Context_Project_Builder": "context_project_builder",
    "Context_Tool_Used":       "context_tool_used",
    "Contact_Name":            "contact_name",
    "Contact_Title":           "contact_title",
    "Contact_Email":           "contact_email",
    "Email_Source":            "email_source",
    "Email_Subject":           "email_subject",
    "Email_Body":              "email_body",
    "Sent_At":                 "sent_at",
    "GitHub_Contacts":         "github_contacts",
    "Serper_Contacts":         "serper_contacts",
    "Hunter_Contacts":         "hunter_contacts",
    "Processed_At":            "processed_at",
    "Errors":                  "errors",
}


def result_to_row(r: Dict) -> Dict:
    """Convert a pipeline result dict into a ledger-ready flat row."""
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
        "Email_Subject":           r["email_subject"].replace("\n", " ").replace("\r", ""),
        "Email_Body":              r["email_body"].replace("\r", ""),
        "Sent_At":                 r["send_timestamp"],
        "GitHub_Contacts":         len(r.get("github_contacts", [])),
        "Serper_Contacts":         len(r.get("serper_contacts", [])),
        "Hunter_Contacts":         len(r.get("hunter_contacts", [])),
        "Processed_At":            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "Errors":                  "; ".join(r["errors"]) if r["errors"] else "None",
    }


def _row_to_db(row: Dict) -> Dict:
    """Map CSV-column-named dict → Supabase column-named dict."""
    return {_COL_MAP[k]: v for k, v in row.items() if k in _COL_MAP}


def load_ledger(path: str = LEDGER_PATH) -> pd.DataFrame:
    """Load the outreach ledger from Supabase (primary) or CSV (fallback)."""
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
            if col not in df.columns:
                df[col] = ""
        print(f"   🗄️  Supabase [{SUPABASE_TABLE}]: {len(df)} rows loaded")
        return df[LEDGER_COLUMNS]
    except Exception as e:
        print(f"   ⚠️  Supabase load failed ({e}) — trying CSV backup")

    if not os.path.exists(path):
        print("   📂 No backup — starting fresh")
        return pd.DataFrame(columns=LEDGER_COLUMNS)
    try:
        df = pd.read_csv(path, quoting=csv.QUOTE_ALL, on_bad_lines="skip")
        for col in LEDGER_COLUMNS:
            if col not in df.columns:
                df[col] = ""
        print(f"   📂 CSV backup: {path} ({len(df)} rows)")
        return df[LEDGER_COLUMNS]
    except Exception as e2:
        print(f"   ⚠️  CSV backup failed ({e2}) — starting fresh")
        return pd.DataFrame(columns=LEDGER_COLUMNS)


def get_already_processed(ledger_df: pd.DataFrame) -> Set[str]:
    """Return a set of already-processed company names (lowercased)."""
    col = "Client_Company"
    if ledger_df.empty or col not in ledger_df.columns:
        return set()
    return set(ledger_df[col].str.strip().str.lower().dropna())


def append_to_ledger(row: Dict, path: str = LEDGER_PATH, first: bool = False):
    """Write a result row to Supabase (primary) and CSV (backup)."""
    db_row = _row_to_db(row)
    sb_ok  = False
    try:
        sb = get_supabase()
        sb.table(SUPABASE_TABLE).upsert(db_row, on_conflict="client_company").execute()
        print(f"   🗄️  Supabase ✅  {row['Client_Company']} → [{row['Status']}]")
        sb_ok = True
    except Exception as e:
        print(f"   ⚠️  Supabase write failed ({e}) — CSV only")
    try:
        pd.DataFrame([row])[LEDGER_COLUMNS].to_csv(
            path, mode="a", header=first, index=False,
            quoting=csv.QUOTE_ALL, lineterminator="\n",
        )
        if not sb_ok:
            print(f"   💾  CSV backup: {path}")
    except Exception as e:
        print(f"   ⚠️  CSV write failed ({e})")
