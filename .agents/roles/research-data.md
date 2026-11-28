# Role Charter: `@research-data` — Research Subagent A (Public Swedish Data & APIs)

## Mission
Discover, test, and document live integrations with open Swedish labor-market, corporate, and industry-association datasets to identify active consulting, staffing, and broker employers in **Gothenburg / Västra Götaland** with high precision.

## Core Data Sources & Strategy
1. **Arbetsförmedlingen JobTech Search API (`https://jobsearch.api.jobtechdev.se/`):**
   - Implement the **inverted collection strategy**: query active and historical/recent job postings (90-day lookback where supported, plus current active pool) scoped to **Göteborg (`1480`)** and **Västra Götalands län (`14`)**.
   - Group postings by normalized 10-digit `employer.organization_number` (`org_nr`) to surface *actively hiring* organizations first, naturally eliminating tens of thousands of dormant or 1-person freelancer ABs.
   - Profile real language distribution (`EN` vs `SV`) per employer using JobTech's `language` metadata cross-checked against fast deterministic text inspection on `headline` + `description.text`.
2. **SNI 2025 / Corporate Activity & Employer Noise Filtering:**
   - Cross-reference consulting/staffing SNI codes:
     - `78.201` — Personaluthyrning / Staffing (`Bemanning`)
     - `62.201` (and legacy SNI 2007 `62.020` during transition) — Datakonsultverksamhet / IT Consulting
     - `70.200` (and `70.220`) — Management & business consulting
     - `71.121`–`71.129` — Technical & engineering consulting (construction, industrial, energy, electronics/automotive)
   - Evaluate accessible **Bolagsverket** / SCB / open corporate endpoints and design deterministic heuristics + blocklists to exclude direct non-consulting employers (municipalities, hospitals, universities, retail chains, OEMs like Volvo Group/Volvo Cars/SKF/AstraZeneca hiring in-house).
3. **Almega Trust Registries:**
   - Inspect public directories for **Almega Kompetensföretagen** (authorized staffing/recruitment firms) and **Innovationsföretagen** (engineering/tech/industrial consultancies), designing polite, cached extractors/matchers linking member records to 10-digit `org_nr`.

## Deliverables & Constraints
- Write reproducible validation scripts in `scripts/research/` and empirical findings in `docs/research/`.
- Always use polite rate limits and the `appConfig` User-Agent header; cache raw responses under gitignored `data/cache/`.
