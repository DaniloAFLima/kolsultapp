# KonsultApp

**A hiring-verified consulting, staffing & direct-employer radar covering Sweden's 4 main tech & engineering hubs: Greater Gothenburg, Stockholm, Malmö & Skåne, and Linköping & Östergötland.**

Built for tech, data, engineering, industrial, and operations professionals—especially international and English-speaking candidates—navigating the Swedish job market. Rather than acting as a generic job board, KonsultApp answers three practical questions at a glance:

1. **Who is actually hiring right now?** Toggle cleanly between **`Consultancies & Staffing`** (`197` firms · `3,276` live roles) and private **`Direct Employers`** (`259` firms · `1,139` live roles), ranked and filtered by live and 90-day Platsbanken job-ad volume plus curated flagship consultancies and brokers.
2. **Which hiring model does each employer operate?** Every firm is displayed with clear English taxonomy labels: **`Consulting Firm`** (`Konsultbolag`), **`Staffing & Recruiting`** (`Bemanning`), **`Consultant Broker`** (`Konsultmäklare`), **`Consulting & Staffing`** (`Hybrid`), or **`Direct Employer`** (private end-client companies, strictly excluding public-sector entities, K-12 schools, healthcare clinics, and telemarketing/field-sales).
3. **Can you apply in English—and straight on the company portal?** Deterministic `EN` vs. `SV` language detection computes each employer's real 90-day English-language hiring ratio, translates Swedish role areas into English, routes posting clicks directly to the employer's ATS/application URL or careers page (`Platsbanken ↗` kept as a secondary link), and offers 1-click Google Translate links on Swedish ads.

> Brand strings, taxonomy definitions, and multi-hub scopes live in [`config/appConfig.json`](./config/appConfig.json) and [`config/regions.json`](./config/regions.json), enabling single-line rebranding across backend metadata, page titles, headers, and modals.

---

## Key Features

- **Two-Tab Employer Mode (`?mode=consultancies|direct`) & Multi-Hub Switching (`?region=`):** Switch seamlessly between **`Consultancies & Staffing`** (default) and private **`Direct Employers`**, and filter across **`Greater Gothenburg`** (default), **`Stockholm`**, **`Malmö & Skåne`**, **`Linköping & Östergötland`**, and **`All 4 Hubs`**. Active mode, hub, facets, sorting, and open company drawers stay synced to the URL query string; consultancy-only facets (`Firm Type`, registry badges) hide automatically in `Direct Employers` mode.
- **Direct ATS Routing & Posting Freshness Guards:** Clicking a posting in the Company Detail Drawer opens the company's direct **`application_url`** (employer ATS/job page) first, falling back to **`careers_url` / `website_url`** and finally Platsbanken (with a subtle **`Platsbanken ↗`** secondary link when different). Past-deadline ads (`date(application_deadline_at) < date('now')`) and removed listings are automatically filtered out and deactivated on `--refresh-jobtech`.
- **Hiring-Verified Language Signals:** Combines active and 90-day JobTech / Platsbanken postings, English-language share (`% EN`), translated Top 90d Hiring Role Areas, and an **`English only`** drawer toggle. Curated major consultancies and brokers that rarely post on Platsbanken display honest **`Career site`** / **`Broker portal`** badges rather than misleading `0 live` counts.
- **Zero-Duplicate National Deduplication:** Companies are strictly deduplicated by their canonical 10-digit Luhn-validated Swedish *organisationsnummer* (`org_nr`, formatted `XXXXXX-XXXX` only in the UI), while job postings, English ratios, and Market Pulse KPIs are scoped dynamically per selected hub via SQLite (`company_regions`).
- **Registry Trust Verification:** Cross-references exact `org_nr` identifiers against cached **Almega Kompetensföretagen** and **Innovationsföretagen** registries plus extracted *kollektivavtal* evidence.
- **GDPR-Conscious Design:** Zero user accounts, zero login flows, and zero scraping or storage of personal recruiter emails or phone numbers. Company drawers provide direct **Allabolag**, **LinkedIn Hub Search**, and **LinkedIn Recruiters** shortcuts instead.
- **Personal Shortlist:** Save target companies, track application status (`To Review`, `Contacted`, `Applied`) and notes in browser `localStorage`, and export your filtered shortlist to CSV.

---

## Verified Coverage Snapshot

Current snapshot stored in SQLite across Sweden's 4 tech & engineering hubs (**`456` unique verified employers** across **`4,415` live roles** and **`17,979` stored 90-day postings**: `80` `Consulting Firm`, `63` `Staffing & Recruiting`, `49` `Consulting & Staffing`, `5` `Consultant Broker`, and `259` `Direct Employer`):

| Hub (`region_id`) | Consultancies & Staffing (Firms / Live Roles / ≥50% EN) | Direct Employers (Firms / Live Roles / ≥50% EN) |
|:---|---:|---:|
| **Greater Gothenburg** (`gothenburg`, default) | 91 / 820 / 20 | 76 / 212 / 33 |
| **Stockholm** (`stockholm`) | 85 / 1,422 / 5 | 77 / 424 / 43 |
| **Malmö & Skåne** (`malmo_skane`) | 77 / 480 / 9 | 96 / 238 / 32 |
| **Linköping & Östergötland** (`linkoping_ostergotland`) | 83 / 554 / 3 | 49 / 265 / 9 |
| **All 4 Hubs** (`all`, deduplicated by `org_nr`) | **197 / 3,276 / 27** | **259 / 1,139 / 104** |

