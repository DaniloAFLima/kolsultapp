# Phased Delivery & Milestone Plan (`@pm`)

## 1. Branch Flow & Gate Governance

Direct commits to `main` are prohibited. Each phase runs on a dedicated branch cut from the approved predecessor gate:

```text
main (protected)
 └── phase-0-setup                 [STOP GATE: Mandatory User Review & Approval]
      └── phase-1-jobtech-validation     [Gate 1: Empirical VGR Data, SNI & Language Audit]
           └── phase-2-enrichment        [Gate 2: 30–50 Enriched Gothenburg Firms in SQLite]
                └── phase-3-mvp-app      [Gate 3: FastAPI + Craft-Compliant React MVP]
                     └── phase-4-qa-audit    [Gate 4: Data, Pytest & Desktop/Mobile Browser Audit]
```

---

## 2. Milestones, Roles, Parallelism & Definition of Done

### Phase 1: Live JobTech Discovery & Market Signal Validation (`phase-1-jobtech-validation`)
- **Goal:** Validate the inverted employer discovery strategy against live Arbetsförmedlingen JobTech APIs (`county=14` Västra Götaland / `municipality=1480` Göteborg, active pool + 90-day historical window check) to quantify data volume, direct-employer/solo-AB noise, and real English vs. Swedish job ad ratios.
- **Orchestration:**
  - **Parallel:** `@research-data` (`scripts/research/`, `docs/research/`) runs live JobTech + SNI/Almega probes while `@research-enrichment` (`backend/app/enrichment/`) authors strict Pydantic v2 (`extra="forbid"`) schemas and the deterministic `EN`/`SV` ad detector.
  - **Sequential:** `@cto` reviews empirical findings and locks final Phase 2 SQLite DDL + noise exclusion rules.
- **Definition of Done:**
  1. Reproducible CLI validation script in `scripts/research/` caching raw responses in gitignored `data/cache/`.
  2. Empirical report in `docs/research/` quantifying total VGR ads, unique normalized 10-digit `org_nr` employers, direct-employer/solo-AB noise rate, and `EN` vs. `SV` detection accuracy.
  3. Pydantic v2 enrichment schema validated against `>= 5` sample Gothenburg firms without hallucinated fields.

---

### Phase 2: Data Pipeline, Almega Matching & Cached AI Enrichment (`phase-2-enrichment`)
- **Goal:** Build the idempotent SQLite pipeline (`WAL` mode), link SNI + Almega (*Kompetensföretagen* & *Innovationsföretagen*) registries, and enrich an initial batch of **30–50 active Gothenburg consulting, staffing, and broker firms**.
- **Orchestration:**
  - **Parallel Step 1:** `@dev-backend` implements `backend/app/db/` while `@research-data` (`scripts/research/`) finalizes Almega/SNI matchers and `@research-enrichment` (`backend/app/enrichment/`) finalizes the content-addressed `SHA-256` web + LLM classifier.
  - **Sequential Step 2:** `@dev-backend` wires `backend/app/etl/` (`ingest -> normalize -> deduplicate -> filter -> enrich -> store`) and executes the 30–50 Gothenburg firm batch.
  - **Parallel Step 3:** `@qa` audits the SQLite dataset (`tests/`) while `@cto` freezes the OpenAPI v1 spec (`docs/architecture/`).
- **Definition of Done:**
  1. `data/local/konsultapp.db` (gitignored) holds **30–50 verified Gothenburg/VGR firms** (`is_directory_eligible = TRUE`), zero direct OEM/public-sector employers, and zero 1-person solo ABs.
  2. 100% of `org_nr` keys across all tables match `^[0-9]{10}$` with Luhn check and `PRAGMA foreign_keys = ON`.
  3. Re-running ETL is idempotent (`0` duplicate rows, `0` new LLM calls on unchanged cached inputs).
  4. Almega/*Innovationsföretagen* trust badges and deterministic `EN`/`SV` counts verified on real postings.

---

### Phase 3: Backend API & Scandinavian SaaS Frontend MVP (`phase-3-mvp-app`)
- **Goal:** Ship the `< 50ms` p95 FastAPI backend and the React + TypeScript + Vite + Tailwind frontend implementing `frontend-ux-ui-craft` and centralized `config/appConfig.json`.
- **Orchestration:**
  - **100% Parallel Build:** `@dev-backend` (`backend/app/api/`) and `@dev-frontend` (`frontend/`) build concurrently against the frozen OpenAPI v1 contract and locked `config/appConfig.json`.
  - **Sequential Smoke Integration:** Connect Vite frontend to live FastAPI server and verify end-to-end facet filtering and deep-links before QA handoff.
- **Definition of Done:**
  1. `/api/v1/meta`, `/api/v1/companies`, and `/api/v1/companies/{org_nr}` serve live SQLite data with disjunctive facet counts (`p95 < 50ms`).
  2. `frontend/` passes `tsc -b && vite build` cleanly with zero hardcoded `"KonsultApp"` strings outside `config/appConfig.json`.
  3. Sticky desktop filter rail / mobile filter drawer, active filter chips, 7-slot Company Cards, honest zero-sample English meter, `?company={org_nr}` slide-over detail drawer, and URL query state sync implemented verbatim per `frontend-ux-ui-craft`.

---

### Phase 4: Full QA Audit & Visual Verification (`phase-4-qa-audit`)
- **Goal:** Independent data quality audit, automated backend/API test suite, and live browser inspection across Desktop (`1440×900`) and Mobile (`390×844`).
- **Orchestration:**
  - **Audit Lock:** `@qa` holds write ownership on `tests/` and `e2e/` while auditing frozen `backend/` and `frontend/`.
  - **Remediation Loop:** Any defects are routed by `@pm` back to `@dev-backend` or `@dev-frontend` (never hot-patched silently by `@qa`), followed by full `@qa` regression sign-off.
- **Definition of Done:**
  1. 100% `^[0-9]{10}$` `org_nr` compliance, zero non-consulting false positives, and `>= 95%` human-verified agreement across `>= 15` stratified `EN`/`SV` job postings.
  2. Automated `pytest` suite passes 100% (`org_nr` normalization, language detection, Pydantic schemas, multi-facet API filters/sorting/pagination).
  3. Single-line rebrand test confirmed (`brand.name` mutation in `config/appConfig.json` updates API + UI + `<head>` cleanly).
  4. Real-browser verification passes all `frontend-ux-ui-craft` Section 5 checks at `1440×900` and `390×844` with WCAG AA contrast, focus-trapped drawers, and zero console/network errors.
