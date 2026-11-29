# Swedish Tech & Engineering Consultancy & Broker Radar

A candidate-first web directory of active consulting, staffing, and consulting broker firms across Sweden's 4 main tech & engineering hubs — **Greater Gothenburg** (default), **Stockholm**, **Malmö & Skåne**, and **Linköping & Östergötland** (plus an **All 4 Hubs** aggregate view) — built for local and international tech, engineering, data, and operations professionals navigating the Swedish job market.

> Brand copy and canonical taxonomy enums live in [`config/appConfig.json`](./config/appConfig.json), and multi-hub geographic scopes live in [`config/regions.json`](./config/regions.json), enabling single-line rebranding across backend metadata, page titles, headers, and modals.

---

## Core Capabilities

- **Canonical Organization Keying (Zero Cross-Hub Duplicates):** Every firm (**`197`** deduplicated verified companies across **All 4 Hubs** — `91` in Greater Gothenburg, `85` in Stockholm, `77` in Malmö & Skåne, `83` in Linköping & Östergötland) is normalized and keyed by its 10-digit Luhn-validated Swedish `organisationsnummer` (`org_nr`), formatted as `XXXXXX-XXXX` only at display time.
- **Swedish Market Model Taxonomy:** Distinguishes `Konsultbolag` (consultancies), `Bemanning` (staffing/leasing), `Konsultmäklare` (consulting brokers), and `Hybrid` firms with grounded rationale and verbatim evidence quotes.
- **Hub-Scoped Live + 90-Day Platsbanken Hiring Signal & English Ratio:** Combines active and 90-day historical ads from JobTech Dev (**`3,276`** live roles and **`27`** firms with `>=50%` English-language postings across all 4 hubs; `820` live roles in Greater Gothenburg), deterministic `EN`/`SV` detection, English-translated role areas, `EN`-first posting lists with an **English only** toggle, and 1-click Google Translate links for Swedish postings.
- **Honest Radar Coverage for Flagships:** Separates direct Platsbanken-tracked firms from curated Greater Gothenburg consultancies and brokers (`Career site` / `Broker portal` badges) seeded in [`data/seeds/curated_flagships.json`](./data/seeds/curated_flagships.json) instead of reporting misleading `0 live` counts.
- **Registry Trust Verification:** Matches canonical 10-digit `org_nr` identifiers against Almega (`Kompetensföretagen Authorized`, `Innovationsföretagen`) records and extracted *kollektivavtal* evidence.
- **GDPR-Conscious & Account-Free:** Zero user accounts, zero login flows, and zero stored personal recruiter contacts — provides 1-click Allabolag and hub-aware LinkedIn / LinkedIn Recruiter search shortcuts alongside a local-only browser Shortlist (`localStorage`) with CSV export.

---

## Tech Stack

- **Backend & ETL:** Python 3.12+, FastAPI, Uvicorn, Pydantic v2, SQLite (WAL mode), JobTech Dev API, cached Gemini enrichment
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS v4, Lucide icons
- **Testing & QA:** Pytest (`tests/unit/`, `tests/audit/`, `tests/api/`), Playwright (`e2e/`)

---

## Verified QA & Performance Metrics

Measured against live local SQLite + FastAPI + Vite (see [`docs/qa/phase-4-qa-audit-report.md`](./docs/qa/phase-4-qa-audit-report.md)):

- **Automated Test Suite (`pytest`):** `21 / 21` tests passing (unit invariants, multi-hub SQLite deduplication & `?region=` API contract tests, SQLite integrity audits, brand centralization, repo hygiene).
- **API Latency (30 live TestClient requests):** `8.86 ms` p50 · `11.95 ms` p95 (`<12 ms p95`) · `16.38 ms` max.
- **Stratified `EN`/`SV` Language Audit:** `16 / 16` (`100.0%`) agreement across distinct firms.
- **Playwright Live Browser QA:** `19 / 19` Desktop (`1440×900`) and `4 / 4` Mobile (`390×844`) checks passing with zero app console/network errors, plus live single-line rebrand verification.

---

## Local Quick Start (Windows)

### Prerequisites
- Python virtual environment at `.venv\` with backend packages installed
- Node dependencies installed in `frontend\node_modules\` (`npm.cmd install` inside `frontend\`)
- Local SQLite database populated under `data\local\` (or copy `.env.example` to `.env` before running the ETL)

### 1-Click Launch
Double-click **`start-konsultapp.bat`** at the repository root. It opens two titled terminal windows:
1. FastAPI backend on `http://127.0.0.1:8000`
2. Vite dev server on `http://localhost:5173`

After ~3 seconds, `http://localhost:5173` opens in your default browser. Close both terminal windows to stop the servers cleanly.

### Weekly Data Refresh (Optional)
Double-click **`refresh-data.bat`** to pull fresh live and 90-day JobTech/Platsbanken postings across all 4 Swedish hubs and recompute regional company metrics in SQLite while reusing cached LLM enrichments.

### Manual CLI Commands

```powershell
# Run Backend API
.\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload

# Run Frontend Dev Server
npm.cmd --prefix frontend run dev -- --host localhost --port 5173

# Refresh All 4 Hubs (JobTech/Platsbanken Data)
.\.venv\Scripts\python.exe -m app.etl.pipeline --regions all --refresh-jobtech

# TypeScript Check & Production Build
npm.cmd --prefix frontend run build

# Run Automated Test Suite
.\.venv\Scripts\pytest.exe tests/ -v
```

---

## Repository Layout

- `config/` — `appConfig.json` (brand copy & canonical taxonomy) and `regions.json` (4 Swedish hubs + `All 4 Hubs` scope)
- `backend/app/` — FastAPI v1 routes, SQLite repository/schema, JobTech & registry ETL, enrichment & language modules
- `frontend/src/` — Faceted directory UI, URL-synced filter state, local shortlist tracker, detail drawer
- `data/seeds/` — Auditable curated Greater Gothenburg flagship & broker seed (`curated_flagships.json`)
- `tests/` & `e2e/` — Unit, SQLite audit, API contract, and Playwright live browser verification suites
- `docs/` — OpenAPI v1 spec, Phase 1 data validation, and Phase 4 QA audit report + screenshots
