"""
main.py
═══════════════════════════════════════════════════════════════════════
LANGGRAPH AUTONOMOUS CLIENT OUTREACH SYSTEM — VERSION 4.7
FastAPI Edition — Modular Entry Point

Usage:
  python main.py                          # Start FastAPI server (default)
  python main.py --cli                    # Run in CLI / batch mode
  python main.py --cli --csv data/x.csv  # Specify CSV file
  python main.py --port 9000             # Custom port

Flags:
  --api              Explicit API mode (default)
  --cli              Run CLI batch mode instead of API server
  --csv <path>       CSV file path (CLI mode, default: data/FINAL_CLUSTER_MAIN.csv)
  --limit <n>        Process only first N clients
  --delay <s>        Seconds between clients (default: 3)
  --threshold <n>    Relevancy threshold 0-10 (default: 5)
  --min-score <n>    Hunter.io min confidence score 0-100 (default: 70)
  --auto             Auto-send, skip human review
  --review           Enable human review (default)
  --force            Reprocess clients already in ledger
  --host <ip>        API server host (default: 0.0.0.0)
  --port <n>         API server port (default: 8000)
═══════════════════════════════════════════════════════════════════════
"""

import sys
import pandas as pd

import config.settings as settings
from config.settings import (
    ZOHO_CLIENT_ID, ZOHO_CLIENT_SECRET, ZOHO_REFRESH_TOKEN,
    ZOHO_FROM_EMAIL, ZOHO_ACCOUNT_ID, ZOHO_REGION,
    OUR_PROJECTS, TIER_ICONS,
)
from core.ledger import load_ledger
from core.pipeline import run_outreach_pipeline


def main(csv_path=None, limit=None, delay=3, force=False, auto_send=False):
    """CLI batch mode — process a CSV file end-to-end."""
    print("\n" + "=" * 70)
    print("🤖 OUTREACH SYSTEM V4.7  —  Zoho Mail Edition")
    print(f"   Mode            : {'👤 Human review' if settings.HUMAN_REVIEW_ENABLED else '🚀 Auto-send'}")
    print(f"   Hunter min_score: {settings.HUNTER_MIN_SCORE}%")
    print(f"   Domain resolver : 🌐 Serper live lookup (dynamic)")
    print(f"   Email sender    : 📧 Zoho Mail API")
    print(f"   Zoho from       : {ZOHO_FROM_EMAIL or '⚠️  NOT SET'}")
    print(f"   Zoho region     : {ZOHO_REGION}")
    print(f"   Force reprocess : {'✅ YES' if force else '❌ NO'}")
    print(f"   Contact priority: 🏆 Hunter.io → Serper → GitHub (hard rule)")
    print(f"   Email style     : 🎨 Tier-based tone (Startup / Mid-size / Enterprise)")
    print("=" * 70)

    zoho_missing = [n for n, v in [
        ("ZOHO_CLIENT_ID",     ZOHO_CLIENT_ID),
        ("ZOHO_CLIENT_SECRET", ZOHO_CLIENT_SECRET),
        ("ZOHO_REFRESH_TOKEN", ZOHO_REFRESH_TOKEN),
        ("ZOHO_FROM_EMAIL",    ZOHO_FROM_EMAIL),
        ("ZOHO_ACCOUNT_ID",    ZOHO_ACCOUNT_ID),
    ] if not v]
    if zoho_missing:
        print(f"\n⚠️  WARNING — Missing Zoho env vars: {', '.join(zoho_missing)}")
        print("   Add these to your .env file or emails will fail at send step.\n")

    print("\n📋 OUR PROJECTS:")
    for i, p in enumerate(OUR_PROJECTS, 1):
        print(f"   {i}. {p['name']}")

    csv_path = csv_path or "data/FINAL_CLUSTER_MAIN.csv"
    try:
        df = pd.read_csv(csv_path)
        print(f"\n✅ CSV: {csv_path} ({len(df)} rows)")
    except Exception as e:
        print(f"❌ CSV error: {e}")
        return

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

    cols = [
        c for c in [
            "Client_Company", "Company_Tier", "Status",
            "Relevancy_Score", "Our_Matched_Project", "Contact_Email",
        ]
        if c in final.columns
    ]
    n = summary.get("total_processed", 0)
    if not final.empty and n:
        print("\n" + final.tail(n)[cols].to_string(index=False))
    print("\n🎉 Done!")


if __name__ == "__main__":
    import uvicorn

    # ── Parse CLI flags ───────────────────────────────────────────────
    run_cli  = "--cli" in sys.argv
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
        elif a == "--threshold" and i+1 < len(args):   settings.RELEVANCY_THRESHOLD = int(args[i+1])
        elif a == "--min-score" and i+1 < len(args):   settings.HUNTER_MIN_SCORE = int(args[i+1])
        elif a == "--auto":
            auto_s = True
            settings.HUMAN_REVIEW_ENABLED = False
        elif a == "--review":
            settings.HUMAN_REVIEW_ENABLED = True
        elif a == "--force":   force = True
        elif a == "--host"     and i+1 < len(args):   host = args[i+1]
        elif a == "--port"     and i+1 < len(args):   port = int(args[i+1])

    print(
        f"\n⚙️  Config: limit={limit or 'ALL'} | delay={delay}s | "
        f"rel={settings.RELEVANCY_THRESHOLD}/10 | hunter_min={settings.HUNTER_MIN_SCORE}% | "
        f"review={'ON 👤' if settings.HUMAN_REVIEW_ENABLED else 'OFF 🚀'} | "
        f"force={'ON ⚡' if force else 'OFF'}"
    )

    if run_cli:
        main(csv_path=csv_path, limit=limit, delay=delay, force=force, auto_send=auto_s)
    else:
        from api.app import app
        print(f"\n🚀 Starting FastAPI server on {host}:{port}")
        print(f"   Docs: http://{host}:{port}/docs")
        print(f"   Use --cli flag to run in original CLI mode instead\n")
        uvicorn.run(app, host=host, port=port)
