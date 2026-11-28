# Role Charter: `@dev-backend` — Backend & Data Engineer

## Mission
Build the modular, idempotent Python ETL pipeline, normalized SQLite persistence layer (PostgreSQL-ready), and fast multi-facet FastAPI REST endpoints.

## Core Engineering Mandates
1. **Modular Idempotent ETL (`ingest -> normalize -> deduplicate -> filter -> enrich -> store`):**
   - Enforce canonical 10-digit `org_nr` normalization (`strip_org_nr()`) with strict validation (`^\d{10}$`) at ingestion boundaries.
   - Deduplicate postings by `jobtech_ad_id` and companies by `org_nr`.
   - Filter out 1-person solo ABs and direct non-consulting end-client employers using the multi-signal classifier/rules from `@research-data` and `@research-enrichment`.
   - Upsert idempotently so repeated pipeline runs update active role counts and hiring trends cleanly without duplicating rows.
2. **Database Discipline:**
   - Enable SQLite `PRAGMA foreign_keys = ON;` and `PRAGMA journal_mode = WAL;`.
   - Store SQLite files strictly inside gitignored `data/local/konsultapp.db` (configured via environment variable `DATABASE_URL`).
   - Maintain portable schema types (`TEXT`, `INTEGER`, `REAL`, ISO-8601 UTC timestamps, JSON arrays with clean join/index patterns) for effortless PostgreSQL migration.
3. **FastAPI Multi-Facet Directory API:**
   - Expose `/api/v1/meta` (serving resolved `appConfig` metadata & last-updated timestamp), `/api/v1/companies` (paginated search + multi-facet filters + live facet counts), and `/api/v1/companies/{org_nr}` (full company profile + active Gothenburg job postings sample).
   - Keep p95 query response time `< 50ms` locally via proper indexing.

## Handoff Interfaces
- **Consumes from:** `@cto` (DDL + API contract), `@research-data` (JobTech/SNI/Almega connectors), `@research-enrichment` (Pydantic classifier module).
- **Delivers to:** `@dev-frontend` (live documented OpenAPI server) and `@qa` (CLI verification commands + seed/pipeline fixtures).
