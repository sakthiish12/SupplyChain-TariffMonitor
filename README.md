

# What you’re shipping (MVP)

**Who it’s for:** SG/ASEAN SMEs that import/export to the US or are exposed to sanctions compliance.

**Core outcomes (week-6 MVP):**

* Monitor a set of **HS codes** and **supplier names**.
* Show **current tariff rates** and **revision deltas** for US HTS lines (ad valorem, specific duties).
* Pull **UN Comtrade** monthly trade stats for monitored HS6 & partners to show trendlines.
* Nightly **OFAC** + optional **OpenSanctions** screening of vendor names; flag potential matches.
* **Alerts**: “Tariff changed”, “Supplier sanction match”, “Trade anomaly”.
* **Landed-cost simulator** for SKU→HS mapping and “what-if” scenarios.

**Primary data sources (official/credible):**

* **US Harmonized Tariff Schedule (HTS)** dataset (2025 + revisions; tariff rates & statistical categories; based on the international HS system). Publicly listed on Data.gov and USITC HTS site. ([Data.gov][1])
* **UN Comtrade** (global trade data, monthly/annual). Dev portal for API keys. ([Comtrade][2])
* **OFAC Sanctions** (SDN + Consolidated lists). Sanctions List Service + search tool uses **fuzzy logic** for names (you’ll implement your own fuzzy match to replicate that behaviour). ([OFAC][3])
* **OpenSanctions** (optional add-on; open data, daily bulk downloads, matching API libs). ([GitHub][4])

---

# Architecture (Vercel + Railway)

**Monorepo (Turborepo or Nx, but plain PNPM workspaces is fine):**

* `apps/web` → **Next.js 14 (App Router)** on Vercel (SSR), Tailwind, shadcn/ui.
* `apps/api` → **FastAPI** on Railway (Python 3.11).
* `workers/etl` → **Celery** workers + **Celery Beat** scheduler on Railway (Python), or Railway “Cron” hitting a FastAPI endpoint if you want simpler ops.
* `packages/shared` → Type definitions (OpenAPI client), shared UI tokens, eslint config, etc.

**Infra/services on Railway:**

* **Postgres** (primary DB).
* **Redis** (task queue, cache, rate limiters).
* **API service** (FastAPI + Gunicorn/Uvicorn).
* **Worker service** (Celery + Beat) — optional if you prefer Railway Cron.
* Secrets via Railway env vars.

**Data flow (high-level):**

1. **ETL fetchers** (workers) download/parse HTS CSV/JSON; call UN Comtrade API; fetch OFAC CSV; (optionally) OpenSanctions daily bulk file. Store raw → staged → modeled tables.
2. **Rules engine** computes tariff deltas, landed-costs, sanction fuzzy matches, and trade anomalies.
3. **API** serves dashboards, search, and alerts config.
4. **Next.js** renders UI (SSG/SSR) and calls API.
5. **Alerts** via email (Resend/SendGrid) or Slack webhooks.

**Tenancy/auth:**

* Use **Clerk** or NextAuth for auth on Vercel. Keep org/user tables in Postgres. Row-level scoping by `org_id`.

---

# Data model (Postgres schema)

*You’ll create with Alembic migrations.*

* `organizations(id, name, created_at)`
* `users(id, org_id, email, role, created_at)`
* `suppliers(id, org_id, legal_name, country, extra_json, created_at)`
* `products(id, org_id, sku, name, supplier_id, created_at)`
* `sku_hs_map(id, org_id, sku, hs_code, hs_level, confidence, notes, created_at, updated_at)`
* `tariff_versions(id, source, version_date, notes)`
* `tariffs(id, tariff_version_id, hs_code, description, rate_type, ad_valorem_rate, specific_rate, unit, start_date, end_date, legal_ref)`
* `comtrade_series(id, org_id, hs6, reporter, partner, period, flow, value, quantity, unit, source, ingested_at)`  *(monthly)*
* `sanctions_entities(id, source, external_id, name, aliases, type, program, country, raw_json, updated_at)`
* `sanctions_hits(id, org_id, supplier_id, sanctions_entity_id, match_score, matched_name, reviewed, reviewer_id, created_at, updated_at)`
* `alert_rules(id, org_id, type, params_json, channels_json, enabled, created_at)`
* `alerts(id, org_id, rule_id, severity, title, body, payload_json, status, created_at, acknowledged_by)`
* `job_runs(id, job_name, scheduled_for, started_at, finished_at, status, message)`

**Indexes to add:**

* `tariffs(hs_code, start_date DESC)`
* `sku_hs_map(org_id, sku)` unique
* `sanctions_entities USING GIN (to_tsvector('english', name || ' ' || array_to_string(aliases, ' ')))`
* Trigram index (`pg_trgm`) on `sanctions_entities.name` + `suppliers.legal_name` for fuzzy matching.

