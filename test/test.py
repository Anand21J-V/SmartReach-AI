# """
# ═══════════════════════════════════════════════════════════════════════
# TEST HARNESS — OUTREACH SYSTEM V4.2
# ═══════════════════════════════════════════════════════════════════════

# Mirrors the CLIENT-first architecture of app.py V4.2.
# Each test entry is a client_row dict (same shape as what
# build_client_outreach_list() produces) — so process_client() just works.

# Run:
#   python test.py                       # default: ecommerce
#   python test.py edtech
#   python test.py travel
#   python test.py irrelevant
#   python test.py openai
#   python test.py --all                 # run all test companies
#   python test.py ecommerce --dry-run   # skip ledger write
#   python test.py ecommerce --force     # re-run even if in ledger
#   python test.py --ledger              # show ledger status and exit
#   python test.py ecommerce --auto      # override: skip human review
#   python test.py ecommerce --review    # override: force human review

# Available keys: ecommerce | edtech | travel | irrelevant | openai
# ═══════════════════════════════════════════════════════════════════════
# """

# import os
# import sys
# import time
# import pandas as pd
# from dotenv import load_dotenv
# import app as _app
# from app import (
#     process_client,
#     OUR_PROJECTS,
#     RELEVANCY_THRESHOLD,
#     LEDGER_PATH,
#     LEDGER_COLUMNS,
#     TIER_ICONS,
#     SUPABASE_TABLE,
#     load_ledger,
#     get_already_processed,
#     append_to_ledger,
#     result_to_row,
# )

# load_dotenv()


# # ═══════════════════════════════════════════════════════════════════════
# # TEST CLIENT ROWS
# # Shape matches what build_client_outreach_list() returns:
# #   client_company, context_project_builder, context_tool_used,
# #   context_industry, context_use_case, keyword_score
# # ═══════════════════════════════════════════════════════════════════════

# TEST_CLIENTS: dict = {

#     # ── Should MATCH: Vision Similarity Search ─────────────────────────
#     "ecommerce": {
#         "client_company":          "Meesho",
#         "context_project_builder": "explosion / spaCy",
#         "context_tool_used":       "Social commerce platform enabling small businesses to sell "
#                                    "products via WhatsApp and Instagram. Catalogue management, "
#                                    "product discovery, and visual search for fashion & home décor.",
#         "context_industry":        "E-Commerce / Social Commerce",
#         "context_use_case":        "Product Discovery, Visual Search, Fashion Retail",
#         "keyword_score":           5,
#         "company_tier":            "startup",       # Series B/C Indian startup
#     },

#     # ── Should MATCH: YouTube Summarizer & RAG ─────────────────────────
#     "edtech": {
#         "client_company":          "Unacademy",
#         "context_project_builder": "Hugging Face",
#         "context_tool_used":       "Online learning platform with live classes, recorded lectures, "
#                                    "and mock tests. Educators upload video content for JEE, UPSC, "
#                                    "CAT prep. NLP-based content search and summarization.",
#         "context_industry":        "EdTech / Online Education",
#         "context_use_case":        "Video Learning, Content Summarization, Q&A",
#         "keyword_score":           6,
#         "company_tier":            "mid-size",      # established edtech unicorn
#     },

#     # ── Should MATCH: Travel Vehicles Scraper ──────────────────────────
#     "travel": {
#         "client_company":          "ixigo",
#         "context_project_builder": "Scrapy / Playwright",
#         "context_tool_used":       "AI-powered travel platform for booking trains, flights, and "
#                                    "buses. Real-time PNR status, price prediction, and multi-modal "
#                                    "trip planning. Heavy scraping of IRCTC and airline portals.",
#         "context_industry":        "Travel / OTA",
#         "context_use_case":        "Travel Aggregation, Price Comparison, Transport Booking",
#         "keyword_score":           7,
#         "company_tier":            "mid-size",      # listed OTA
#     },

#     # ── Should be SKIPPED: below relevancy threshold ───────────────────
#     "irrelevant": {
#         "client_company":          "Zomato",
#         "context_project_builder": "Mapbox",
#         "context_tool_used":       "Food delivery and restaurant discovery platform with hyperlocal "
#                                    "logistics, live order tracking, GPS routing, and loyalty programs.",
#         "context_industry":        "Food Tech / Hyperlocal Delivery",
#         "context_use_case":        "Food Delivery, Restaurant Tech, Hyperlocal Logistics",
#         "keyword_score":           1,
#         "company_tier":            "enterprise",    # large public company
#     },

#     # ── General AI platform (moderate / mixed match) ───────────────────
#     "openai": {
#         "client_company":          "Stripe",
#         "context_project_builder": "OpenAI",
#         "context_tool_used":       "ChatGPT & GPT-4o — multimodal AI for reasoning, coding, "
#                                    "content generation, image understanding. Powers enterprise "
#                                    "automation, customer support, analytics, and developer tools.",
#         "context_industry":        "General AI / ML Platform",
#         "context_use_case":        "Multimodal AI, Natural Language Processing, Automation",
#         "keyword_score":           4,
#         "company_tier":            "enterprise",    # large fintech
#     },
# }


# # ═══════════════════════════════════════════════════════════════════════
# # ENVIRONMENT VALIDATOR
# # ═══════════════════════════════════════════════════════════════════════

# def validate_environment() -> bool:
#     print("\n🔍 Validating Environment...")
#     checks = {
#         "GROQ_API_KEY":   "required",
#         "SERPER_API_KEY": "required",
#         "HUNTER_API_KEY": "optional",
#     }
#     notes = {
#         "GROQ_API_KEY":   "LLM calls will fail",
#         "SERPER_API_KEY": "Google search disabled",
#         "HUNTER_API_KEY": "Email verification disabled (OK)",
#     }
#     all_good = True
#     for var, level in checks.items():
#         value = os.getenv(var)
#         if value:
#             masked = value[:6] + "..." + value[-4:]
#             print(f"   ✅ {var:<20} {masked}")
#         else:
#             icon = "❌" if level == "required" else "⚠️ "
#             print(f"   {icon} {var:<20} NOT SET  ({notes[var]})")
#             if level == "required":
#                 all_good = False

