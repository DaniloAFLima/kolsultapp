# System Architecture, Schema & API Contract (`@cto`)

> **Brand Centralization Invariant:** Editing `"name": "KonsultApp"` on line 4 of [`config/appConfig.json`](../../config/appConfig.json) is the sole change required to rebrand the entire platform across Python ETL, FastAPI OpenAPI metadata, HTTP User-Agent headers, Vite HTML `<head>` tags, and React UI components.

---

## 1. Proposed Repository Folder Structure

```text
kolsultapp/
├── AGENTS.md                                  # Virtual engineering organization charter & invariants
├── .gitignore                                 # Blocks .env*, *.db*, data/{raw,cache,local}/, .venv/, node_modules/
├── .env.example                               # Safe environment template (no secrets)
├── config/                                    # [Owner: @cto] Single source of truth
│   ├── appConfig.json                         # Brand, VGR/Gothenburg scope (14 / 1480), canonical taxonomy
│   └── appConfig.schema.json                  # Draft 2020-12 JSON Schema validation contract
├── backend/
│   ├── pyproject.toml                         # Python 3.12+, FastAPI, Pydantic v2, SQLAlchemy 2.0, httpx, trafilatura
│   └── app/
│       ├── main.py                            # FastAPI lifespan, CORS, /api/v1 router mount
│       ├── config.py                          # Pydantic v2 loader for ../../config/appConfig.json + env settings
│       ├── core/
│       │   ├── org_nr.py                      # normalize_org_nr(), Luhn check, OrgNr Annotated Pydantic type
│       │   └── cache.py                       # Content-addressed SHA-256 disk cache helper
│       ├── db/                                # [Owner: @dev-backend]
│       │   ├── schema.sql                     # Portable SQLite / PostgreSQL DDL
│       │   ├── session.py                     # Engine factory (SQLite WAL + FK pragmas / PostgreSQL pool)
│       │   └── repository.py                  # Parameterized SQL queries & disjunctive facet counters
│       ├── enrichment/                        # [Owner: @research-enrichment]
│       │   ├── schemas.py                     # Strict Pydantic v2 (extra="forbid") LLM extraction contracts
│       │   ├── prompts.py                     # Versioned zero-hallucination system prompts
│       │   ├── language.py                    # Deterministic EN vs SV job ad classifier (0 LLM tokens)
│       │   └── classifier.py                  # Cached structured-output extractor + provenance builder
│       ├── etl/                               # [Owner: @dev-backend]
│       │   ├── pipeline.py                    # CLI: ingest -> normalize -> deduplicate -> filter -> enrich -> store
│       │   ├── jobtech.py                     # JobTech API inverted discovery (county=14, municipality=1480)
│       │   ├── registries.py                  # Almega Kompetensföretagen & Innovationsföretagen matchers
│       │   └── eligibility.py                 # Solo-AB & direct non-consulting employer exclusion rules
│       └── api/                               # [Owner: @dev-backend]
│           └── v1/
│               ├── router.py
│               ├── schemas.py                 # OpenAPI response & query models
│               ├── meta.py                    # GET /api/v1/meta
│               └── companies.py               # GET /api/v1/companies, GET /api/v1/companies/{org_nr}
├── frontend/                                  # [Owner: @dev-frontend]
│   ├── package.json
│   ├── tsconfig.json                          # resolveJsonModule: true, paths: { "@config/*": ["../config/*"] }
│   ├── vite.config.ts                         # server.fs.allow: ['..'] + transformIndexHtml meta injection
│   ├── index.html                             # Zero hardcoded brand strings; injected from appConfig.json
│   └── src/
│       ├── index.css                          # Scandinavian SaaS CSS custom properties & tabular-nums
│       ├── config/appConfig.ts                # Typed wrapper over ../../../config/appConfig.json
│       ├── api/{types.ts,client.ts}           # Typed API client with AbortController cancellation
│       ├── hooks/useDirectoryUrlState.ts      # URLSearchParams state + popstate synchronization
│       └── components/                        # Header, FilterSidebar, MobileFilterDrawer, ActiveFilterBar,
│                                              # CompanyCard, EnglishMeter, CompanyDetailDrawer, EmptyState
├── scripts/research/                          # [Owner: @research-data] Phase 1 live JobTech & SNI validation scripts
├── data/
│   ├── seeds/                                 # Tracked static allow/blocklists (SNI codes, public-sector prefixes)
│   ├── local/                                 # [GITIGNORED] konsultapp.db (+ -wal, -shm)
│   ├── cache/                                 # [GITIGNORED] jobtech/, registries/, web_pages/, enrichment/
│   └── raw/                                   # [GITIGNORED] Exploratory API snapshots
├── docs/
│   ├── architecture/                          # [Owner: @cto] Architecture, DDL, OpenAPI specs
│   ├── roadmap/                               # [Owner: @pm] Phase plans, gates, handoff logs
│   └── research/                              # [Owner: @research-data] Empirical VGR JobTech & SNI audit reports
├── tests/                                     # [Owner: @qa] pytest suite (unit/, api/, audit/)
├── e2e/                                       # [Owner: @qa] Playwright real-browser checks (1440x900 & 390x844)
└── .agents/                                   # Role charters, governance rules, frontend-ux-ui-craft skill
```