---

# ETL specs (what to build)

## 1) HTS (tariffs)

* **Source**: USITC HTS (2025 + revisions) — CSV/XLS/JSON on **Data.gov** and live at **hts.usitc.gov**. ([Data.gov][1])
* **Frequency**: nightly at **02:15 SGT** (18:15 UTC). Log version dates into `tariff_versions`.
* **Transform**:

  * Normalize rate types (ad valorem vs specific duties).
  * Create intervals: for each HS line, keep `[start_date, end_date]` based on revision markers.
* **Output**: Upsert `tariffs` with current `tariff_version_id`.

## 2) UN Comtrade

* **Source**: Comtrade API (need key from developer portal). ([Comtrade][2])
* **Frequency**: daily at 04:00 SGT pull the **last complete month** for monitored HS6 across key partners (US, CN, MY, ID, VN, TH, PH, SG).
* **Transform**:

  * Harmonize reporter/partner codes, HS revision, units. Deduplicate.
* **Output**: Upsert into `comtrade_series`.

## 3) OFAC sanctions

* **Source**: OFAC Sanctions List Service (CSV/JSON). The search tool uses **fuzzy logic** (character/string/phonetic) — you’ll mirror that idea with **rapidfuzz** and phonetic keys. ([OFAC][3])
* **Frequency**: hourly check for updates; nightly full refresh into `sanctions_entities`.
* **Match pipeline**:

  * For each `suppliers.legal_name`, compute match candidates (trigram similarity + Double Metaphone).
  * Score & threshold (e.g., ≥90 “strong”, 80–89 “possible”). Insert into `sanctions_hits` if above thresholds; leave `reviewed=false`.

## 4) OpenSanctions (optional add-on)

* **Source**: daily bulk downloads (same URL, updated daily) or **yente** API for search/matching. ([SDK.finance][5])
* **Frequency**: daily.
* **Use**: extend sanctions coverage and PEP checks.

---

# Backend (FastAPI on Railway)

**Key endpoints (prefix `/api/v1`)**

* `POST /auth/callback` (if you want API-side validation for Vercel auth tokens)
* `GET /healthz`
* **Onboarding**

  * `POST /orgs/{orgId}/suppliers` (CSV upload, {legal\_name, country})
  * `POST /orgs/{orgId}/sku-map` (CSV upload of SKU→HS)
* **Tariffs**

  * `GET /orgs/{orgId}/tariffs?hs=XXXX.XX.XXXX&at=YYYY-MM-DD` → current rate object
  * `GET /orgs/{orgId}/tariffs/diff?hs=…&from=…&to=…` → rate delta
* **Trade**

  * `GET /orgs/{orgId}/comtrade/series?hs6=&partner=US&from=2024-01&to=2025-08`
* **Sanctions**

  * `GET /orgs/{orgId}/sanctions/hits?reviewed=false`
  * `POST /orgs/{orgId}/sanctions/hits/{id}/review` (approve/ignore)
* **Alerts**

  * `GET /orgs/{orgId}/alerts`
  * `POST /orgs/{orgId}/alert-rules` (types: `tariff_change`, `sanction_match`, `trade_anomaly`)
* **Admin jobs**

  * `POST /admin/jobs/run?name=fetch_hts` (secured)
  * `GET /admin/jobs/runs?name=…`

**Background jobs**

* `fetch_hts()`, `fetch_comtrade()`, `fetch_ofac()`, `match_sanctions()`, `compute_anomalies()`.

**Anomaly detection (simple, good enough)**

* For each HS6/partner, compute rolling 12-month mean & stddev. Alert if last month’s value > mean±2σ. (Replace with STL later.)

---

# Frontend (Next.js on Vercel)

**Pages (App Router)**

* `/login` (Clerk/NextAuth)
* `/setup`

  * Upload suppliers CSV
  * Map SKUs → HS (auto-complete by searching HTS descriptions; fuzzy search)
* `/dashboard`

  * Cards: “Tariff revisions”, “Sanctions hits”, “Trade trendlines”
* `/tariffs`

  * Search HS codes; show current rate; “Diff vs last revision”
* `/suppliers`

  * Table of suppliers, sanction status, last screened, view hits, review button
* `/alerts`

  * Create rule (type, threshold), pick channels (email, Slack webhook)
* `/settings`

  * Org settings, API keys for programmatic use

**UI kit**: Tailwind + shadcn/ui. Charts: Recharts or Tremor.

---

# Security & compliance (pragmatic)

* Minimise personal data → only business entities (suppliers).
* Keep PDPA basics: purpose, consent (if you store staff emails), retention policy. (It’s lighter here than consumer data.)
* Store every ETL run + source + hash for auditability.
* RLS (row-level security) by `org_id` in Postgres; API checks on every query.
* Sanctions matches are **leads** (possible matches) until human-reviewed.

---

# DevOps

