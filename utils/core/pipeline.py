"""
core/pipeline.py
════════════════
LangGraph graph factory, single-client processor, and full pipeline runner.
This is the central orchestration module — called by both the CLI and FastAPI.
"""

import time
from typing import Dict, Any, Optional

import pandas as pd
from langgraph.graph import StateGraph, END

from config.settings import (
    HUMAN_REVIEW_ENABLED, TIER_ICONS, LEDGER_PATH,
)
from core.state import OutreachState
from core.domain_resolver import prefetch_domains, resolve_domain
from core.ledger import load_ledger, get_already_processed, append_to_ledger, result_to_row
from core.preprocessor import build_client_outreach_list

from agents.relevancy_agent import relevancy_agent, relevancy_router, skip_agent
from agents.scraper_agent import scraper_agent
from agents.analyzer_agent import analyzer_agent
from agents.composer_agent import email_composer_agent
from agents.human_review_agent import (
    human_review_agent_api, human_review_router, discard_after_review_agent,
)
from agents.sender_agent import sender_agent

# ── Shared in-memory job store (referenced by API routes too) ─────────
_jobs: Dict[str, Dict[str, Any]] = {}


def create_graph(auto_send: bool = False):
    """
    Build and compile the LangGraph StateGraph.

    Flow:
      relevancy → [skip | scraper → analyzer → composer → (human_review →) sender]

    If HUMAN_REVIEW_ENABLED and not auto_send, the human_review node is inserted
    between composer and sender. Otherwise composer connects directly to sender.
    """
    wf = StateGraph(OutreachState)

    wf.add_node("relevancy", relevancy_agent)
    wf.add_node("skip",      skip_agent)
    wf.add_node("scraper",   scraper_agent)
    wf.add_node("analyzer",  analyzer_agent)
    wf.add_node("composer",  email_composer_agent)
    wf.add_node("sender",    sender_agent)

    wf.set_entry_point("relevancy")
    wf.add_conditional_edges(
        "relevancy", relevancy_router,
        {"scraper": "scraper", "skip": "skip"},
    )
    wf.add_edge("skip",     END)
    wf.add_edge("scraper",  "analyzer")
    wf.add_edge("analyzer", "composer")

    if HUMAN_REVIEW_ENABLED and not auto_send:
        wf.add_node("human_review",         human_review_agent_api)
        wf.add_node("discard_after_review", discard_after_review_agent)
        wf.add_edge("composer", "human_review")
        wf.add_conditional_edges(
            "human_review", human_review_router,
            {"sender": "sender", "discard_after_review": "discard_after_review"},
        )
        wf.add_edge("discard_after_review", END)
    else:
        wf.add_edge("composer", "sender")

    wf.add_edge("sender", END)
    return wf.compile()


def process_client(client_row: Dict, auto_send: bool = False) -> Dict:
    """
    Run the full LangGraph pipeline for a single client row.
    Returns the final OutreachState dict.
    """
    tier = client_row.get("company_tier", "startup")
    icon = TIER_ICONS.get(tier, "")

    print("\n" + "█" * 70)
    print(f"🚀 TARGETING: {client_row['client_company']}  {icon} {tier.upper()}")
    print(f"   Context : {client_row['context_tool_used'][:60]}")
    print(f"   Domain  : {resolve_domain(client_row['client_company'])}")
    print("█" * 70)

    state: OutreachState = {
        "client_company":          client_row["client_company"],
        "context_project_builder": client_row["context_project_builder"],
        "context_tool_used":       client_row["context_tool_used"],
        "context_industry":        client_row["context_industry"],
        "context_use_case":        client_row["context_use_case"],
        "company_tier":            tier,
        "matched_our_project":     {},
        "relevancy_score":         0,
        "relevancy_reasoning":     "",
        "is_relevant":             False,
        "contacts_found":          [],
        "contact_sources":         [],
        "github_contacts":         [],
        "serper_contacts":         [],
        "hunter_contacts":         [],
        "best_contact":            {},
        "selection_reasoning":     "",
        "email_subject":           "",
        "email_body":              "",
        "human_decision":          "",
        "human_review_done":       False,
        "sent_successfully":       False,
        "send_timestamp":          "",
        "errors":                  [],
        "current_step":            "starting",
        "status":                  "pending",
    }

    graph = create_graph(auto_send=auto_send)
    try:
        return graph.invoke(state)
    except Exception as e:
        print(f"❌ Graph error: {e}")
        state["status"] = "failed"
        state["errors"].append(f"Graph: {e}")
        return state