---

## 2. Pragmatic Stack & Cost-Control Design

- **Backend & ETL:** Python 3.12 + FastAPI + Pydantic v2 + SQLite 3 (`PRAGMA journal_mode = WAL; PRAGMA foreign_keys = ON;`).
- **Zero-Friction PostgreSQL Portability:** Pure ANSI DDL (`TEXT`, `INTEGER`, `REAL`, `BOOLEAN`, ISO-8601 UTC strings, ANSI `ltrim()` digit checks) plus normalized M:N facet projection tables (`company_verticals`, `company_seniorities`) eliminate SQLite-specific `json_each()` queries. Migrating to PostgreSQL requires changing only `DATABASE_URL`.
- **Frontend:** React + TypeScript + Vite + Tailwind CSS governed by [`.agents/skills/frontend-ux-ui-craft/SKILL.md`](../../.agents/skills/frontend-ux-ui-craft/SKILL.md).
- **Token & Operating Cost Controls:**
  1. **Inverted Discovery (\$0 LLM cost):** Start from active/90d JobTech postings in Västra Götaland (`14`) / Göteborg (`1480`) grouped by `org_nr` to ignore dormant and 1-person solo ABs upfront.
  2. **Deterministic Language Detection (\$0 LLM cost):** Classify `en` vs `sv` postings algorithmically (JobTech metadata cross-checked against Swedish/English stopword density).
  3. **Content-Addressed Enrichment Cache:** Strip boilerplate (`<= 3,500` web tokens + `<= 1,500` ad sample tokens) and cache structured Pydantic outputs by `sha256(org_nr + stripped_text_sha256 + prompt_version + schema_version)` in `data/cache/enrichment/`. Enriching 50–150 firms costs `< $0.15` cold and `$0.00` on re-runs.

---

## 3. Initial Normalized Database Schema (`companies`, `job_postings`, `enrichments` + Facet Tables)

Canonical key invariant: `org_nr` is stripped of hyphens/spaces and `16` century prefixes, validated via Swedish legal-entity group digit (`>= 2`) and 10-digit Luhn check, and constrained to `^[0-9]{10}$`.