**Environments**

* `dev` (Railway services + Vercel preview), `prod` (separate Railway project + Vercel prod).
* Feature branches → Vercel previews. API deploys via GitHub Actions to Railway.

**Secrets**

* `DATABASE_URL`, `REDIS_URL`
* `COMTRADE_API_KEY` (from dev portal) ([UN Comtrade Developer Portal][6])
* `RESEND_API_KEY` (or SendGrid)
* `SLACK_WEBHOOK_URL` (optional)
* `ADMIN_SIGNING_KEY` (JWT for admin jobs)

**Cron**

* If using Celery Beat: define periodic tasks.
* If using Railway Cron: schedule HTTP hits to `/admin/jobs/run?name=…` with HMAC header.

---

# Concrete tasklist (assignable to a junior dev)

### Week 1 — Repo, scaffolding, DB

1. **Monorepo scaffolding**

   * PNPM workspaces: `apps/web`, `apps/api`, `workers/etl`.
   * Linting (ESLint + Ruff), Prettier, commit hooks.
   * **Acceptance**: `pnpm i && pnpm -w build` passes.

2. **Postgres on Railway**

   * Create DB. Enable extensions: `pg_trgm`, `uuid-ossp`.
   * Alembic setup (`apps/api/alembic`). Create initial migration with all tables above.
   * **Acceptance**: `alembic upgrade head` creates schema; `SELECT * FROM tariffs LIMIT 0;` works.

3. **FastAPI boilerplate**

   * `GET /healthz` → `{"ok": true}`.
   * DB session (SQLAlchemy 2.0), Pydantic models, auth middleware stub.
   * **Acceptance**: Deployed to Railway; healthz returns 200.

4. **Next.js boilerplate**

   * App Router, Tailwind, shadcn/ui. Auth with Clerk or NextAuth (email/password or OAuth).
   * **Acceptance**: Vercel deployment builds; protected `/dashboard` route redirects to `/login`.

### Week 2 — HTS ingestion & Tariffs UI

5. **HTS fetcher**

   * A Python script `workers/etl/hts_ingest.py`:

     * Download latest **HTS 2025 dataset** (CSV/JSON) from Data.gov/USITC. ([Data.gov][1])
     * Parse lines to: hs\_code, description, rate\_type, ad\_valorem\_rate, specific\_rate, unit, start\_date, end\_date.
     * Insert a row into `tariff_versions(version_date=now)` and upsert `tariffs`.
   * **Acceptance**: After run, `tariffs` populated; 2+ HS examples visible.

6. **Tariff API**

   * `GET /orgs/{orgId}/tariffs?hs=&at=` returns current rate.
   * `GET /orgs/{orgId}/tariffs/diff?hs=&from=&to=` returns changes.
   * **Acceptance**: Unit tests for 3 HS cases (ad valorem, specific, mixed); Postman collection passes.

7. **Tariff UI**

   * `/tariffs` search box (debounced). Result cards show rate, unit, last revision date.
   * **Acceptance**: Query 8471.30.\* (computers) displays rates and last change date.

### Week 3 — Suppliers & Sanctions

8. **Supplier import**

   * `/suppliers` with CSV upload (`legal_name,country`). Store in `suppliers`.
   * **Acceptance**: 50-row CSV uploads, server validates and persists.

9. **OFAC ingest**

   * `workers/etl/ofac_ingest.py`: fetch SDN + Consolidated CSVs from OFAC Sanctions List Service; store in `sanctions_entities`. ([OFAC][3])
   * **Acceptance**: Entities present; counts logged; job runs recorded in `job_runs`.

10. **Name-matching**

* Implement fuzzy match (rapidfuzz ≥ 0.9 strong, ≥ 0.8 possible) + phonetic key for alias robustness.
* Create review queue in `/suppliers` → “Sanctions hits” drawer.
* **Acceptance**: Seed 3 suppliers purposely close to SDN names; hits generated; triage works.

### Week 4 — UN Comtrade & Trends

11. **Comtrade fetcher**

* `workers/etl/comtrade_ingest.py`:

  * From `sku_hs_map` and directly monitored HS6, call **Comtrade** for last 12–24 months for selected partners. ([Comtrade][2])
  * Store monthly totals in `comtrade_series`.
* **Acceptance**: At least 10 HS6/partner series loaded with non-zero values.

12. **Trade trend UI**

* On `/dashboard`, line charts per HS6 (last 12 months). Toggle reporter/partner.
* **Acceptance**: Charts render from DB; empty states handled.

13. **Anomaly detector**

* Compute mean/stdev; flag points >2σ. Persist as alerts.
* **Acceptance**: Backfill anomaly job marks 1–2 spikes on seeded data.

### Week 5 — Landed-cost & Alerts

14. **Landed-cost simulator**