---

## Architecture & Tech Stack

- **Backend & API:** Python, **FastAPI**, Uvicorn, Pydantic v2 (`backend/app/api/v1/`)
- **Database:** **SQLite** (WAL mode + strict `CHECK` / foreign-key constraints) with normalized `companies`, `company_regions`, `job_postings`, `enrichments`, `company_verticals`, and `company_seniorities` tables (`backend/app/db/`)
- **Data & Enrichment Pipeline:** **JobTech Dev Search & Historical APIs**, Almega / Innovationsföretagen registry matching, deterministic `EN`/`SV` classifier, and **Gemini** structured enrichment (`v1.0` for consultancies & `v1.0-direct` for private direct employers) with SHA-256 disk/SQLite caching so national firms already enriched incur zero duplicate LLM calls (`backend/app/etl/`)
- **Frontend:** **React 19**, **TypeScript**, **Vite**, **Tailwind CSS v4**, Lucide icons (`frontend/src/`)
- **Testing & QA:** **Pytest** (`tests/`) + **Playwright** (`e2e/`)

### Verified Quality & Performance Metrics
- **Automated Test Suite (`pytest`):** `27 / 27` tests passing (unit invariants, strict public-sector & non-target exclusion rules, direct application-URL validation, posting freshness guards, multi-hub SQLite deduplication, `?region=` & `?mode=` API contract tests, SQLite audits, brand centralization, and repo hygiene).
- **API Latency:** `< 12 ms` p95 (`8.86 ms` p50 · `11.95 ms` p95 across live TestClient queries).
- **Language Audit & E2E QA:** `16 / 16` (`100%`) agreement on stratified `EN`/`SV` posting audit; Playwright desktop (`1440×900`, `19/19` checks) and mobile (`390×844`, `4/4` checks) verification plus single-line rebrand test documented in [`docs/qa/phase-4-qa-audit-report.md`](./docs/qa/phase-4-qa-audit-report.md).
- **Zero Duplicate `org_nr`s:** Verified across single-hub, `Direct Employers`, and `All 4 Hubs` queries.

---

## Local Quick Start & Weekly Maintenance

### Prerequisites
- **Python 3.11+** with a virtual environment at `.venv\` and backend dependencies installed (`pip install -e backend[dev]`)
- **Node.js 18+** with frontend packages installed (`npm.cmd install` inside `frontend\`)
- **SQLite database** populated under `data\local\` (optional `.env` with `GEMINI_API_KEY` copied from `.env.example` when enriching newly discovered firms)

### 1-Click Windows Launch & Weekly Refresh
- **Start App (`start-konsultapp.bat`):** Double-click at the repository root to open the FastAPI (`127.0.0.1:8000`) and Vite (`localhost:5173`) terminal windows and open `http://localhost:5173` automatically. Close both windows to stop the servers cleanly.
- **Weekly Data Refresh (`refresh-data.bat`):** Double-click to run `python -m app.etl.pipeline --regions all --include-direct --refresh-jobtech`, pulling fresh live and 90-day ads across both Consultancies & Staffing and Direct Employers in all 4 hubs (and deactivating removed/expired postings) while reusing cached LLM enrichments.

### Manual CLI Commands

```powershell
# 1. Start FastAPI backend
.\.venv\Scripts\uvicorn.exe app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --reload

# 2. Start Vite frontend (new terminal)
npm.cmd --prefix frontend run dev -- --host localhost --port 5173

# 3. Preview new firms in JobTech without LLM calls (cost check)
.\.venv\Scripts\python.exe -m app.etl.pipeline --regions all --include-direct --discover-only

# 4. Preview only new private Direct Employers (cost check)
.\.venv\Scripts\python.exe -m app.etl.pipeline --regions all --direct-only --discover-only

# 5. Refresh live & 90d JobTech postings across all 4 hubs (both tabs)
.\.venv\Scripts\python.exe -m app.etl.pipeline --regions all --include-direct --refresh-jobtech

# 6. TypeScript check & production build
npm.cmd --prefix frontend run build

# 7. Run full automated test suite
.\.venv\Scripts\pytest.exe tests/ -v
```

### Repository Layout

```text
├── backend/
│   └── app/
│       ├── api/v1/          # FastAPI routes (/meta, /companies, /companies/{org_nr}) & schemas
│       ├── core/            # Canonical 10-digit Luhn org_nr validator, disk cache, role translations
│       ├── db/              # schema.sql, WAL SQLite session migrations, multi-region repository
│       ├── enrichment/      # Deterministic EN/SV detector, Gemini classifier & Pydantic schemas
│       └── etl/             # JobTech client, eligibility filters, Almega matchers, multi-hub pipeline
├── config/                  # appConfig.json (brand & taxonomy) + regions.json (4 Swedish hubs)
├── data/seeds/              # Auditable curated Greater Gothenburg flagship & broker seed JSON
├── docs/                    # OpenAPI v1 spec, JobTech validation report, Phase 4 QA report & screenshots
├── e2e/                     # Playwright desktop/mobile browser & single-line rebrand verification
├── frontend/                # React 19 + TypeScript + Vite + Tailwind v4 directory application
├── tests/                   # Pytest unit, SQLite audit, Phase 4 QA, and Phase 5 multi-region suites
├── refresh-data.bat         # Windows 1-click weekly multi-hub JobTech refresh script
└── start-konsultapp.bat     # Windows 1-click FastAPI + Vite launcher
```
