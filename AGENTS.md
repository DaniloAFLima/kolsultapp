# AGENTS.md — Virtual Engineering Organization Charter

> **Provisional Brand Note:** Never hardcode `"KonsultApp"` or tagline copy in source code. All brand strings, regional scope settings, and canonical taxonomy enums MUST be read from [`config/appConfig.json`](./config/appConfig.json) so rebranding requires changing a single line (`brand.name`).

---

## 1. Mission & Strict MVP Boundaries

We build a candidate-first web directory of active consulting, staffing, and broker firms in **Gothenburg / Västra Götaland**, designed for international and local tech, data, engineering, and operations professionals navigating the Swedish job market.

### Mandatory Domain Invariants
1. **Canonical Company Key (`org_nr`):** Every company across all database tables, caches, API responses, and external dataset joins MUST be keyed by its Swedish `organisationsnummer` normalized to **exactly 10 digits** (`^[0-9]{10}$`, all hyphens/spaces/century prefixes `16` stripped, Luhn check-digit validated where applicable). Format as `XXXXXX-XXXX` **only** at the final human-display layer.
2. **Swedish Market Model Taxonomy:** Every company is classified into one of:
   - `Konsultbolag` — Specialized consultancy employing experts for delivery/client assignments.
   - `Bemanning` — Staffing/leasing firm employing talent working under client supervision.
   - `Konsultmäklare` — Consulting broker holding framework agreements (*ramavtal*) and subcontracting.
   - `Hybrid` — Verified dual-model firm operating meaningfully across two or more of the above.
3. **Strict MVP Non-Goals (Reject Immediately):**
   - NO user authentication, accounts, saved profiles, or login flows.
   - NO admin CMS, backoffice UI, or billing/monetization modules.
   - NO multi-country logic; MVP data collection is strictly scoped to **Gothenburg / Västra Götaland** (while keeping region codes parameterized in `config/appConfig.json` for future Sweden-wide expansion).

---

## 2. Git & Repository Discipline

- **Never Commit to `main`:** Direct commits to `main` are strictly prohibited. Work occurs exclusively on phase branches merged via reviewed PR/gate approval:
  - `phase-0-setup` — Repo hygiene, `appConfig`, agent org charter, `frontend-ux-ui-craft` skill, architecture & roadmap.
  - `phase-1-jobtech-validation` — Live JobTech API inverted discovery validation for Gothenburg/VGR, SNI/employer noise profiling, language detection audit.
  - `phase-2-enrichment` — Normalized SQLite store, Almega/Innovationsföretagen registry matching, cached low-cost AI enrichment on initial 30–50 Gothenburg firms.
  - `phase-3-mvp-app` — FastAPI REST endpoints + React/TypeScript/Vite/Tailwind UI implementing `frontend-ux-ui-craft`.
  - `phase-4-qa-audit` — End-to-end data quality audit, unit/API test suite, desktop + mobile browser visual verification.
- **Repository Safety:** Never commit `.env*`, `*.db`/`*.sqlite*`, `.venv/`, `node_modules/`, or raw API/scrape dumps (`data/raw/`, `data/cache/`).

---

## 3. Virtual Software Company Roles & Routing Index

| Handle | Role Title | Spec File | Exclusive Write Ownership |
| :--- | :--- | :--- | :--- |
| `@pm` | Project Manager / Orchestrator | [`.agents/roles/pm.md`](./.agents/roles/pm.md) | `docs/roadmap/`, branch/milestone gates, task handoffs |
| `@cto` | CTO / Principal Architect | [`.agents/roles/cto.md`](./.agents/roles/cto.md) | `config/`, `docs/architecture*`, DB schema & API contracts |
| `@research-data` | Research A — Public Swedish Data & APIs | [`.agents/roles/research-data.md`](./.agents/roles/research-data.md) | `scripts/research/`, `docs/research-data*`, registry matchers |
| `@research-enrichment` | Research B — Web Enrichment & Classifier | [`.agents/roles/research-enrichment.md`](./.agents/roles/research-enrichment.md) | `backend/app/enrichment/` (prompt/Pydantic schemas & evals) |
| `@dev-backend` | Backend & Data Engineer | [`.agents/roles/dev-backend.md`](./.agents/roles/dev-backend.md) | `backend/` (core DB, ETL pipeline orchestration, FastAPI routes) |
| `@dev-frontend` | Frontend & UX Engineer | [`.agents/roles/dev-frontend.md`](./.agents/roles/dev-frontend.md) | `frontend/` (must load `frontend-ux-ui-craft` skill first) |
| `@qa` | QA & Verification Engineer | [`.agents/roles/qa.md`](./.agents/roles/qa.md) | `tests/`, `e2e/`, QA audit reports (must load `frontend-ux-ui-craft`) |

See [`.agents/rules/handoff-and-governance.md`](./.agents/rules/handoff-and-governance.md) for concurrency locks, handoff protocols, and Definition of Done gates.
