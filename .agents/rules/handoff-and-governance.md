# Governance, Concurrency Locks & Handoff Protocol

## 1. Zero-Conflict Parallelism (Module Ownership Matrix)

`@pm` may schedule subagents concurrently **only** when their write scopes are disjoint. Two agents MUST NEVER edit the same directory or file in parallel:

| Path / Module | Primary Owner | Read/Review Consumers | Concurrency Lock Rule |
| :--- | :--- | :--- | :--- |
| `config/appConfig.json` & `config/*.schema.json` | `@cto` | `@dev-backend`, `@dev-frontend`, `@qa` | Locked after `@cto` contract sign-off; changes require `@cto` + `@pm` approval |
| `scripts/research/` & `docs/research/` | `@research-data` | `@cto`, `@dev-backend`, `@qa` | Parallel-safe alongside `@research-enrichment` |
| `backend/app/enrichment/` (schemas, prompts, extractor) | `@research-enrichment` | `@dev-backend`, `@qa` | `@research-enrichment` owns classifier contract; hands off integration to `@dev-backend` |
| `backend/app/db/`, `backend/app/etl/`, `backend/app/api/` | `@dev-backend` | `@cto`, `@dev-frontend`, `@qa` | Sequential lock: DB schema -> ETL -> REST API |
| `frontend/` | `@dev-frontend` | `@cto`, `@qa` | Parallel-safe with `@dev-backend` once OpenAPI/JSON contract is frozen by `@cto` |
| `tests/` & `e2e/` | `@qa` | `@pm`, `@cto`, `@dev-backend`, `@dev-frontend` | `@qa` writes tests/audits; files defects back to module owner rather than hot-patching app code silently |

---

## 2. Structured Handoff Packet

Every subagent completing a task must return a concise **Handoff Packet** to `@pm` containing:
1. **Changed Files:** Exact list of created/modified file paths.
2. **Verification Evidence:** Commands executed, row counts, sample outputs, or test results.
3. **Contract Impact:** Confirmation that canonical `10-digit org_nr`, `appConfig` centralization, and Pydantic/API schemas remain intact.
4. **Open Risks / Assumptions:** Explicit list of edge cases or `null`/unverified data points discovered (never silently guessed).

---

## 3. Phase Gate & Branch Rules

1. **Branch Check Before First Write:** Every work session must verify `git branch --show-current` is NOT `main`.
2. **Phase Transition Gate:** Moving from `phase-N` to `phase-(N+1)` requires:
   - `@qa` (or phase verifier) passing all phase Definition of Done checks.
   - Clean `git status` verifying zero untracked `.db`, `.env`, or raw cache leaks.
   - Explicit user or `@pm` gate approval where specified in the roadmap.

---

## 4. Data Honesty & Cost Discipline Rules

1. **No Hallucinated Classifications:** If neither JobTech metadata, Almega registries, SNI data, nor company website text supports a field, store `NULL` (`None`) with `confidence = 0.0` rather than guessing.
2. **Deterministic Disk Caching:** External HTTP fetches (JobTech, Almega, company "Om oss"/Careers pages) and LLM enrichment calls MUST hash their normalized input `(org_nr, content_sha256, prompt_version)` into gitignored `data/cache/` so re-running ETL pipelines costs zero duplicate tokens.
3. **1-Person AB / Non-Consultancy Filtering:** `@research-data` and `@dev-backend` must explicitly separate active consulting/staffing employers from (a) direct end-client employers (e.g., Volvo Cars hiring directly, Region Västra Götaland, Chalmers) and (b) inactive/1-person solo ABs.