* Simple formula: `cost + (ad_valorem_rate% * customs_value) + specific_duty * qty`. Handle units.
* UI panel on `/tariffs` and `/products/:sku`.
* **Acceptance**: Three scenarios validated by unit tests.

15. **Alert rules & channels**

* Create `alert_rules` (types: `tariff_change`, `sanction_match`, `trade_anomaly`).
* Implement channels: email (Resend), Slack webhook.
* **Acceptance**: Changing a rate or inserting a sanction hit fires an alert to email + Slack.

16. **RLS + audit**

* Add `org_id` scoping everywhere.
* Record `job_runs` rows for each ETL with start/stop/status/message.
* **Acceptance**: Users from Org A cannot see Org B data; job history visible in admin.

### Week 6 — Hardening, docs, pilot

17. **Permissions & tests**

* Roles: admin, analyst, viewer. Enforce on endpoints.
* 80% unit coverage on ETL transforms & calculators; smoke tests for UI flows.

18. **Operational docs**

* “Runbook”: how to rotate API keys (Comtrade), how to re-seed sanctions, restore DB.
* “Data lineage”: source URLs, update frequency, columns mapping.

19. **Pilot onboarding**

* Seed a demo org with 20 SKUs (electronics/textiles), 10 suppliers, HS6 monitored set.
* Prepare two “saved views” and one sample alert pack.

---

# Implementation details the junior dev will need

**0) Local setup**

* Install: `pnpm`, `python3.11`, `poetry` (or `uv`), `docker` (optional).
* Create `.env` for API and Web. Mirror envs to Railway/Vercel.

**1) FastAPI project structure**

```
apps/api/
  app/
    main.py
    deps.py
    config.py
    routes/
      tariffs.py
      suppliers.py
      sanctions.py
      comtrade.py
      alerts.py
      admin.py
    services/
      tariffs.py
      sanctions.py
      comtrade.py
      alerts.py
      matching.py
    models/  # SQLAlchemy
    schemas/ # Pydantic
    db.py
  alembic/
  tests/
```

**2) Example: Tariff endpoint (sketch)**

```python
# routes/tariffs.py
@router.get("/orgs/{org_id}/tariffs")
def get_tariff(org_id: UUID, hs: str, at: date = date.today(), db=Depends(get_db)):
    q = select(Tariff).where(Tariff.hs_code == hs, Tariff.start_date <= at,
                             or_(Tariff.end_date.is_(None), Tariff.end_date >= at)
    ).order_by(Tariff.start_date.desc()).limit(1)
    t = db.execute(q).scalar_one_or_none()
    if not t:
        raise HTTPException(404, "No tariff found")
    return TariffSchema.model_validate(t)
```

**3) Example: OFAC fuzzy match outline**

```python
from rapidfuzz import fuzz, process

def score_supplier_against_entities(name: str, candidates: list[str]) -> list[tuple]:
    return process.extract(name, candidates, scorer=fuzz.WRatio, limit=10)
```

(Bucket by score thresholds; store into `sanctions_hits` as pending review.)
OFAC’s own tool uses fuzzy logic for name search; you’re replicating the spirit on your dataset. ([OFAC][7])

**4) UN Comtrade fetcher**

* Register for key (Developer Portal). ([UN Comtrade Developer Portal][6])
* Use monthly endpoint for HS6, select reporter/partner codes and value/qty.
* Respect rate limits; cache responses in Redis.

**5) CI/CD**

* GitHub Actions:

  * `api-test.yml`: run `pytest`, `ruff`.
  * `api-deploy.yml`: on tag → build Docker → deploy to Railway via CLI.
  * `web-deploy.yml`: on main → Vercel production deployment.

**6) Job schedules (SG time)**

* 02:15 SGT — HTS ingest. ([Data.gov][1])
* 03:00 SGT — OFAC refresh & match. ([OFAC][3])
* 04:00 SGT — Comtrade monthly pulls (fetch latest finished month). ([Comtrade][2])
* 05:00 SGT — Compute anomalies & fire alerts.

---

# Risk callouts (and how we handle them)

* **HTS structure changes / revisions**: always log `tariff_versions`; show last two for diffs. Source explicitly states it includes current year + revisions. ([Data.gov][1])
* **Comtrade lag**: monthly data can lag by weeks; UI should surface “as-of” month; schedule job accordingly (we fetch “last completed month”). ([Comtrade][2])
* **Sanctions false positives**: never auto-block; mark as **review required**. OFAC stresses their tool is for compliance assistance with fuzzy logic, not authoritative matching; mirror that stance in UI copy. ([OFAC][8])
* **Data licensing**: USITC HTS and OFAC lists are public; Comtrade API has T\&Cs—store as metadata and credit source on charts/cards. ([Data.gov][1])

---

# Stretch (Phase 2+)