#     if all_good:
#         print("\n   ✅ Environment OK — ready to run!")
#     else:
#         print("\n   ❌ Missing required keys. Please check your .env file.")
#     return all_good


# # ═══════════════════════════════════════════════════════════════════════
# # LEDGER STATUS
# # ═══════════════════════════════════════════════════════════════════════

# def print_ledger_status():
#     print("\n📒 LEDGER STATUS  (Supabase)")
#     print("─" * 60)
#     ledger_df = load_ledger()

#     if ledger_df.empty:
#         print("   Supabase table is empty — no companies processed yet.")
#         return

#     already = get_already_processed(ledger_df)
#     print(f"   Table    : {SUPABASE_TABLE}")
#     print(f"   Total    : {len(ledger_df)} rows")

#     if "Status" in ledger_df.columns:
#         counts = ledger_df["Status"].value_counts()
#         icons  = {
#             "success":   "✅",
#             "skipped":   "⛔",
#             "discarded": "🗑️ ",
#             "failed":    "❌",
#         }
#         for status, count in counts.items():
#             icon = icons.get(status, "❓")
#             print(f"   {icon} {status:<12}: {count}")

#     print(f"\n   Companies in ledger:")
#     for name in sorted(already):
#         row = ledger_df[
#             ledger_df["Client_Company"].str.strip().str.lower() == name
#         ]
#         if not row.empty:
#             r         = row.iloc[0]
#             status    = r.get("Status", "?")
#             tier      = r.get("Company_Tier", "?")
#             tier_icon = {"startup": "🌱", "mid-size": "🏢", "enterprise": "🏦"}.get(tier, "")
#             status_icon = {"success": "✅", "skipped": "⛔", "discarded": "🗑️",
#                            "failed": "❌"}.get(status, "❓")
#             print(f"     {status_icon} {tier_icon} {name}  [{tier}]")
#         else:
#             print(f"     ❓ {name}")


# # ═══════════════════════════════════════════════════════════════════════
# # DISPLAY HELPERS
# # ═══════════════════════════════════════════════════════════════════════

# def print_our_projects():
#     print("\n📋 OUR PROJECT LIST (what we're selling):")
#     print("─" * 60)
#     for i, p in enumerate(OUR_PROJECTS, 1):
#         print(f"   {i}. {p['name']}")
#         print(f"      {p['description'][:90]}...")
#     print(f"\n   Relevancy Threshold : {RELEVANCY_THRESHOLD}/10")
#     print(f"   Ledger File         : {LEDGER_PATH}  (append-only)")


# def print_result(result: dict):
#     print("\n" + "=" * 70)
#     print("📊 RESULT SUMMARY")
#     print("=" * 70)

#     status = result.get("status", "unknown")
#     icons  = {"success": "✅", "skipped": "⛔", "discarded": "🗑️ ",
#               "failed": "❌", "pending": "⏳"}
#     icon   = icons.get(status, "❓")

#     print(f"\n{icon} Status          : {status.upper()}")
#     tier      = result.get("company_tier", "startup")
#     tier_icon = {"startup": "🌱", "mid-size": "🏢", "enterprise": "🏦"}.get(tier, "")
#     print(f"   Tier            : {tier_icon} {tier}")
#     print(f"   Relevancy Score : {result.get('relevancy_score', 0)}/10")
#     matched = result.get("matched_our_project", {})
#     print(f"   Matched Project : {matched.get('name', 'None')}")
#     print(f"   Reason          : {result.get('relevancy_reasoning', 'N/A')}")

#     if status == "skipped":
#         print("\n   ⛔ Skipped — relevancy score below threshold.")
#         print("   💡 No scraping or email generation happened. API calls saved!")
#         return

#     if status == "discarded":
#         print("\n   🗑️  Discarded by human reviewer — email was not sent.")
#         print(f"   📧 Draft subject was: {result.get('email_subject', 'N/A')}")
#         return

#     contact = result.get("best_contact", {})
#     print(f"\n👤 Contact Selected:")
#     print(f"   Name   : {contact.get('name',  'N/A')}")
#     print(f"   Title  : {contact.get('title', 'N/A')}")
#     print(f"   Email  : {contact.get('email', 'N/A')}")
#     print(f"   Source : {contact.get('source','N/A')}")

#     print(f"\n📬 Email Subject:")
#     print(f"   {result.get('email_subject','N/A')}")

#     print(f"\n📝 Email Body:")
#     print("   " + "─" * 66)
#     for line in result.get("email_body", "").split("\n"):
#         print(f"   {line}")
#     print("   " + "─" * 66)

#     # Contact source breakdown
#     gh = len(result.get("github_contacts", []))
#     se = len(result.get("serper_contacts", []))
#     hu = len(result.get("hunter_contacts", []))
#     if gh + se + hu > 0:
#         print(f"\n📡 Contacts found  : GH={gh} | Serper={se} | Hunter={hu}")

#     # Human review outcome
#     decision = result.get("human_decision", "")
#     if decision:
#         icons_d = {"send": "✅ Approved", "discard": "🗑️  Discarded", "edited": "✏️  Edited then sent"}
#         print(f"\n👤 Human Decision  : {icons_d.get(decision, decision)}")

#     if result.get("errors"):
#         print(f"\n⚠️  Errors:")
#         for err in result["errors"]:
#             print(f"   • {err}")


# # ═══════════════════════════════════════════════════════════════════════
# # CORE RUNNER
# # ═══════════════════════════════════════════════════════════════════════

