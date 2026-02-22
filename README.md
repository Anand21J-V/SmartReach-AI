# Autonomous Agentic AI Client Outreach System

A fully autonomous, AI-powered B2B cold outreach pipeline built with **LangGraph**, **Groq (LLaMA 3.3 70B)**, **Hunter.io**, **Serper**, **Zoho Mail**, and **Supabase**. The system reads a prospect CSV, scores relevancy, discovers real decision-maker contacts, composes tier-intelligent personalized emails, and sends them — all with optional human review at every step.

---

## 📑 Table of Contents

1. [Overview](#overview)
2. [Key Features](#key-features)
3. [Architecture](#architecture)
4. [Agent Pipeline](#agent-pipeline)
5. [Tier-Based Email Intelligence](#tier-based-email-intelligence)
6. [Project Portfolio](#project-portfolio)
7. [Tech Stack](#tech-stack)
8. [Installation & Setup](#installation--setup)
9. [Environment Variables](#environment-variables)
10. [Running the System](#running-the-system)
11. [CLI Arguments](#cli-arguments)
12. [CSV Input Format](#csv-input-format)
13. [Contact Discovery Strategy](#contact-discovery-strategy)
14. [Email Composition Deep Dive](#email-composition-deep-dive)
15. [Human Review Mode](#human-review-mode)
16. [Ledger & Data Persistence](#ledger--data-persistence)
17. [Domain Resolution](#domain-resolution)
18. [Configuration Constants](#configuration-constants)
19. [Output & Logging](#output--logging)
20. [Error Handling & Fallbacks](#error-handling--fallbacks)
21. [Changelog (v4.7)](#changelog-v47)

---

## Overview

This system automates the entire B2B cold outreach workflow end-to-end:

```
CSV Input → Relevancy Scoring → Contact Discovery → Email Composition → Human Review → Send via Zoho Mail → Log to Supabase
```

At its core, it uses a **LangGraph state machine** where each node is a specialized AI agent responsible for one part of the outreach process. The agents communicate through a shared typed state object (`OutreachState`) that flows through the graph, accumulating data at each step.

The system is designed to be **high-precision** — it only reaches out to companies that are genuinely relevant to your product portfolio, contacts only real named decision-makers (no `info@`, `support@`), and writes emails that are personalized, tier-appropriate, and short enough to actually get read.

---

## Key Features

- **LangGraph orchestration** — deterministic graph with conditional routing, retry logic, and graceful fallbacks at every node
- **3-source contact discovery** — GitHub API → Serper/Google → Hunter.io with configurable minimum confidence score
- **Tier-based email intelligence** — automatically detects company tier (Startup / Mid-size / Enterprise) and applies a completely different tone, structure, CTA, and subject line strategy per tier
- **Dynamic domain resolver** — live Serper lookups for company domains, no hardcoded domain lists
- **Hunter.io priority rule** — Hunter-verified contacts always win over other sources, bypassing LLM selection
- **Human review loop** — interactive Send / Edit / Discard decision with inline LLM-powered edits before sending
- **Dual persistence** — writes results to Supabase (primary) and a local CSV backup simultaneously
- **Deduplication** — tracks already-processed companies; skips them on re-runs unless `--force` is passed
- **Rate limit aware** — configurable delays between API calls and between company processing runs
- **Zoho Mail integration** — OAuth2 refresh-token-based real email delivery with HTML rendering

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    LangGraph State Machine                   │
│                                                             │
│  CSV ──► build_client_outreach_list()                       │
│              │                                              │
│              ▼                                              │
│       ┌─────────────┐                                       │
│       │  Relevancy  │──── score < threshold ──► SKIP        │
│       │    Agent    │                                       │
│       └──────┬──────┘                                       │
│              │ score ≥ threshold                            │
│              ▼                                              │
│       ┌─────────────┐                                       │
│       │   Scraper   │  GitHub + Serper + Hunter.io          │
│       │    Agent    │                                       │
│       └──────┬──────┘                                       │
│              ▼                                              │
│       ┌─────────────┐                                       │
│       │  Analyzer   │  Hunter wins → LLM tiebreaker         │
│       │    Agent    │                                       │
│       └──────┬──────┘                                       │
│              ▼                                              │
│       ┌─────────────┐                                       │
│       │  Composer   │  Tier-based prompt → LLM email        │
│       │    Agent    │                                       │
│       └──────┬──────┘                                       │
│              ▼                                              │
│    ┌──────────────────┐                                     │
│    │  Human Review    │  Send / Edit / Discard              │
│    │  (optional)      │                                     │
│    └────────┬─────────┘                                     │
│             │ send                                          │
│             ▼                                              │
│       ┌─────────────┐                                       │
│       │   Sender    │  Zoho Mail OAuth2 API                 │
│       │    Agent    │                                       │
│       └──────┬──────┘                                       │
│              ▼                                              │
│      Supabase + CSV Ledger                                  │
└─────────────────────────────────────────────────────────────┘
```

---

## Agent Pipeline

### Agent 1 — Relevancy Agent

**Purpose:** Score each prospect company against your product portfolio and decide whether to proceed.

**How it works:**
- Takes the company's industry, use case, and the tools/projects they're associated with
- Sends a structured prompt to Groq/LLaMA asking it to score relevancy from 0–10 against all three of your projects
- Returns the best matching project index, a relevancy score, and a one-sentence reasoning string
- If score ≥ `RELEVANCY_THRESHOLD` (default: 5), routes to the Scraper. Otherwise, routes to Skip.

**Fast pre-filter:** Before calling the LLM, a keyword-overlap check (`score_relevancy_fast`) is run to eliminate obvious mismatches without spending API credits.

---

### Agent 2 — Scraper Agent

**Purpose:** Find real, named decision-maker contacts at the target company.

**Three-phase strategy (in order):**

1. **GitHub Phase** — Searches GitHub for the company's organization, fetches org email, then iterates public members and extracts those with public emails. Bio parsing assigns titles (CEO/Founder, CTO, Member).

2. **Serper Phase** — Fires 5 tier-specific Google search queries (e.g., `{target} founder CEO email contact` for startups). Aggregates raw results, extracts any emails found in snippets, then passes everything to the LLM to extract structured contact JSON.

3. **Hunter.io Phase** — For each contact found in Phase 1 & 2 that lacks a verified email, runs Hunter.io's email finder API. Contacts below `HUNTER_MIN_SCORE` (default: 70) are filtered out and logged as errors. Verified contacts get a `✅` flag; unverified get `⚠️`.

**Tier-specific search queries:**
- Startups: targets Founders / Co-founders / CEOs
- Mid-size: targets VPs / Directors / Heads-of
- Enterprise: targets VP Partnerships / Director Innovation / Chief AI Officers

**Fallback:** If no valid email is found through any source, pattern-based email guesses (`firstname@domain.com`, `f.lastname@domain.com`) are generated and marked as `source: "pattern"`. A last-resort generic fallback (`founder@domain.com`, `bd@domain.com`) is used only if pattern guessing also fails.

---

### Agent 3 — Analyzer Agent

**Purpose:** Pick the single best contact to email from all discovered contacts.

**Selection rules (in priority order):**

1. **Hunter.io Auto-Win Rule:** If any contact was sourced via Hunter.io, the highest-scoring verified Hunter contact is selected *automatically*, without consulting the LLM. This is a hard rule.
2. **Only one contact:** If only one valid contact exists, it's selected automatically.
3. **LLM Tiebreaker:** If no Hunter contact exists and multiple contacts are available, the LLM picks the best one based on tier-appropriate role priority, source quality, and verification status.
4. **Rule-based fallback:** If the LLM fails after 2 retries, a deterministic scoring function (`_best_contact_rules`) selects based on source rank and title rank per tier.

---

### Agent 4 — Email Composer Agent

**Purpose:** Write a highly personalized, tier-intelligent cold email.

Builds a detailed prompt using the `_TIER_EMAIL_FRAMEWORK` (see [Tier-Based Email Intelligence](#tier-based-email-intelligence)) and sends it to Groq/LLaMA. Expects a JSON response with `subject` and `body` keys.

**Constraints enforced in the prompt:**
- 110–140 word body limit
- 4-paragraph structure (personalization → value prop → concrete outcome → CTA)
- No filler openers
- No buzzword stacking
- No bullet points inside the body
- Signed off as: `Best, Anand, Sentius Tech`

**Fallback:** If both LLM attempts fail, a hardcoded tier-specific template is used.

---

### Agent 5 — Human Review Agent (Optional)

**Purpose:** Let a human approve, edit, or discard the email before it's sent.

See [Human Review Mode](#human-review-mode) for full details.

---

### Agent 6 — Sender Agent

**Purpose:** Send the final email via Zoho Mail's API.

- Fetches a fresh OAuth2 access token using the stored refresh token
- Converts the plain-text email body to clean HTML (`<p>` tags with 16px bottom margin, no `<br>` soup)
- Posts to Zoho Mail API
- Records `sent_at` timestamp and marks status as `success` or `failed`

---

## Tier-Based Email Intelligence

One of the core innovations in v4.7. The system classifies every company into one of three tiers and applies a completely different email strategy for each.

### 🌱 Startup Tier

| Attribute | Value |
|---|---|
| **Tone** | Direct, high-energy, vision-driven, peer-like |
| **They care about** | Speed to ship, competitive edge, growth |
| **Subject style** | Bold, curiosity-driven ("The AI layer your platform is missing") |
| **CTA** | "Worth a quick 15-min chat?" |
| **Word limit** | 110–130 words |
| **Forbidden** | "I hope this finds you well", passive voice, long paragraphs |

### 🏢 Mid-size Tier

| Attribute | Value |
|---|---|
| **Tone** | Value-oriented, operational, ROI-focused |
| **They care about** | Scaling systems, department ROI, operational efficiency |
| **Subject style** | Efficiency or ROI framed ("Cut video research time by 60% with AI") |
| **CTA** | "Would a 15-min call make sense this week?" |
| **Word limit** | 120–140 words |
| **Forbidden** | Vague claims, "synergy", "leverage", generic AI pitch |

### 🏦 Enterprise Tier

| Attribute | Value |
|---|---|
| **Tone** | Executive, clean, strategic, non-salesy |
| **They care about** | Strategic alignment, scalability, governance, risk |
| **Subject style** | Strategic, thought-leadership adjacent ("AI-native video knowledge infrastructure") |
| **CTA** | "Happy to share more if it's relevant to your roadmap." |
| **Word limit** | 120–140 words |
| **Forbidden** | Cold-sales tone, urgency pressure, feature-dumping, starting with "I" |

### Tier Classification Logic

Tier is auto-detected from the company name and context using keyword matching:

- **Enterprise signals:** Microsoft, Google, Amazon, IBM, Oracle, "enterprise", "Fortune 500", "publicly traded", NASDAQ/NYSE
- **Mid-size signals:** "Series B/C/D", "scaleup", "100 employees", "growth stage", "established"
- **Startup (default):** Everything else

---

## Project Portfolio

The system pitches one of three internal products, whichever best matches the prospect:

### 1. YouTube Summarizer & RAG & Talk System
AI system that ingests YouTube videos, generates smart summaries, builds a RAG knowledge base, and allows users to query video content via natural language Q&A. Best for: education, training, media, e-learning platforms.

**Keywords:** video, summarize, rag, education, content, media, e-learning, youtube, nlp, knowledge base, training

---

### 2. Vision Similarity Search with ReRanking
Computer vision pipeline for image and product similarity search with advanced reranking. Finds visually similar items from large catalogues. Best for: e-commerce, retail, fashion, marketplaces, visual discovery.

**Keywords:** vision, image, similarity, search, ecommerce, retail, fashion, product, catalogue, visual, reranking, cv

---

### 3. Travel Vehicles Scraper — Buses, Trains & Flights
Automated scraping and aggregation for travel vehicle data. Real-time price comparison, seat availability, and route intelligence. Best for: travel platforms, OTAs, trip planners.

**Keywords:** travel, bus, train, flight, scraper, ota, booking, price, aggregation, transport, trip, route

---

## Tech Stack

| Component | Technology |
|---|---|
| **Orchestration** | LangGraph (StateGraph) |
| **LLM** | Groq — LLaMA 3.3 70B Versatile |
| **Contact discovery** | Hunter.io, Serper (Google), GitHub API |
| **Email delivery** | Zoho Mail (OAuth2 REST API) |
| **Database** | Supabase (PostgreSQL via REST) |
| **Local backup** | CSV (`outreach_ledger_backup.csv`) |
| **Language** | Python 3.10+ |
| **Key libraries** | `langgraph`, `langchain-groq`, `langchain-core`, `supabase`, `pandas`, `requests`, `python-dotenv` |

---

## Installation & Setup

### 1. Clone the repository

```bash
git clone [https://github.com/your-org/outreach-system.git](https://github.com/knompihc/Company-Agent-marketingSales.git)
cd Company-Agent-marketingSales
```

### 2. Create a virtual environment

```bash
uv venv outreach-system
Activate the Virtual Environment
```

### 3. Install dependencies

```bash
pip install langgraph langchain-groq langchain-core supabase pandas requests python-dotenv
```

### 4. Create your `.env` file

Copy the template below and fill in your credentials:

```bash
cp .env.example .env
```

---

## Environment Variables

Create a `.env` file in the project root with the following variables:

```env
# ─── LLM ───────────────────────────────────────────────
GROQ_API_KEY=your_groq_api_key_here

# ─── CONTACT DISCOVERY ─────────────────────────────────
SERPER_API_KEY=your_serper_api_key_here
HUNTER_API_KEY=your_hunter_api_key_here

# ─── DATABASE ──────────────────────────────────────────
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your_supabase_anon_or_service_key
SUPABASE_TABLE=outreach_ledger          # optional, this is the default

# ─── ZOHO MAIL ─────────────────────────────────────────
ZOHO_CLIENT_ID=your_zoho_client_id
ZOHO_CLIENT_SECRET=your_zoho_client_secret
ZOHO_REFRESH_TOKEN=your_zoho_refresh_token
ZOHO_FROM_EMAIL=you@yourdomain.com
ZOHO_ACCOUNT_ID=your_zoho_account_id
ZOHO_REGION=com                         # or eu, in, au, jp
```

### Getting API Keys

| Service | How to get |
|---|---|
| **Groq** | [console.groq.com](https://console.groq.com) — free tier available |
| **Serper** | [serper.dev](https://serper.dev) — 2,500 free searches/month |
| **Hunter.io** | [hunter.io](https://hunter.io) — 25 searches/month free |
| **Supabase** | [supabase.com](https://supabase.com) — free tier available |
| **Zoho Mail** | Zoho Developer Console → create a Server-based OAuth app, then get a refresh token |

### Supabase Table Schema

Run this SQL in your Supabase SQL editor to create the required table:

```sql
CREATE TABLE outreach_ledger (
  client_company          TEXT PRIMARY KEY,
  company_tier            TEXT,
  status                  TEXT,
  relevancy_score         INTEGER,
  our_matched_project     TEXT,
  relevancy_reason        TEXT,
  context_project_builder TEXT,
  context_tool_used       TEXT,
  contact_name            TEXT,
  contact_title           TEXT,
  contact_email           TEXT,
  email_source            TEXT,
  email_subject           TEXT,
  email_body              TEXT,
  sent_at                 TEXT,
  github_contacts         INTEGER,
  serper_contacts         INTEGER,
  hunter_contacts         INTEGER,
  processed_at            TIMESTAMPTZ DEFAULT now(),
  errors                  TEXT
);
```

---

## Running the System

### Basic run (process all companies)

```bash
python outreach.py
```

### Process only the first 5 companies

```bash
python outreach.py --limit 5
```

### Use a custom CSV file

```bash
python outreach.py --csv my_prospects.csv
```

### Auto-send without human review

```bash
python outreach.py --auto
```

### Force reprocessing of already-processed companies

```bash
python outreach.py --force
```

### Full example with all options

```bash
python outreach.py \
  --csv FINAL_CLUSTER_MAIN.csv \
  --limit 20 \
  --delay 5 \
  --threshold 6 \
  --min-score 80 \
  --review \
  --force
```

---

## CLI Arguments

| Argument | Type | Default | Description |
|---|---|---|---|
| `--csv` | string | `FINAL_CLUSTER_MAIN.csv` | Path to the input CSV file |
| `--limit` | int | None (all) | Max number of companies to process |
| `--delay` | int | `3` | Seconds to wait between processing each company |
| `--threshold` | int | `5` | Minimum relevancy score (0–10) to proceed with outreach |
| `--min-score` | int | `70` | Minimum Hunter.io confidence score to accept a contact |
| `--auto` | flag | — | Disable human review; send emails automatically |
| `--review` | flag | — | Enable human review (this is the default) |
| `--force` | flag | — | Reprocess companies already in the ledger |
| `--all` | flag | — | Process all companies (same as not setting `--limit`) |

---

## CSV Input Format

The system expects a CSV file with the following columns:

| Column | Description | Example |
|---|---|---|
| `Project Name` | The tool/project the company uses or built | `"YouTube RAG Chatbot"` |
| `Industry_Vertical` | The industry sector | `"EdTech"` |
| `Use_Case` | What they're solving for | `"Video-based learning platform"` |
| `Company Name` | The company that built the tool (builder/partner) | `"Acme AI Labs"` |
| `Client` | The client companies (comma-separated list) | `"Coursera, Udemy, Skillshare"` |

### Notes on the Client column

- Comma, semicolon, pipe, ampersand, and newline are all treated as separators
- Generic entries are automatically filtered out: "open source", "Fortune 500", "developers", "researchers", "users", etc.
- Each company name is trimmed, deduplicated, and validated to be between 2 and 60 characters
- Up to 10 clients per CSV row are extracted

---

## Contact Discovery Strategy

### Source Priority (best to worst)

```
hunter.io (verified)  →  0
hunter.io (unverified) → 0  (still beats everything)
serper                →  1
github_member         →  2
github_org            →  3
pattern               →  4
generic               →  6
```

### Title Priority by Tier

**Startup:** Founder → Co-founder → CEO → CTO → COO → VP → Director → Head → Manager

**Mid-size:** CEO → COO → VP → Vice President → Director → Head → Founder → Manager

**Enterprise:** VP → Vice President → Director → Head → Chief → CTO → CEO → Manager

### Email Filtering

The following generic email prefixes are automatically excluded even if found in search results:

`support@`, `info@`, `contact@`, `help@`, `sales@`, `hello@`, `noreply@`, `admin@`, `team@`

### Domain Resolution

The system dynamically resolves company domains using Serper. It does **not** maintain a hardcoded domain list. Resolution order:

1. Check local in-memory cache
2. Query Serper for `{company} official website`
3. Parse sitelinks → organic results, filtering out noise domains (Wikipedia, LinkedIn, Crunchbase, etc.)
4. Fall back to naive `{companyname}.com` guess if Serper fails

---

## Email Composition Deep Dive

### The 4-Paragraph Structure

Every email — regardless of tier — follows this structure:

```
P1 → Personalization + credibility hook
     (show you know them; reference their stack, industry, or specific focus)

P2 → Specific value proposition
     (what you built, concisely — no feature dump)

P3 → Concrete outcome for THEIR company
     (what changes for them after working with you)

P4 → Low-friction CTA
     (tier-appropriate ask — not pushy)
```

### Hard Rules for All Emails

- Address the contact by first name
- No filler openers ("I hope this finds you well", "I wanted to reach out", "My name is...")
- No buzzword stacking ("leverage synergies", "disruptive innovation", "cutting-edge")
- No long paragraph walls — short punchy lines with visual breathing room
- No bullet points inside the email body
- Signed: `Best, Anand, Sentius Tech`

### Subject Line Philosophy

- **Startup:** Bold and curiosity-driven. Make them think "I need to read this."
- **Mid-size:** ROI or efficiency framed. Clear benefit signal.
- **Enterprise:** Strategic and executive-level. Thought-leadership adjacent.
- Max 55 characters

### HTML Rendering

When sent via Zoho, the plain-text body is converted to clean HTML:

```html
<div style="font-family:Arial,sans-serif;font-size:14px;line-height:1.7;color:#222;max-width:560px;">
  <p style="margin:0 0 16px 0;">Paragraph 1...</p>
  <p style="margin:0 0 16px 0;">Paragraph 2...</p>
  ...
</div>
```

Each `\n\n` in the body becomes a `<p>` block; single `\n` within a paragraph becomes `<br>`.

---

## Human Review Mode

When `HUMAN_REVIEW_ENABLED = True` (default), a review loop is inserted between the Composer and Sender agents.

### Review Interface

```
──────────────────────────────────────────────────────────────────────
📬  EMAIL PREVIEW
──────────────────────────────────────────────────────────────────────
  To      : Jane Smith <jane@acme.com> [Hunter:87%]
  Title   : VP of Product
  Company : Acme Corp
  Subject : Turning your video content into a knowledge engine
──────────────────────────────────────────────────────────────────────
  Hi Jane,

  [email body...]
──────────────────────────────────────────────────────────────────────

  [S] SEND  |  [E] EDIT  |  [D] DISCARD
  Choice:
```

### Edit Mode

When `E` is chosen, you're prompted to:
1. Optionally change the subject line
2. Enter a natural-language edit instruction (e.g., "Make the tone more casual" or "Shorten paragraph 2")

The edit instruction is sent to the LLM, which rewrites the email accordingly. You then return to the preview to review the updated version before deciding again.

### Non-interactive Mode

If `stdin` is not a TTY (e.g., running in a CI/CD pipeline, Docker, or via subprocess), the system auto-detects this and sends emails automatically without prompting.

---

## Ledger & Data Persistence

Every processed company is recorded in both Supabase and a local CSV backup.

### Ledger Columns

| Column | Description |
|---|---|
| `Client_Company` | The company name (primary key in Supabase) |
| `Company_Tier` | startup / mid-size / enterprise |
| `Status` | success / skipped / discarded / failed / pending |
| `Relevancy_Score` | LLM relevancy score (0–10) |
| `Our_Matched_Project` | Which of your 3 projects was pitched |
| `Relevancy_Reason` | One-sentence reasoning from the LLM |
| `Context_Project_Builder` | Who built the tool that got them on the list |
| `Context_Tool_Used` | The tool/project name from the CSV |
| `Contact_Name` | Full name of the person emailed |
| `Contact_Title` | Their job title |
| `Contact_Email` | Email address used |
| `Email_Source` | Source + Hunter score (e.g., `hunter.io [87%✅]`) |
| `Email_Subject` | Final subject line sent |
| `Email_Body` | Full email body sent |
| `Sent_At` | ISO 8601 timestamp of send |
| `GitHub_Contacts` | Count of contacts found via GitHub |
| `Serper_Contacts` | Count of contacts found via Serper |
| `Hunter_Contacts` | Count of contacts enriched via Hunter.io |
| `Processed_At` | When this row was written |
| `Errors` | Semicolon-separated list of non-fatal errors |

### Upsert Behavior

Supabase writes use `upsert` with `on_conflict="client_company"`, so re-running with `--force` updates existing rows rather than creating duplicates.

### Deduplication

On startup, the system loads the existing ledger and extracts all company names that have already been processed. These are skipped unless `--force` is passed.

---

## Domain Resolution

The domain resolver is fully dynamic — no hardcoded domain lists.

```python
resolve_domain("Coursera")
# → "coursera.org"

resolve_domain("Some Unknown Startup")
# → "someunknownstartup.com"  (fallback guess)
```

### Noise Domain Filter

The following domains are excluded from domain resolution results (they appear in search results but are never actual company websites):

Wikipedia, LinkedIn, Crunchbase, Bloomberg, Forbes, TechCrunch, Reuters, BusinessWire, PRNewswire, SEC, Glassdoor, Indeed, Twitter/X, Facebook, Instagram, YouTube, GitHub, PitchBook, ZoomInfo, G2, Trustpilot, Reddit, Quora, Medium

### Batch Pre-fetching

Before the main processing loop begins, all company domains are pre-fetched in a single batch with 400ms delays between calls. Results are cached in memory for the duration of the run, so subsequent lookups for the same company are instant.

---

## Configuration Constants

These can be changed at the top of the script or overridden via CLI:

```python
HUMAN_REVIEW_ENABLED = True     # Toggle human review loop
HUNTER_MIN_SCORE     = 70       # Min Hunter.io confidence score (0–100)
RELEVANCY_THRESHOLD  = 5        # Min LLM relevancy score (0–10)
LEDGER_PATH          = "outreach_ledger_backup.csv"
```

**LLM settings:**
```python
llm = ChatGroq(
    model="llama-3.3-70b-versatile",
    api_key=GROQ_API_KEY,
    temperature=0.3          # Low temp for consistent, structured output
)
```

---

## Output & Logging

The system prints detailed, emoji-annotated logs at every step. Here's a summary of what to expect:

```
🤖 OUTREACH SYSTEM V4.7 — Zoho Mail Edition
📋 PRE-PROCESSING: Building Client Outreach List from CSV
🌐 PRE-FETCHING DOMAINS via Serper
🚀 TARGETING: Acme Corp 🌱 STARTUP
🧠 RELEVANCY: Scoring client against our projects
   ✅ MATCH (8/10): YouTube Summarizer & RAG & Talk System
🔍 SCRAPER: Finding contacts at CLIENT company
   📧 Phase 1 — GitHub
   📧 Phase 2 — Serper (startup queries)
   📧 Phase 3 — Hunter.io (min_score=70)
🎯 ANALYZER: Selecting best contact
   🏆 Hunter.io AUTO-SELECTED: Jane Smith [87% ✅ verified]
✉️  COMPOSER: Writing personalized email
📬  EMAIL PREVIEW
   [S] SEND | [E] EDIT | [D] DISCARD
📤 SENDER — Zoho Mail (Real Send)
   ✅ EMAIL SENT via Zoho Mail → jane@acme.com
🗄️  Supabase ✅ Acme Corp → [success]
📊 [1/10] ✅1 sent | ⛔0 skipped | 🗑️0 discarded | ❌0 failed
```

---

## Error Handling & Fallbacks

The system is designed to never crash mid-run. Every agent has try/except blocks and fallback strategies:

| Failure Point | Fallback |
|---|---|
| Groq LLM fails | Retry once, then use rule-based or template fallback |
| Hunter.io score below threshold | Log to `errors`, continue without Hunter contact |
| Serper API error | Log warning, continue with other sources |
| GitHub API rate limit | Log error, skip GitHub phase |
| Domain resolution fails | Use naive `{name}.com` guess |
| Zoho API timeout (>20s) | Mark as `failed`, log error, continue |
| Supabase write fails | Fall back to CSV-only write |
| JSON parsing fails | `safe_json_loads` with brace extraction + string repair |
| No contacts found | Generic fallback emails (`founder@`, `bd@` on resolved domain) |
| All agents fail | Status marked `failed` in ledger, processing continues with next company |

---

## Changelog (v4.7)

### New in v4.7

- **Tier-Based Email Intelligence** — Complete email strategy differentiation across Startup, Mid-size, and Enterprise tiers. Tone, structure, subject style, CTA, word limits, and forbidden phrases are all tier-specific.
- **4-Paragraph Email Structure** — Enforced structure for all tiers: Personalization → Value Prop → Concrete Outcome → CTA.
- **HTML Email Rendering** — Proper `<p>` tag rendering with 16px bottom margin spacing. Eliminated the `<br>` soup from previous versions.
- **Tier-aware fallback templates** — When LLM composition fails, the fallback email is also tier-appropriate, not a generic template.

### Previous Versions

- **v4.6** — Hunter.io priority rule introduced (Hunter always wins), dual Supabase + CSV persistence
- **v4.5** — Zoho Mail OAuth2 integration, multi-region support
- **v4.4** — LangGraph graph compilation, human review loop with inline LLM edits
- **v4.3** — Dynamic domain resolver via Serper, noise domain filter
- **v4.2** — Three-phase contact discovery (GitHub + Serper + Hunter)
- **v4.1** — Relevancy scoring with keyword pre-filter
- **v4.0** — Initial LangGraph orchestration

---

## License

Proprietary — Sentius Tech. All rights reserved.

---

## Contact

**Anand Kumar Vishwakarma**

[anand@sentius.tech](mailto:anand@sentiustech.com)