def run_outreach_pipeline(
    df: pd.DataFrame,
    limit: Optional[int] = None,
    delay: int = 3,
    force: bool = False,
    auto_send: bool = False,
    job_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Core pipeline orchestration — callable from CLI and FastAPI background tasks.

    1. Builds client list from CSV
    2. Filters already-processed clients (unless force=True)
    3. Pre-fetches domains
    4. Runs process_client() for each, writing results to ledger
    5. Returns a summary dict

    job_id (optional): if provided, updates _jobs[job_id] with live progress
    and stores pending-review states for the /decide endpoint.
    """
    if job_id and job_id in _jobs:
        _jobs[job_id]["status"] = "running"

    client_list = build_client_outreach_list(df)
    if not client_list:
        return {"error": "No clients extracted from CSV."}

    ledger_df        = load_ledger()
    already          = get_already_processed(ledger_df)
    all_clients      = client_list[:limit] if limit else client_list
    new_clients      = all_clients if force else [
        c for c in all_clients
        if c["client_company"].strip().lower() not in already
    ]
    skipped_existing = len(all_clients) - len(new_clients)

    if not new_clients:
        return {
            "message":       "All clients already in ledger. Use force=true to reprocess.",
            "total_unique":  len(client_list),
            "already_done":  skipped_existing,
            "new_to_process": 0,
        }

    prefetch_domains([c["client_company"] for c in new_clients], delay=0.4)

    results:     list = []
    first_write: bool = ledger_df.empty
    total:       int  = len(new_clients)

    for idx, client_row in enumerate(new_clients, 1):
        tier = client_row.get("company_tier", "startup")
        icon = TIER_ICONS.get(tier, "")
        print(f"\n{'─' * 70}")
        print(f"   [{idx}/{total}] {icon} {tier.upper()} → {client_row['client_company']}")
        print(f"{'─' * 70}")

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
                "done":            done,
                "total":           total,
                "sent":            emailed,
                "skipped":         skipped,
                "discarded":       discarded,
                "failed":          failed,
                "awaiting_review": awaiting,
            }
            if result.get("current_step") == "awaiting_human_review":
                key = result["client_company"].strip().lower()
                _jobs[job_id].setdefault("pending_review", {})[key] = result

        print(
            f"   📊 [{done}/{total}] ✅{emailed} sent | ⛔{skipped} skipped | "
            f"🗑️{discarded} discarded | ❌{failed} failed | 🕐{awaiting} awaiting review"
        )

        if idx < total:
            time.sleep(delay)

    # Final tallies
    emailed   = sum(1 for r in results if r["status"] == "success")
    skipped   = sum(1 for r in results if r["status"] == "skipped")
    discarded = sum(1 for r in results if r["status"] == "discarded")
    failed    = sum(1 for r in results if r["status"] == "failed")
    awaiting  = sum(1 for r in results if r.get("current_step") == "awaiting_human_review")

    summary = {
        "total_processed": len(results),
        "sent":            emailed,
        "skipped":         skipped,
        "discarded":       discarded,
        "failed":          failed,
        "awaiting_review": awaiting,
        "results":         [result_to_row(r) for r in results],
    }

    if job_id and job_id in _jobs:
        _jobs[job_id]["status"]  = "complete"
        _jobs[job_id]["summary"] = summary

    return summary