# def run_test(
#     key: str,
#     save_to_ledger: bool = True,
#     force: bool = False,
# ) -> dict | None:
#     """
#     Run a single test company through the full V4.2 pipeline.

#     Parameters
#     ----------
#     key            : one of TEST_CLIENTS keys
#     save_to_ledger : write result to Supabase + CSV backup
#     force          : re-run even if already in ledger
#     """
#     print("\n" + "=" * 70)
#     print(f"🧪 TEST V4.2 — client key: '{key}'")
#     print("=" * 70)

#     if key not in TEST_CLIENTS:
#         print(f"❌ Unknown key '{key}'.")
#         print(f"   Available: {list(TEST_CLIENTS.keys())}")
#         return None

#     client_row   = TEST_CLIENTS[key]
#     company_name = client_row["client_company"]

#     # ── Ledger dedup check (reads from Supabase) ──────────────────────
#     ledger_df = load_ledger()
#     already   = get_already_processed(ledger_df)

#     if company_name.strip().lower() in already and not force:
#         print(f"\n   ⏭️  '{company_name}' is already in the ledger — skipping.")
#         print(f"   💡 To re-run: python test.py {key} --force")

#         existing = ledger_df[
#             ledger_df["Client_Company"].str.strip().str.lower() == company_name.strip().lower()
#         ]
#         if not existing.empty:
#             row = existing.iloc[0]
#             print(f"\n   🗄️  Existing Supabase entry:")
#             print(f"      Status   : {row.get('Status', 'N/A')}")
#             print(f"      Email    : {row.get('Contact_Email', 'N/A')}")
#             print(f"      Subject  : {row.get('Email_Subject', 'N/A')}")
#             print(f"      Saved At : {row.get('Processed_At', 'N/A')}")
#         return None

#     # ── Show what we're testing ───────────────────────────────────────
#     print(f"\n🏢 Client Company : {company_name}")
#     print(f"🔧 Uses/context   : {client_row['context_tool_used'][:90]}...")
#     print(f"🏭 Industry       : {client_row['context_industry']}")
#     print(f"🎯 Use Case       : {client_row['context_use_case']}")
#     print(f"📦 Via builder    : {client_row['context_project_builder']}")

#     # ── Run the pipeline ──────────────────────────────────────────────
#     result = process_client(client_row)
#     print_result(result)

#     # ── Save to Supabase + CSV backup ─────────────────────────────────
#     if save_to_ledger:
#         ledger_df      = load_ledger()
#         is_first_write = ledger_df.empty
#         row_data       = result_to_row(result)
#         append_to_ledger(row_data, first=is_first_write)
#     else:
#         print(f"\n   ℹ️  Dry-run — result NOT saved to ledger")

#     print("\n" + "=" * 70)
#     print("✅ Test complete!")
#     print("=" * 70)
#     return result


# def run_all_tests(save_to_ledger: bool = True, delay: int = 5):
#     """Run every test company in sequence."""
#     print("\n" + "█" * 70)
#     print("🧪 RUNNING ALL TEST COMPANIES")
#     print("█" * 70)

#     results = {}
#     keys    = list(TEST_CLIENTS.keys())

#     for i, key in enumerate(keys, 1):
#         print(f"\n{'─'*70}")
#         print(f"   [{i}/{len(keys)}] → {key.upper()} ({TEST_CLIENTS[key]['client_company']})")
#         print(f"{'─'*70}")

#         result = run_test(key, save_to_ledger=save_to_ledger, force=False)
#         results[key] = result

#         if i < len(keys):
#             print(f"\n   ⏱️  Waiting {delay}s before next company...")
#             time.sleep(delay)

#     # ── Overall summary ───────────────────────────────────────────────
#     print("\n" + "=" * 70)
#     print("📊 ALL-TESTS SUMMARY")
#     print("=" * 70)
#     for key, result in results.items():
#         if result is None:
#             print(f"   ⏭️  {key:<12} → already in ledger (skipped)")
#             continue
#         status    = result.get("status", "unknown")
#         score     = result.get("relevancy_score", 0)
#         proj      = result.get("matched_our_project", {}).get("name", "None")[:40]
#         tier      = result.get("company_tier", "startup")
#         icons     = {"success": "✅", "skipped": "⛔", "discarded": "🗑️ ", "failed": "❌"}
#         tier_icons= {"startup": "🌱", "mid-size": "🏢", "enterprise": "🏦"}
#         icon      = icons.get(status, "❓")
#         ticon     = tier_icons.get(tier, "")
#         print(f"   {icon} {ticon} {key:<12} → {status:<10} | {score}/10 | {proj}")

#     return results


# # ═══════════════════════════════════════════════════════════════════════
# # ENTRY POINT
# # ═══════════════════════════════════════════════════════════════════════

# if __name__ == "__main__":
#     print("=" * 70)
#     print("🚀 OUTREACH SYSTEM V4.2 — TEST HARNESS")
#     print("=" * 70)

#     # ── Parse args ────────────────────────────────────────────────────
#     args        = sys.argv[1:]
#     force       = "--force"   in args
#     dry_run     = "--dry-run" in args
#     ledger_only = "--ledger"  in args
#     run_all     = "--all"     in args
#     auto_mode   = "--auto"    in args   # override: skip human review
#     review_mode = "--review"  in args   # override: force human review
#     args_clean  = [a for a in args if not a.startswith("--")]
#     key         = args_clean[0] if args_clean else "ecommerce"

#     # ── Apply review switch override ──────────────────────────────────
#     if auto_mode:
#         _app.HUMAN_REVIEW_ENABLED = False
#         print("   ⚙️  Mode override: 🚀 AUTO-SEND (--auto)")
#     elif review_mode:
#         _app.HUMAN_REVIEW_ENABLED = True
#         print("   ⚙️  Mode override: 👤 HUMAN REVIEW (--review)")
#     else:
#         mode_label = "👤 Human review" if _app.HUMAN_REVIEW_ENABLED else "🚀 Auto-send"
#         print(f"   ⚙️  Email mode (from app.py): {mode_label}")