```sql
-- 1. Core Company Directory & Rollup Metrics
CREATE TABLE IF NOT EXISTS companies (
    org_nr                          TEXT PRIMARY KEY,
    legal_name                      TEXT NOT NULL,
    display_name                    TEXT NOT NULL,

    -- Directory Eligibility & Noise Exclusion (1-person ABs / direct OEMs / public sector)
    is_directory_eligible           BOOLEAN NOT NULL DEFAULT FALSE,
    eligibility_status              TEXT NOT NULL DEFAULT 'pending_review'
        CHECK (eligibility_status IN (
            'eligible',
            'excluded_direct_employer',
            'excluded_solo_ab',
            'excluded_out_of_scope',
            'pending_review'
        )),
    exclusion_reason                TEXT,

    -- Canonical Swedish Consulting Market Classification (NULL if unverified)
    company_model                   TEXT
        CHECK (company_model IS NULL OR company_model IN (
            'Konsultbolag', 'Bemanning', 'Konsultmäklare', 'Hybrid'
        )),
    summary_en                      TEXT,

    -- Corporate & Geographic Metadata
    sni_primary_code                TEXT,
    sni_primary_label               TEXT,
    hq_municipality                 TEXT,
    has_gothenburg_office           BOOLEAN NOT NULL DEFAULT TRUE,
    website_url                     TEXT,
    careers_url                     TEXT,

    -- Verified Trust & Collective Agreement Badges
    has_almega_kompetensforetagen   BOOLEAN NOT NULL DEFAULT FALSE,
    has_innovationsforetagen        BOOLEAN NOT NULL DEFAULT FALSE,
    has_kollektivavtal              BOOLEAN NOT NULL DEFAULT FALSE,
    almega_verified_at              TEXT,
    trust_source_url                TEXT,

    -- Deterministic Language Barrier Rollup (NULL pct when sampled_ads_count = 0)
    sampled_ads_count               INTEGER NOT NULL DEFAULT 0 CHECK (sampled_ads_count >= 0),
    english_ads_count               INTEGER NOT NULL DEFAULT 0 CHECK (english_ads_count >= 0),
    swedish_ads_count               INTEGER NOT NULL DEFAULT 0 CHECK (swedish_ads_count >= 0),
    other_lang_ads_count            INTEGER NOT NULL DEFAULT 0 CHECK (other_lang_ads_count >= 0),
    english_ratio_pct               REAL
        CHECK (english_ratio_pct IS NULL OR (english_ratio_pct >= 0.0 AND english_ratio_pct <= 100.0)),

    -- Active Gothenburg (1480) / Västra Götaland (14) Hiring Pulse & 90d Trend
    active_vgr_roles_count          INTEGER NOT NULL DEFAULT 0 CHECK (active_vgr_roles_count >= 0),
    active_gbg_roles_count          INTEGER NOT NULL DEFAULT 0 CHECK (active_gbg_roles_count >= 0),
    roles_posted_30d_count          INTEGER NOT NULL DEFAULT 0 CHECK (roles_posted_30d_count >= 0),
    roles_posted_90d_count          INTEGER NOT NULL DEFAULT 0 CHECK (roles_posted_90d_count >= 0),
    hiring_trend_90d                TEXT NOT NULL DEFAULT 'inactive'
        CHECK (hiring_trend_90d IN ('surging', 'steady', 'cooling', 'inactive')),

    first_seen_at                   TEXT NOT NULL,
    updated_at                      TEXT NOT NULL,

    CONSTRAINT chk_companies_org_nr_10digits
        CHECK (length(org_nr) = 10 AND ltrim(org_nr, '0123456789') = ''),
    CONSTRAINT chk_companies_zero_sample_honesty
        CHECK (
            (sampled_ads_count = 0 AND english_ratio_pct IS NULL)
            OR (sampled_ads_count > 0 AND english_ratio_pct IS NOT NULL)
        ),
    CONSTRAINT chk_companies_lang_sum
        CHECK (english_ads_count + swedish_ads_count + other_lang_ads_count = sampled_ads_count)
);

-- 2. JobTech Platsbanken Postings (Scoped to County 14 / Municipality 1480)
CREATE TABLE IF NOT EXISTS job_postings (
    ad_id                           TEXT PRIMARY KEY,
    org_nr                          TEXT NOT NULL
        REFERENCES companies(org_nr) ON DELETE CASCADE,
    headline                        TEXT NOT NULL,
    description_snippet             TEXT,
    detected_language               TEXT NOT NULL
        CHECK (detected_language IN ('en', 'sv', 'other')),
    language_confidence             REAL NOT NULL DEFAULT 1.0
        CHECK (language_confidence >= 0.0 AND language_confidence <= 1.0),
    county_code                     TEXT NOT NULL,
    municipality_code               TEXT,
    municipality_name               TEXT,
    occupation_label                TEXT,
    number_of_vacancies             INTEGER NOT NULL DEFAULT 1 CHECK (number_of_vacancies >= 1),
    application_url                 TEXT,
    source_url                      TEXT NOT NULL,
    published_at                    TEXT NOT NULL,
    application_deadline_at         TEXT,
    removed_at                      TEXT,
    is_active                       BOOLEAN NOT NULL DEFAULT TRUE,
    ingested_at                     TEXT NOT NULL,

    CONSTRAINT chk_job_postings_org_nr_10digits
        CHECK (length(org_nr) = 10 AND ltrim(org_nr, '0123456789') = '')
);

-- 3. Source-Grounded Enrichment & Classifier Provenance (1:1 Canonical Latest per org_nr)
CREATE TABLE IF NOT EXISTS enrichments (
    org_nr                          TEXT PRIMARY KEY
        REFERENCES companies(org_nr) ON DELETE CASCADE,
    is_consulting_or_staffing       BOOLEAN,
    company_model                   TEXT
        CHECK (company_model IS NULL OR company_model IN (
            'Konsultbolag', 'Bemanning', 'Konsultmäklare', 'Hybrid'
        )),
    classification_confidence       REAL NOT NULL DEFAULT 0.0
        CHECK (classification_confidence >= 0.0 AND classification_confidence <= 1.0),
    summary_en                      TEXT,
    model_rationale_en              TEXT,
    evidence_quotes_json            TEXT NOT NULL DEFAULT '[]',
    verticals_json                  TEXT NOT NULL DEFAULT '[]',
    seniority_profiles_json         TEXT NOT NULL DEFAULT '[]',
    extracted_careers_url           TEXT,
    kollektivavtal_signal           BOOLEAN,
    kollektivavtal_evidence         TEXT,
    source_urls_json                TEXT NOT NULL DEFAULT '[]',
    input_content_sha256            TEXT NOT NULL CHECK (length(input_content_sha256) = 64),
    prompt_version                  TEXT NOT NULL,
    schema_version                  TEXT NOT NULL,
    llm_model                       TEXT,
    enriched_at                     TEXT NOT NULL,

    CONSTRAINT chk_enrichments_org_nr_10digits
        CHECK (length(org_nr) = 10 AND ltrim(org_nr, '0123456789') = '')
);

-- 4. Normalized M:N Facet Projection Tables (ANSI SQL Facet Filtering & Disjunctive Counting)
CREATE TABLE IF NOT EXISTS company_verticals (
    org_nr                          TEXT NOT NULL
        REFERENCES companies(org_nr) ON DELETE CASCADE,
    vertical                        TEXT NOT NULL
        CHECK (vertical IN (
            'Automotive/Mobility',
            'Industrial/Manufacturing',
            'IT/Data/AI',
            'Energy/GreenTech',
            'MedTech/Life Sciences',
            'Finance',
            'Public Sector'
        )),
    PRIMARY KEY (org_nr, vertical),
    CONSTRAINT chk_cv_org_nr_10digits
        CHECK (length(org_nr) = 10 AND ltrim(org_nr, '0123456789') = '')
);

CREATE TABLE IF NOT EXISTS company_seniorities (
    org_nr                          TEXT NOT NULL
        REFERENCES companies(org_nr) ON DELETE CASCADE,
    seniority                       TEXT NOT NULL
        CHECK (seniority IN ('Junior/Graduate-friendly', 'Mid-level', 'Senior/Interim')),
    PRIMARY KEY (org_nr, seniority),
    CONSTRAINT chk_cs_org_nr_10digits
        CHECK (length(org_nr) = 10 AND ltrim(org_nr, '0123456789') = '')
);

CREATE INDEX IF NOT EXISTS idx_companies_dir_jobs
    ON companies (is_directory_eligible, active_vgr_roles_count DESC, display_name ASC);
CREATE INDEX IF NOT EXISTS idx_companies_dir_english
    ON companies (is_directory_eligible, english_ratio_pct DESC, sampled_ads_count DESC);
CREATE INDEX IF NOT EXISTS idx_companies_dir_model
    ON companies (is_directory_eligible, company_model);
CREATE INDEX IF NOT EXISTS idx_job_postings_org_active_pub
    ON job_postings (org_nr, is_active, published_at DESC);
CREATE INDEX IF NOT EXISTS idx_job_postings_org_lang
    ON job_postings (org_nr, detected_language);
CREATE INDEX IF NOT EXISTS idx_company_verticals_lookup
    ON company_verticals (vertical, org_nr);
CREATE INDEX IF NOT EXISTS idx_company_seniorities_lookup
    ON company_seniorities (seniority, org_nr);
```

---

## 4. REST API Contract Summary (`/api/v1`)

1. **`GET /api/v1/meta`** — Returns interpolated `brand` strings from `config/appConfig.json`, Gothenburg/VGR `scope`, canonical `taxonomy` definitions, and `datasetStats` (`totalEligibleCompanies`, `activelyHiringCompanies`, `totalActiveVgrRoles`, `lastUpdatedAt`).
2. **`GET /api/v1/companies`** — Paginated directory search (`q`, `model`, `min_en`, `active`, `vertical`, `seniority`, `trust`, `sort`, `page`, `page_size`) returning `items` plus live disjunctive (**exclude-own-facet**) `facets` counters (`p95 < 50ms`).
3. **`GET /api/v1/companies/{org_nr}`** — Validates `^[0-9]{10}$` path parameter and returns complete profile, SNI code, Almega/*Kollektivavtal* provenance, classification rationale + verbatim evidence quotes, language breakdown, and up to 10 active Gothenburg/VGR postings for the slide-over detail drawer.