* **WTO / preferential duty logic** (rules for FTA eligibility).
* **Lane risk** (basic maritime risk overlays).
* **Supplier KYC pack** (OpenSanctions + PEP + corporate registries). ([SDK.finance][5])
* **What-if simulator** for supplier switch and route changes.
* **CSV exports & API tokens** for ERP/TMS.

---

If you want, I can turn this into a GitHub Project board with tickets (one per task above), add acceptance criteria checkboxes, and a small seed dataset so your junior dev can get “green lights” without guessing.

[1]: https://catalog.data.gov/dataset/harmonized-tariff-schedule-of-the-united-states-2024?utm_source=chatgpt.com "Harmonized Tariff Schedule of the United States (2025)"
[2]: https://comtrade.un.org/?utm_source=chatgpt.com "UN Comtrade"
[3]: https://ofac.treasury.gov/sanctions-list-service?utm_source=chatgpt.com "Sanctions List Service | Office of Foreign Assets Control"
[4]: https://github.com/opensanctions/opensanctions?utm_source=chatgpt.com "opensanctions/opensanctions: An open database of ..."
[5]: https://sdk.finance/knowledge-base/opensanctions/?utm_source=chatgpt.com "OpenSanctions"
[6]: https://comtradedeveloper.un.org/?utm_source=chatgpt.com "Sign in - UN Comtrade Developer Portal"
[7]: https://ofac.treasury.gov/faqs/topic/1636?utm_source=chatgpt.com "How to Search OFAC's Sanctions Lists - Treasury"
[8]: https://ofac.treasury.gov/faqs/search?page=10&utm_source=chatgpt.com "Frequently Asked Questions | Office of Foreign Assets Control"


Below is a detailed build plan for the **Supply‑Chain Risk & Tariff Monitor**, designed for deployment on **Vercel** (frontend) and **Railway** (backend, database, cron jobs).  The plan includes architectural decisions, recommended tech stack, data sources, and a week‑by‑week task list for a junior developer.  Citations are provided for facts about services and data sources.

---

## 1. Goals & Scope

* **Purpose** – Alert ASEAN/SG importers and exporters when tariffs, sanctions or trade volumes change.  Show current U.S. Harmonized Tariff Schedule (HTS) rates, monitor UN Comtrade trade trends, screen suppliers against sanctions lists, and estimate landed costs.
* **Initial users** – Internal analysts and SME customers in Singapore.
* **Core features (MVP)**

  1. **HS code monitor** – current U.S. tariff rates and changes (ad valorem & specific duties).
  2. **Trade data dashboard** – monthly volume/value by HS6 and trading partner.
  3. **Sanctions screening** – nightly screening of supplier names against OFAC SDN & consolidated lists with fuzzy matching.  Optionally integrate OpenSanctions, a unified database of sanctions and politically exposed persons.
  4. **Alerts** – e‑mail/Slack notifications for tariff changes, sanction hits, or trade anomalies.
  5. **Landed-cost estimator** – basic formula to show how tariff changes affect landed cost per SKU.

---

## 2. Key Data Sources

| Source                                                | Purpose                                                                                                                                                                                      | Notes & citations                                                                          |
| ----------------------------------------------------- | -------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------ |
| **U.S. Harmonized Tariff Schedule (HTS) dataset**     | Provides tariff rates and statistical categories for merchandise imported into the U.S. and is based on the international Harmonized System.                                                 | Current year and revisions are available as CSV/JSON via Data.gov; public licence.         |
| **UN Comtrade API**                                   | Provides official monthly and annual trade statistics by HS code and country.  The UN notes that data are updated continuously and there is no set schedule for individual country releases. | Requires free API key; some lag on recent months.                                          |
| **OFAC Sanctions Lists & Sanctions List Search tool** | Contains SDN and consolidated sanctions lists; the official search tool uses fuzzy logic on the name field to find potential matches.                                                        | CSV/JSON downloads via Sanctions List Service; fuzzy matching replicates the tool’s logic. |
| **OpenSanctions** (optional add‑on)                   | Aggregated, open‑source database of sanctions, politically exposed persons and other persons of interest, with human‑curated deduplication.                                                  | Daily bulk downloads; can broaden coverage beyond OFAC.                                    |

---

## 3. Tech Stack

### Frontend – Vercel & Next.js

* **Framework:** Next.js 14 (App Router) with TypeScript.
* **Deployment:** Vercel’s global platform; Vercel supports import‑and‑deploy workflows, automatic CI/CD, global CDN, a Web Application Firewall and “Fluid compute” serverless functions.
* **UI:** Tailwind CSS with shadcn/ui components; Recharts for charts; Clerk or NextAuth for authentication.
* **Routing:** App Router with `/tariffs`, `/suppliers`, `/trade`, `/alerts`, `/settings`.

### Backend – Railway & FastAPI