#     # ── Always print our project list + ledger status ─────────────────
#     print_our_projects()
#     print_ledger_status()

#     if ledger_only:
#         sys.exit(0)

#     # ── Validate environment ──────────────────────────────────────────
#     if not validate_environment():
#         print("\n❌ Cannot proceed. Please set required API keys in .env")
#         sys.exit(1)

#     print(f"\n💡 Available keys  : {list(TEST_CLIENTS.keys())}")

#     # ── Handle --force: remove company from Supabase so it re-runs ───
#     if force and not run_all:
#         company_name = TEST_CLIENTS.get(key, {}).get("client_company", "")
#         if company_name:
#             try:
#                 from app import get_supabase, SUPABASE_TABLE
#                 sb = get_supabase()
#                 sb.table(SUPABASE_TABLE).delete().eq(
#                     "client_company", company_name
#                 ).execute()
#                 print(f"\n   ⚠️  --force: removed '{company_name}' from Supabase for re-run")
#             except Exception as e:
#                 print(f"\n   ⚠️  --force: could not remove from Supabase ({e})")

#     # ── Run ───────────────────────────────────────────────────────────
#     if run_all:
#         review_label = "👤 Human review" if _app.HUMAN_REVIEW_ENABLED else "🚀 Auto-send"
#         print(f"\n   Mode     : ALL companies")
#         print(f"   Email    : {review_label}")
#         print(f"   Dry-run  : {'Yes' if dry_run else 'No'}\n")
#         run_all_tests(save_to_ledger=not dry_run)
#     else:
#         review_label = "👤 Human review" if _app.HUMAN_REVIEW_ENABLED else "🚀 Auto-send"
#         print(f"\n   Running  : '{key}'  ({TEST_CLIENTS.get(key, {}).get('client_company', '?')})")
#         print(f"   Email    : {review_label}")
#         print(f"   Dry-run  : {'Yes' if dry_run else 'No'}")
#         print(f"   Force    : {'Yes' if force else 'No'}\n")
#         run_test(key, save_to_ledger=not dry_run, force=force)
























"""
═══════════════════════════════════════════════════════════════════════
test_hunter_csv.py  —  Hunter.io test using REAL companies from
                        FINAL_CLUSTER_MAIN.csv → Client column
═══════════════════════════════════════════════════════════════════════

What this does:
  1. Reads FINAL_CLUSTER_MAIN.csv and extracts real company names
     from the Client column (filters out community/open-source noise)
  2. Groups them by industry (matching the CSV clusters)
  3. Runs Hunter.io email-finder against each company using
     known-good decision-maker names per company
  4. Applies score threshold (default 70) — same logic as app.py
  5. Prints a structured report + saves results to hunter_test_results.csv

Run:
    python test_hunter_csv.py
    python test_hunter_csv.py --limit 10        # test first 10 companies
    python test_hunter_csv.py --min-score 50    # lower threshold
    python test_hunter_csv.py --industry health # filter by industry keyword
═══════════════════════════════════════════════════════════════════════
"""

import os
import re
import sys
import time
import requests
import pandas as pd
from typing import Optional, Dict, Any, List
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

# ── Config ────────────────────────────────────────────────────────────
HUNTER_API_KEY   = os.getenv("HUNTER_API_KEY")
CSV_PATH         = os.getenv("CSV_PATH", "data/FINAL_CLUSTER_MAIN.csv")
MIN_SCORE        = 70      # same default as app.py
DELAY_BETWEEN    = 1.5     # seconds between API calls (avoid rate limit)
OUTPUT_CSV       = "hunter_test_results.csv"

# ── Real domain map (built from CSV companies) ────────────────────────
# Every company that appears in the Client column and has a known domain
DOMAIN_MAP: Dict[str, str] = {
    "liveperson":           "liveperson.com",
    "bbc":                  "bbc.co.uk",
    "uber":                 "uber.com",
    "accolade":             "accolade.com",
    "salesforce":           "salesforce.com",
    "microsoft":            "microsoft.com",
    "github":               "github.com",
    "spotify":              "spotify.com",
    "the new york times":   "nytimes.com",
    "walmart":              "walmart.com",
    "virgin media":         "virginmedia.com",
    "tesla":                "tesla.com",
    "diagram":              "diagram.com",
    "hearst":               "hearst.com",
    "morgan stanley":       "morganstanley.com",
    "nhs":                  "nhs.uk",
    "pepsico":              "pepsico.com",
    "google":               "google.com",
    "blue ridge bank":      "blueridgebank.com",
    "united airlines":      "united.com",
    "accenture":            "accenture.com",
    "capital one":          "capitalone.com",
    "ebay":                 "ebay.com",
    "photoroom":            "photoroom.com",
    "openai":               "openai.com",
    "nvidia":               "nvidia.com",
    "cox communications":   "cox.com",
    "confluent":            "confluent.io",
    "tripadvisor":          "tripadvisor.com",
    "gong":                 "gong.io",
    "shopify":              "shopify.com",
    "toyota":               "toyota.com",
    "amazon":               "amazon.com",
    "yale new haven health":"ynhh.org",
    "humana":               "humana.com",
    "roche":                "roche.com",
    "gsk":                  "gsk.com",
    "stanford health":      "stanfordhealthcare.org",
    "astrazeneca":          "astrazeneca.com",
    "takeda":               "takeda.com",
    "merck":                "merck.com",
    "mount sinai":          "mountsinai.org",
    "zoom":                 "zoom.us",
    "adobe":                "adobe.com",
    "lyft":                 "lyft.com",
    "doordash":             "doordash.com",
    "raytheon":             "raytheon.com",
    "unilever":             "unilever.com",
    "bloomberg":            "bloomberg.com",
    "foxconn":              "foxconn.com",
    "sysco":                "sysco.com",
    "shell":                "shell.com",
    "deloitte":             "deloitte.com",
    "cisco":                "cisco.com",
    "oracle":               "oracle.com",
    "plaid":                "plaid.com",
    "broadcom":             "broadcom.com",
    "equinix":              "equinix.com",
    "cohere":               "cohere.com",
    "airbus":               "airbus.com",
    "jasper":               "jasper.ai",
    "ogilvy":               "ogilvy.com",
    "npr":                  "npr.org",
    "ibm":                  "ibm.com",
    "canva":                "canva.com",
    "highmark health":      "highmarkhealth.org",
    "xerox":                "xerox.com",
    "chipotle":             "chipotle.com",
    "maersk":               "maersk.com",
    "mclaren racing":       "mclaren.com",
    "usaa":                 "usaa.com",
    "bp":                   "bp.com",
    "ge":                   "ge.com",
    "mckinsey":             "mckinsey.com",
    "discover":             "discover.com",
    "kiewit":               "kiewit.com",
    "macfarlanes":          "macfarlanes.com",
    "bridgewater associates":"bwater.com",
    "bsh home appliances":  "bsh-group.com",
    "cross river bank":     "crossriver.com",
    "con edison":           "coned.com",
}

