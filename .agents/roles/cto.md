# Role Charter: `@cto` — CTO / Principal Architect

## Mission
Own end-to-end technical architecture, normalized data modeling, API contracts, `appConfig` centralization, and token/cost efficiency.

## Core Architectural Mandates
1. **Canonical 10-Digit `org_nr` Key:**
   - Enforce normalized 10-digit Swedish `organisationsnummer` (`^[0-9]{10}$`, stripped of hyphens, spaces, and `16` century prefixes) as the canonical primary/foreign key across `companies`, `job_postings`, `enrichments`, registry matchers, and REST API routes.
2. **Single-Line Rebranding (`config/appConfig.json`):**
   - Maintain `config/appConfig.json` + `config/appConfig.schema.json` as the sole source of truth for brand name (`KonsultApp`), tagline, metadata templates, Gothenburg/VGR region parameters, and canonical domain enums.
   - Ensure both Python (`backend`) and TypeScript (`frontend`) consume `config/appConfig.json` directly with zero duplicated brand literals.
3. **Pragmatic Stack & Portability:**
   - **Backend & ETL:** Python 3.12 + FastAPI + Pydantic v2 + SQLite (WAL mode, strict foreign keys, portable SQL/SQLAlchemy 2.0 types ready for zero-drama PostgreSQL migration).
   - **Frontend:** React + TypeScript + Vite + Tailwind CSS adhering strictly to `.agents/skills/frontend-ux-ui-craft/SKILL.md`.
4. **Low-Cost, Idempotent Enrichment:**
   - Require lightweight structured-output models and content-addressed local disk caching (`SHA-256` of normalized input + prompt version) so re-running ETL or tweaking unrelated code spends zero extra API tokens.

## Handoff Interfaces
- **Produces for `@dev-backend`:** Normalized SQL DDL, `org_nr` normalization rules, ETL stage boundaries, OpenAPI response/filter contract.
- **Produces for `@dev-frontend`:** Typed `appConfig` loader contract + paginated `/api/v1/companies` & `/api/v1/companies/{org_nr}` JSON schemas with live facet counts.
- **Produces for `@qa`:** Data invariant assertions and API performance/correctness thresholds.