* **API:** Python 3.11 with FastAPI (ASGI), SQLAlchemy 2.0, Pydantic.
* **Database:** Managed PostgreSQL on Railway.
* **Cache/Queue:** Redis (Railway service) for rate limiting, caching and Celery queue.
* **Jobs:** Railway Cron or Celery Beat (hosted on Railway) to run ETL tasks.  Railway highlights ease of setting up a managed database and scheduling cron jobs.
* **Source Control & CI:** GitHub with PNPM workspaces.  Deploy web to Vercel via `vercel build`; deploy API and workers to Railway via GitHub Actions.

---

## 4. Architecture Overview

1. **Ingestion layer (workers)**

   * Nightly ETL scripts fetch HTS dataset (via Data.gov) and load revisions into `tariff_versions` and `tariffs`.
   * Daily ETL pulls last complete month of trade data for monitored HS6 codes from UN Comtrade.
   * Hourly refresh OFAC lists; nightly fuzzy‑match suppliers with sanctions lists; insert potential matches into `sanctions_hits`.
   * Optional daily ingest of OpenSanctions dataset.
   * All ETL scripts log runs to a `job_runs` table.

2. **API layer (FastAPI)**

   * Exposes REST endpoints for tariffs, suppliers, sanctions, trade series, alerts, admin jobs.
   * Contains a rules engine for landed cost calculation and anomaly detection (simple z‑score).
   * Implements row‑level scoping by organisation (`org_id`).

3. **UI layer (Next.js)**

   * Protected pages for dashboards and lists; uses GraphQL or REST calls to API.
   * Allows CSV upload for suppliers and SKU→HS mapping.
   * Enables alert-rule configuration and displays real-time charts.

4. **Alerts & Notifications**

   * When a tariff revision is detected, a sanction hit is flagged, or trade anomaly occurs, create entries in `alerts` and send notifications via email (Resend/SendGrid) or Slack.

---

## 5. Database & Data Model (PostgreSQL)

Key tables include:

* `organizations` & `users` – multi-tenant auth.
* `suppliers` – supplier names and metadata.
* `products` & `sku_hs_map` – mapping SKUs to HS codes, storing confidence scores.
* `tariff_versions` & `tariffs` – each row has `hs_code`, rate type (ad valorem/specific), rates, units and effective dates.
* `comtrade_series` – trade statistics by HS6, reporter, partner, month, value, quantity.
* `sanctions_entities` – loaded from OFAC and optional OpenSanctions; includes name, aliases, type and raw JSON.
* `sanctions_hits` – potential matches with match score and review status.
* `alert_rules` & `alerts` – configuration and notifications.
* `job_runs` – logs ETL tasks.

Add appropriate indexes (e.g., B-tree on `tariffs.hs_code,start_date` and trigram index using `pg_trgm` on supplier names).

---

## 6. Development Workflow & Tasks (for Junior Developer)

### Week 1 – Project Setup

* **Monorepo & Tooling**: Create PNPM workspaces: `apps/web` (Next.js), `apps/api` (FastAPI) and `workers/etl`.  Add ESLint, Prettier and Ruff.
* **PostgreSQL Provisioning**: Provision a Railway Postgres instance; enable `pg_trgm` extension; set up Alembic for migrations.
* **API Skeleton**: Set up FastAPI app with health check endpoint and database session handling.
* **Web Skeleton**: Scaffold Next.js app with Tailwind and Clerk/NextAuth for auth; protected `/dashboard`.

### Week 2 – Tariffs

* **HTS ETL**: Write Python script to download the HTS dataset (CSV/JSON) from Data.gov and parse `hs_code`, description, rate types, rates and date ranges. Insert into `tariff_versions` and `tariffs`.
* **API Endpoints**: Implement `GET /orgs/{orgId}/tariffs?hs=&at=` and `GET /orgs/{orgId}/tariffs/diff?hs=&from=&to=`.
* **Tariff UI**: Build a `/tariffs` page with search box, results table and diff view.

### Week 3 – Suppliers & Sanctions

* **Supplier Import**: Build CSV upload endpoint and UI to ingest suppliers (name, country). Validate and store in `suppliers`.
* **Sanctions ETL**: Write script to fetch OFAC SDN and consolidated lists from the Sanctions List Service; insert into `sanctions_entities`.  Note that OFAC’s official search tool uses fuzzy logic to match names; mimic this via RapidFuzz and phonetic algorithms.
* **Matching & Review**: Implement fuzzy match pipeline; insert potential matches into `sanctions_hits` with scores; create UI for reviewing matches.

### Week 4 – Trade Data & Trends

* **Comtrade ETL**: Build daily job to fetch last complete month’s trade data for each monitored HS6/partner pair; store in `comtrade_series`.  UN Comtrade updates continuously without a set schedule – add metadata on date of last update.
* **Trend Charts**: Add charts to `/dashboard` showing value and quantity trends over last 12–24 months; allow filtering by partner country.