# ── Well-known decision makers per company (for Hunter lookup) ────────
# These are real public figures — used as test targets for Hunter
# Format: company_key → [(full_name, title), ...]
KNOWN_CONTACTS: Dict[str, List[tuple]] = {
    "uber":               [("Dara Khosrowshahi",    "CEO"),
                           ("Nikki Krishnamurthy",  "Chief People Officer")],
    "salesforce":         [("Marc Benioff",         "CEO"),
                           ("Brian Millham",        "President & COO")],
    "microsoft":          [("Satya Nadella",        "CEO"),
                           ("Amy Hood",             "CFO")],
    "spotify":            [("Daniel Ek",            "CEO"),
                           ("Dawn Ostroff",         "Chief Content Officer")],
    "walmart":            [("Doug McMillon",        "CEO"),
                           ("John Furner",          "President Walmart US")],
    "tesla":              [("Elon Musk",            "CEO"),
                           ("Vaibhav Taneja",       "CFO")],
    "github":             [("Thomas Dohmke",        "CEO"),
                           ("Shelley McKinley",     "Chief Legal Officer")],
    "google":             [("Sundar Pichai",        "CEO"),
                           ("Ruth Porat",           "CFO")],
    "amazon":             [("Andy Jassy",           "CEO"),
                           ("Brian Olsavsky",       "CFO")],
    "shopify":            [("Tobias Lutke",         "CEO"),
                           ("Harley Finkelstein",   "President")],
    "canva":              [("Melanie Perkins",      "CEO"),
                           ("Cameron Adams",        "CPO")],
    "nvidia":             [("Jensen Huang",         "CEO"),
                           ("Colette Kress",        "CFO")],
    "adobe":              [("Shantanu Narayen",     "CEO"),
                           ("David Wadhwani",       "President Digital Media")],
    "lyft":               [("David Risher",         "CEO"),
                           ("Erin Brewer",          "CFO")],
    "doordash":           [("Tony Xu",              "CEO"),
                           ("Prabir Adarkar",       "CFO")],
    "zoom":               [("Eric Yuan",            "CEO"),
                           ("Kelly Steckelberg",    "CFO")],
    "bloomberg":          [("Michael Bloomberg",    "Founder"),
                           ("John Micklethwait",    "Editor-in-Chief")],
    "tripadvisor":        [("Matt Goldberg",        "CEO"),
                           ("Mike Noonan",          "CFO")],
    "confluent":          [("Jay Kreps",            "CEO"),
                           ("Rohan Sivaram",        "President")],
    "plaid":              [("Zach Perret",          "CEO"),
                           ("Jean-Denis Greze",     "CTO")],
    "gong":               [("Amit Bendov",          "CEO"),
                           ("Eilon Reshef",         "CTO")],
    "cohere":             [("Aidan Gomez",          "CEO"),
                           ("Nick Frosst",          "Co-Founder")],
    "openai":             [("Sam Altman",           "CEO"),
                           ("Brad Lightcap",        "COO")],
    "photoroom":          [("Matthieu Rouif",       "CEO"),
                           ("Eliot Sicot",          "CTO")],
    "jasper":             [("Timothy Young",        "CEO"),
                           ("Chris Hull",           "COO")],
    "the new york times": [("Meredith Kopit Levien","CEO"),
                           ("Roland Caputo",        "CFO")],
    "npr":                [("Katherine Maher",      "CEO"),
                           ("Edith Chapin",         "SVP Content")],
    "hearst":             [("Steven Swartz",        "CEO"),
                           ("Mark Aldam",           "COO")],
    "deloitte":           [("Joe Ucuzoglu",         "CEO"),
                           ("Janet Foutty",         "Executive Chair")],
    "accenture":          [("Julie Sweet",          "CEO"),
                           ("KC McClure",           "CFO")],
    "mckinsey":           [("Bob Sternfels",        "CEO"),
                           ("Liz Hilton Segel",     "Chief Client Officer")],
    "ibm":                [("Arvind Krishna",       "CEO"),
                           ("James Kavanaugh",      "CFO")],
    "oracle":             [("Safra Catz",           "CEO"),
                           ("Larry Ellison",        "CTO")],
    "cisco":              [("Chuck Robbins",        "CEO"),
                           ("Scott Herren",         "CFO")],
    "broadcom":           [("Hock Tan",             "CEO"),
                           ("Kirsten Spears",       "CFO")],
    "morgan stanley":     [("Ted Pick",             "CEO"),
                           ("Sharon Yeshaya",       "CFO")],
    "shell":              [("Wael Sawan",           "CEO"),
                           ("Sinead Gorman",        "CFO")],
    "bp":                 [("Murray Auchincloss",   "CEO"),
                           ("Kate Thomson",         "CFO")],
    "toyota":             [("Koji Sato",            "CEO"),
                           ("Yoichi Miyazaki",      "CFO")],
    "airbus":             [("Guillaume Faury",      "CEO"),
                           ("Thomas Toepfer",       "CFO")],
    "maersk":             [("Vincent Clerc",        "CEO"),
                           ("Patrick Jany",         "CFO")],
    "unilever":           [("Hein Schumacher",      "CEO"),
                           ("Fernando Fernandez",   "CFO")],
    "roche":              [("Thomas Schinecker",    "CEO"),
                           ("Alan Hippe",           "CFO")],
    "merck":              [("Robert Davis",         "CEO"),
                           ("Caroline Litchfield",  "CFO")],
    "astrazeneca":        [("Pascal Soriot",        "CEO"),
                           ("Aradhana Sarin",       "CFO")],
    "gsk":                [("Emma Walmsley",        "CEO"),
                           ("Julie Brown",          "CFO")],
    "humana":             [("Bruce Broussard",      "CEO"),
                           ("Susan Diamond",        "CFO")],
    "usaa":               [("Wayne Peacock",        "CEO"),
                           ("Tony Stemme",          "CFO")],
    "chipotle":           [("Brian Niccol",         "CEO"),
                           ("Jack Hartung",         "CFO")],
    "raytheon":           [("Greg Hayes",           "CEO"),
                           ("Neil Mitchill",        "CFO")],
    "foxconn":            [("Young Liu",            "CEO"),
                           ("Lu Sung-Ching",        "CFO")],
    "equinix":            [("Charles Meyers",       "CEO"),
                           ("Keith Taylor",         "CFO")],
    "mclaren racing":     [("Zak Brown",            "CEO"),
                           ("Peter Lata",           "CFO")],
    "virgin media":       [("Lutz Schuler",         "CEO"),
                           ("Jonathan Bowers",      "CFO")],
    "liveperson":         [("John Sabino",          "CEO"),
                           ("John Collins",         "CFO")],
    "accolade":           [("Rajeev Singh",         "CEO"),
                           ("Steve Barnes",         "CFO")],
    "capital one":        [("Richard Fairbank",     "CEO"),
                           ("Andrew Young",         "CFO")],
    "ebay":               [("Jamie Iannone",        "CEO"),
                           ("Steve Priest",         "CFO")],
    "cox communications": [("Alex Taylor",          "CEO"),
                           ("Dallas Clement",       "CFO")],
    "sysco":              [("Kevin Hourican",       "CEO"),
                           ("Kenny Cheung",         "CFO")],
    "ogilvy":             [("Andy Main",            "CEO"),
                           ("Lauren Crampsie",      "CMO")],
    "pepsico":            [("Ramon Laguarta",       "CEO"),
                           ("Hugh Johnston",        "CFO")],
    "walmart":            [("Doug McMillon",        "CEO"),
                           ("John David Rainey",    "CFO")],
    "microsoft":          [("Satya Nadella",        "CEO"),
                           ("Amy Hood",             "CFO")],
    "xerox":              [("Steve Bandrowczak",    "CEO"),
                           ("Xavier Heiss",         "CFO")],
    "zoom":               [("Eric Yuan",            "CEO"),
                           ("Kelly Steckelberg",    "CFO")],
    "highmark health":    [("David Holmberg",       "CEO"),
                           ("Karen Hanlon",         "CFO")],
    "mount sinai":        [("Kenneth Davis",        "CEO"),
                           ("Arthur Klein",         "President")],
    "stanford health":    [("David Entwistle",      "CEO"),
                           ("Diane Bymaster",       "CFO")],
    "yale new haven health":[("Marna Borgstrom",    "CEO"),
                             ("Vincent Tammaro",    "CFO")],
    "nhs":                [("Amanda Pritchard",     "CEO"),
                           ("Julian Kelly",         "CFO")],
    "blue ridge bank":    [("Brian Plum",           "CEO"),
                           ("Jason Andrew",         "CFO")],
    "cross river bank":   [("Gilles Gade",          "CEO"),
                           ("Arlen Gelbard",        "CFO")],
    "con edison":         [("Timothy Cawley",       "CEO"),
                           ("Robert Muccilo",       "CFO")],
    "bridgewater associates":[("Nir Bar Dea",       "CEO"),
                              ("Mark Bertolini",    "Co-CEO")],
    "ge":                 [("Larry Culp",           "CEO"),
                           ("Carolina Dybeck Happe","CFO")],
    "discover":           [("Michael Rhodes",       "CEO"),
                           ("John Greene",          "CFO")],
    "diagram":            [("Alex Papadimoulis",    "CEO"),
                           ("Scott Hanselman",      "Developer Advocate")],
    "kiewit":             [("Rick Lano",            "CEO"),
                           ("Bruce Grewcock",       "Executive Chair")],
}


