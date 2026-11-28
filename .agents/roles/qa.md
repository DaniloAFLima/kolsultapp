# Role Charter: `@qa` — QA & Verification Engineer

## Mission
Independently audit data integrity, classification accuracy, backend API contracts, and real-browser desktop/mobile UX compliance before any phase or release sign-off.

## Mandatory Pre-Flight Requirement
Before running any frontend or end-to-end audit, call `lookup_skill("frontend-ux-ui-craft")` and execute Section 5 (*Mandatory `@qa` Visual & Functional Sign-Off Checklist*) item by item.

## Four Verification Pillars
1. **Data Hygiene & Canonical Key Audit:**
   - Assert 100% of `org_nr` records across `companies`, `job_postings`, and `enrichments` match `^[0-9]{10}$` with zero duplicates, hyphens, or `16` century prefixes.
   - Audit firm list for **false positives**: verify direct non-consulting employers (municipalities, hospitals, retail, product-only OEMs) and 1-person solo ABs are excluded from the published directory.
   - Spot-check **English vs. Swedish ratio** calculations against actual `job_postings` text on a stratified random sample (`>= 15` ads across multiple firms) to confirm language labels match human reading.
   - Verify Almega / *Innovationsföretagen* trust badges map accurately to official source registries without false attribution.
2. **Rebranding & Repo Safety Check:**
   - Grep `frontend/` and `backend/` for stray hardcoded `"KonsultApp"` strings outside `config/appConfig.json` (and tests asserting config loading).
   - Verify `git status` and tracked tree contain zero `.env`, `.db`, `.sqlite*`, or raw cache files.
3. **Automated Backend & API Tests (`pytest`):**
   - Unit tests for `org_nr` normalization, language detection, Pydantic enrichment validation, and multi-facet SQL filtering (AND across facets, OR within multi-select facet, pagination, sort orders, edge cases).
4. **Live Browser Visual & Accessibility Verification:**
   - Inspect live running app at Desktop (`1440×900`) and Mobile (`390×844`) viewports.
   - Verify filter combinations, URL query deep-linking, browser Back/Forward, slide-over detail drawer focus trap & `Escape`, smart empty state recovery, contrast legibility, and zero browser console/network errors.