### Week 5 – Landed Costs & Alerts

* **Landed-Cost Simulator**: Add endpoint and UI for calculating landed cost: `cost + (ad_valorem_rate * customs_value) + (specific_rate * quantity)`.  Display totals and what‑if scenarios.
* **Alert Rules & Notifications**: Build CRUD for `alert_rules` with types (`tariff_change`, `sanction_match`, `trade_anomaly`), thresholds and channels.  Set up email via Resend/SendGrid and Slack webhook integration.

### Week 6 – Polishing & Pilot

* **Roles & Permissions**: Enforce row-level and role-based access.
* **Testing & Hardening**: Write unit tests for ETL transforms, matching logic and endpoints.
* **Runbook & Documentation**: Document ETL schedules, API usage, data lineage, and how to rotate API keys.
* **Demo Seed & Feedback**: Seed demo data (20 SKUs, 10 suppliers) and onboard one SME for feedback.

---

## 7. Security & Compliance Notes

* **PDPA**: The platform primarily handles business entity data.  If personal emails or contact details are stored, comply with Singapore’s Personal Data Protection Act: provide notice of purpose, collect consent, and limit retention.
* **OFAC**: Treat sanction hits as potential matches; do not automatically block suppliers.  OFAC’s search tool uses fuzzy logic to aid compliance but is not authoritative.  Provide clear guidance to users.
* **Licensing**: HTS and OFAC datasets are public; UN Comtrade data is subject to terms of service; include source attribution.

---

## 8. Stretch Goals (Post‑MVP)

* **Preferential tariffs & free‑trade agreement logic** – compute landed costs considering FTA eligibility.
* **Route risk analytics** – overlay maritime risk events on trade routes.
* **OpenSanctions integration** – unify global sanctions & PEP screening.
* **ERP/TMS connectors** – export alerts and data to customers’ systems.

---

This plan combines a pragmatic stack (Next.js on Vercel, FastAPI on Railway) with official data sources and a structured build roadmap.  The citations demonstrate that the HTS dataset is publicly available and based on the international Harmonized System, that UN Comtrade data is continuously updated, that the OFAC search tool uses fuzzy logic, and that Railway makes it easy to deploy containers, managed databases and cron jobs.  A junior developer can follow the weekly tasks to build and launch the Supply‑Chain Risk & Tariff Monitor.


Short answer: **Yes, but with trade-offs.** You can build the MVP with **zero API keys** by using public CSV/JSON downloads and customer-provided data. You’ll lose some freshness/granularity on trade stats compared to UN Comtrade’s API, but tariffs and sanctions are fine without keys.

Here’s how to do a **keyless** build, what you lose, and the fallback if you later add keys.

---

## What you can do **without** any API keys

### 1) U.S. Tariffs (HTS) — **No key needed**

* **Source**: Public HTS data files (CSV/JSON) published via Data.gov / USITC.
* **Approach**: Nightly cron on Railway downloads the latest files over HTTPS, parses to `tariff_versions`/`tariffs`.
* **Pros**: Official, stable, legally clean.
* **Cons**: None significant for MVP.

### 2) Sanctions screening — **No key needed**

* **Source**: OFAC’s **downloadable** SDN & Consolidated lists (CSV/JSON). Their public site/tool uses fuzzy logic; you’ll replicate that locally.
* **Approach**: Hourly/ nightly download to `sanctions_entities`, run RapidFuzz/phonetic matching against `suppliers`.
* **Pros**: Official, free, reliable.
* **Cons**: None significant; you own the matching logic and thresholds.

### 3) Trade trends — **Possible without keys, but weaker**

Options if you strictly avoid keys:

* **A. Monthly bulk files (manual or automated scrape)**
  Some portals publish downloadable files without auth. You can **batch-download** specific HS6 + partner combos monthly and cache in Postgres.

  * **Risk**: Availability and stability of non-API downloads vary; you must respect ToS/robots.
* **B. Customer-provided data (strong, keyless)**
  Let users upload their **shipment/ customs CSV** (from forwarders/ERP). Compute trendlines/anomalies from *their* real data.

  * **Pros**: Highest fidelity for the customer; no third-party dependency.
  * **Cons**: No public “market” benchmark unless you add a keyed source later.

> **Reality check:** If you want **regional market trends** (not just the customer’s shipments), a proper API (e.g., UN Comtrade) is the cleanest route. Running entirely keyless here means either (1) manual/bulk downloads with brittle scraping and slower refresh, or (2) user-uploaded data only.

---

## Keyless architecture changes (Vercel + Railway)

* **ETL jobs (Railway cron):**

  * `fetch_hts_noauth.py` – HTTP GET the latest HTS CSV/JSON, parse and upsert.
  * `fetch_ofac_noauth.py` – HTTP GET OFAC CSV/JSON files, upsert entities.
  * `match_sanctions.py` – local RapidFuzz + Double-Metaphone matching; write to `sanctions_hits`.
  * *(Optional)* `fetch_trade_bulk_keyless.py` – download static monthly CSVs from a public portal you’ve verified is keyless and ToS-compliant; or skip altogether and rely on user uploads.