# ═══════════════════════════════════════════════════════════════════════
# HUNTER API  (mirrors app.py exactly)
# ═══════════════════════════════════════════════════════════════════════

def _hunter_api_call(
    domain: Optional[str] = None,
    company: Optional[str] = None,
    first_name: Optional[str] = None,
    last_name: Optional[str] = None,
    full_name: Optional[str] = None,
    max_duration: int = 10,
) -> Optional[Dict]:
    if not HUNTER_API_KEY:
        return None

    params: Dict[str, Any] = {"api_key": HUNTER_API_KEY, "max_duration": max_duration}

    if domain:    params["domain"]   = domain
    elif company: params["company"]  = company
    else:         return None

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
            err = r.json().get("errors", [{}])
            detail = err[0].get("details", str(r.status_code)) if err else str(r.status_code)
            print(f"         ⚠️  Hunter API error: {detail}")
            return None
        return r.json()
    except Exception as e:
        print(f"         ❌ Request failed: {e}")
        return None


def hunter_find(
    name: str,
    domain: str,
    company: Optional[str] = None,
    min_score: int = MIN_SCORE,
) -> Optional[Dict]:
    """
    3-attempt waterfall. Mirrors app.py hunter_find exactly.
    Returns enriched contact dict or None.
    """
    if not HUNTER_API_KEY or not name.strip():
        return None

    parts  = name.strip().split()
    first  = parts[0]  if len(parts) >= 1 else None
    last   = parts[-1] if len(parts) >= 2 else None
    full   = name.strip()
    result = None

    # Attempt 1: domain + first + last
    if first and last and first != last:
        raw = _hunter_api_call(domain=domain, first_name=first, last_name=last)
        if raw and raw.get("data", {}).get("email"):
            result = raw["data"]

    # Attempt 2: domain + full_name
    if not result:
        raw = _hunter_api_call(domain=domain, full_name=full)
        if raw and raw.get("data", {}).get("email"):
            result = raw["data"]

    # Attempt 3: company name fallback
    if not result and company:
        raw = _hunter_api_call(company=company, full_name=full)
        if raw and raw.get("data", {}).get("email"):
            result = raw["data"]

    if not result:
        return None

    score = result.get("score") or 0
    if score < min_score:
        return {"_below_threshold": True, "email": result.get("email"),
                "hunter_score": score, "threshold": min_score}

    verification = (
        result.get("verification", {}).get("status")
        or result.get("verification", {}).get("result")
        or "unknown"
    )
    verified = verification in ("deliverable", "valid")

    return {
        "email":               result["email"],
        "source":              "hunter.io",
        "hunter_score":        score,
        "hunter_position":     result.get("position", ""),
        "hunter_verification": verification,
        "verified":            verified,
    }


# ═══════════════════════════════════════════════════════════════════════
# CSV PARSING  (same logic as app.py build_client_outreach_list)
# ═══════════════════════════════════════════════════════════════════════

SKIP_PATTERNS = [
    "open source", "github stars", "community", "researchers", "developers",
    "students", "users", "enterprises", "n/a", "none", "—", "-",
    "knowledge workers", "daily active", "professionals", "million",
    "500+ hospitals", "ai builders", "ai startups", "consumers worldwide",
    "data teams", "energy sector", "fortune 500", "manufacturing",
    "pharmaceutical", "podcasters", "research institutions",
    "smart building", "tiktok content", "company", "allen", "myers",
    "decker", "trust", "overy", "israeli defense", "us air force",
    "us army", "us customs", "us department", "us government",
    "us marine", "us military", "us southern",
]


def parse_csv_clients(csv_path: str) -> List[Dict]:
    """
    Read CSV and return list of dicts:
      { client, domain, industry, project, contacts: [(name, title)] }
    Only companies with a known domain AND known contacts are included.
    """
    try:
        df = pd.read_csv(csv_path)
    except Exception as e:
        print(f"❌ Cannot read CSV: {e}")
        return []

    seen    = set()
    results = []

    for _, row in df.iterrows():
        raw_client = str(row.get("Client", "")).strip()
        industry   = str(row.get("Industry_Vertical", "")).strip()
        project    = str(row.get("Project Name", "")).strip()[:80]

        if not raw_client or raw_client.lower() in ("nan", ""):
            continue

        # Split multi-value cells
        parts = re.split(r"[,;/|&\n]+", raw_client)
        for p in parts:
            p = re.sub(r"\(.*?\)", "", p).strip().strip("\"'").strip()
            if len(p) < 3 or len(p) > 60:
                continue

            plow = p.lower()
            if any(skip in plow for skip in SKIP_PATTERNS):
                continue
            if plow in seen:
                continue

            domain   = DOMAIN_MAP.get(plow)
            contacts = KNOWN_CONTACTS.get(plow, [])

            if not domain or not contacts:
                continue   # skip companies without domain/contacts (can't test Hunter)

            seen.add(plow)
            results.append({
                "client":   p,
                "domain":   domain,
                "industry": industry,
                "project":  project,
                "contacts": contacts,
            })

    return results


# ═══════════════════════════════════════════════════════════════════════
# TEST RUNNER
# ═══════════════════════════════════════════════════════════════════════

def confidence_label(score: int) -> str:
    if score >= 90: return "🟢 HIGH"
    if score >= 70: return "🟡 MED"
    return "🔴 LOW"


def run_hunter_tests(
    companies: List[Dict],
    min_score: int = MIN_SCORE,
    delay: float = DELAY_BETWEEN,
) -> List[Dict]:
    """
    For each company, test Hunter.io against its known CEO/CFO contacts.
    Returns a list of result rows for the summary CSV.
    """
    all_results = []
    total       = len(companies)

    for idx, co in enumerate(companies, 1):
        client   = co["client"]
        domain   = co["domain"]
        industry = co["industry"]
        contacts = co["contacts"]

        print(f"\n{'─'*65}")
        print(f"[{idx:>2}/{total}] 🏢 {client}")
        print(f"        🌐 {domain}  |  🏭 {industry[:40]}")
        print(f"{'─'*65}")

        for (name, title) in contacts:
            print(f"\n   👤 {name}  ({title})")
            h = hunter_find(
                name=name,
                domain=domain,
                company=client,
                min_score=min_score,
            )

            row = {
                "Company":      client,
                "Domain":       domain,
                "Industry":     industry,
                "Contact_Name": name,
                "Title":        title,
                "Email":        "",
                "Score":        "",
                "Confidence":   "",
                "Position":     "",
                "Verification": "",
                "Verified":     "",
                "Status":       "",
                "Tested_At":    datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            }

            if h is None:
                print(f"      ❌ No email found")
                row["Status"] = "not_found"

            elif h.get("_below_threshold"):
                print(f"      ⚠️  Found {h['email']} but score {h['hunter_score']} "
                      f"< threshold {h['threshold']} — filtered")
                row["Email"]      = h["email"]
                row["Score"]      = h["hunter_score"]
                row["Confidence"] = confidence_label(h["hunter_score"])
                row["Status"]     = "below_threshold"

            else:
                conf = confidence_label(h["hunter_score"])
                print(f"      📧 {h['email']}")
                print(f"      📊 Score: {h['hunter_score']}  {conf}")
                print(f"      💼 Position: {h.get('hunter_position', 'N/A')}")
                print(f"      ✅ Verification: {h.get('hunter_verification', 'N/A')}")
                row["Email"]        = h["email"]
                row["Score"]        = h["hunter_score"]
                row["Confidence"]   = conf
                row["Position"]     = h.get("hunter_position", "")
                row["Verification"] = h.get("hunter_verification", "")
                row["Verified"]     = h.get("verified", False)
                row["Status"]       = "found"

            all_results.append(row)
            time.sleep(delay)

    return all_results