* **User uploads** (Next.js UI + FastAPI):

  * `/setup/import-trade` – Accept CSV with columns: `date, hs6, reporter, partner, trade_flow, value, qty, unit`. Validate → `comtrade_series`.
* **Feature flags**:

  * `USE_KEYLESS_ONLY=true` to hide any “Connect external API” setup screens.

---

## What you’ll **lose** in keyless mode (and how to mitigate)

| Need                          | What you lose without keys                          | Mitigation                                                                                |
| ----------------------------- | --------------------------------------------------- | ----------------------------------------------------------------------------------------- |
| **Regional trade benchmarks** | Fresh, granular, query-on-demand market data        | Accept **user-uploaded shipment CSVs** to power anomalies; add API later for benchmarking |
| **Latency**                   | Bulk files update slower than APIs                  | Make “as-of” timestamps visible; communicate staleness in UI                              |
| **Reliability**               | Download URLs may change                            | Keep URL list versioned; add retries + mirrors; surface ETL failures in an admin page     |
| **Coverage**                  | Some countries/flows not available via public dumps | Allow manual uploads and “missing data” badges                                            |

---

## Concrete keyless task tweaks for your junior dev

**Week 2 (Tariffs)**

* Implement `fetch_hts_noauth.py`:

  * Download HTS CSV/JSON over HTTPS
  * Parse `hs_code`, `description`, `rate_type`, `ad_valorem_rate`, `specific_rate`, `unit`, `start_date`, `end_date`
  * Upsert into `tariff_versions` and `tariffs`.
* Add a **“Last source update”** banner on `/tariffs`.

**Week 3 (Suppliers & Sanctions)**

* Implement `fetch_ofac_noauth.py`:

  * Pull SDN + consolidated CSV; store normalized names and aliases.
  * Persist source URL, file hash, fetched\_at.
* Implement `match_sanctions.py`:

  * RapidFuzz WRatios + phonetic key; thresholds: ≥90 = “strong”, 80–89 = “possible”.
  * Queue items into `sanctions_hits(reviewed=false)`.
* Build UI to review/approve/ignore hits.

**Week 4 (Trade) — Keyless path**

* Build `/setup/import-trade` with CSV template download + upload widget.
* Add server validation (date format `YYYY-MM`, HS6 numeric, flow=`import|export`).
* Insert rows into `comtrade_series`.
* On `/trade`, plot the uploaded series.
* **If** you insist on public trends: write `fetch_trade_bulk_keyless.py` to download known public monthly CSV releases you’ve vetted; warn that freshness may lag and URLs can change.

**Week 5 (Landed cost & Alerts)**

* Unchanged. Works with tariff & sanctions fully keyless; trade anomalies can run on uploaded data.

**Week 6 (Hardening)**

* Add **admin ETL logs** page (shows success/fail, bytes downloaded, checksum).
* Add **data provenance** tooltip on every chart/card: “Source, Fetched on, As-of month”.

---

## “Later, if we ever add keys” (clean upgrade path)

* Drop in a `comtrade_client.py` (keyed), keeping the same `load_trade_series()` interface used by your ETL.
* Toggle with `USE_KEYLESS_ONLY=false`; show “Connect UN Comtrade” in `/settings`.
* Keep your **local cache** and **backfill** logic identical so the UI doesn’t change.

---

## Bottom line

* **Yes**, you can ship the MVP **without any API keys**:

  * Tariffs (HTS): ✅ keyless, official.
  * Sanctions (OFAC): ✅ keyless, official.
  * Trade trends: ✅ keyless **if** you accept user uploads (best) or slower/less reliable public dumps.
* If you later want live, comprehensive market benchmarking, make **UN Comtrade API** a pluggable enhancement.


Yes – at least for the MVP, you can avoid API keys entirely by leaning on publicly available datasets and user‑provided data.  The U.S. Harmonized Tariff Schedule is published as a downloadable CSV/JSON dataset; it provides the current year’s tariff rates and statistical categories for all merchandise and doesn’t require any key.  OFAC’s sanctions lists are also freely downloadable in CSV/JSON form, so you can import and fuzz‑match supplier names without relying on their web search tool.

The trade‑trend feature is where a key makes life easier: UN Comtrade’s API provides curated trade data and requires a key, but if you want to avoid that dependency you can either (a) ask customers to upload their own shipment/customs CSVs and plot trends from that, or (b) scrape publicly available bulk downloads (where permitted) and accept slower refresh times and limited coverage.  So the answer is **yes**, but you should be aware that going completely keyless limits how fresh or comprehensive your global trade indicators can be.