# ═══════════════════════════════════════════════════════════════════════
# SUMMARY + SAVE
# ═══════════════════════════════════════════════════════════════════════

def print_summary(results: List[Dict], min_score: int):
    found         = [r for r in results if r["Status"] == "found"]
    below         = [r for r in results if r["Status"] == "below_threshold"]
    not_found     = [r for r in results if r["Status"] == "not_found"]
    verified      = [r for r in found if r.get("Verified") is True]

    print("\n\n" + "=" * 65)
    print("📊  HUNTER.IO TEST RESULTS SUMMARY")
    print("=" * 65)
    print(f"   CSV companies tested : {len(set(r['Company'] for r in results))}")
    print(f"   Total lookups        : {len(results)}")
    print(f"   ✅ Emails found      : {len(found)}  ({len(found)*100//len(results) if results else 0}%)")
    print(f"   ✅ Verified emails   : {len(verified)}")
    print(f"   ⚠️  Below threshold  : {len(below)}  (score < {min_score})")
    print(f"   ❌ Not found         : {len(not_found)}")

    if found:
        avg_score = sum(int(r["Score"]) for r in found) / len(found)
        print(f"\n   Average score (found): {avg_score:.1f}/100")

        print(f"\n{'─'*65}")
        print("   ✅ FOUND EMAILS:")
        print(f"{'─'*65}")
        for r in found:
            conf = r.get("Confidence", "")
            print(f"   {conf}  {r['Company']:<28} {r['Contact_Name']:<22} → {r['Email']}")

    if below:
        print(f"\n{'─'*65}")
        print(f"   ⚠️  BELOW THRESHOLD (score < {min_score}):")
        print(f"{'─'*65}")
        for r in below:
            print(f"   score={r['Score']:<3}  {r['Company']:<28} {r['Contact_Name']:<22} → {r['Email']}")

    if not_found:
        print(f"\n{'─'*65}")
        print("   ❌ NOT FOUND:")
        print(f"{'─'*65}")
        for r in not_found:
            print(f"   {r['Company']:<30} {r['Contact_Name']}")


def save_results(results: List[Dict], path: str = OUTPUT_CSV):
    if not results:
        return
    df = pd.DataFrame(results)
    df.to_csv(path, index=False)
    print(f"\n   💾 Results saved → {path}")


# ═══════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════

def main():
    # ── CLI args ──────────────────────────────────────────────────────
    args      = sys.argv[1:]
    limit     = None
    min_score = MIN_SCORE
    industry_filter = None

    for i, a in enumerate(args):
        if a == "--limit"      and i+1 < len(args): limit           = int(args[i+1])
        if a == "--min-score"  and i+1 < len(args): min_score       = int(args[i+1])
        if a == "--industry"   and i+1 < len(args): industry_filter = args[i+1].lower()

    print("\n" + "=" * 65)
    print("🔬 HUNTER.IO TEST — Real companies from FINAL_CLUSTER_MAIN.csv")
    print("=" * 65)
    print(f"   CSV          : {CSV_PATH}")
    print(f"   API Key      : {'SET ✅' if HUNTER_API_KEY else 'MISSING ❌'}")
    print(f"   Min score    : {min_score}")
    print(f"   Limit        : {limit or 'ALL'}")
    print(f"   Industry     : {industry_filter or 'ALL'}")
    print(f"   Delay        : {DELAY_BETWEEN}s between calls")

    if not HUNTER_API_KEY:
        print("\n❌  HUNTER_API_KEY not set. Add to .env or export HUNTER_API_KEY=...")
        sys.exit(1)

    # ── Load companies from CSV ───────────────────────────────────────
    companies = parse_csv_clients(CSV_PATH)

    if not companies:
        print("❌  No testable companies found in CSV.")
        sys.exit(1)

    # ── Apply filters ─────────────────────────────────────────────────
    if industry_filter:
        companies = [c for c in companies if industry_filter in c["industry"].lower()]
        print(f"\n   After industry filter '{industry_filter}': {len(companies)} companies")

    if limit:
        companies = companies[:limit]

    print(f"\n   🏢 Companies to test : {len(companies)}")
    print(f"   👤 Total lookups     : {sum(len(c['contacts']) for c in companies)}")
    print()

    for co in companies:
        names = " / ".join(f"{n} ({t})" for n, t in co["contacts"])
        print(f"   {co['client']:<30} → {co['domain']:<28} | {names}")

    print(f"\n{'═'*65}")
    print("🚀 Starting Hunter.io lookups...")
    print(f"{'═'*65}")

    # ── Run tests ─────────────────────────────────────────────────────
    results = run_hunter_tests(companies, min_score=min_score, delay=DELAY_BETWEEN)

    # ── Summary ───────────────────────────────────────────────────────
    print_summary(results, min_score)
    save_results(results)

    print("\n🎉 Done!\n")


if __name__ == "__main__":
    main()