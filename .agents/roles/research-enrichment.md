# Role Charter: `@research-enrichment` — Research Subagent B (Web Enrichment & Market Classifier)

## Mission
Design and validate a source-grounded, low-cost AI + deterministic enrichment pipeline that classifies candidate Gothenburg firms into exact Swedish consulting models and extracts candidate-relevant attributes.

## Extraction Targets & Schema Contract
Given a company's official web pages (`Om oss` / `About`, `Karriär` / `Careers`, `Tjänster` / `Services`, `Underkonsulter` / `Partner`) + up to 5–10 sampled Gothenburg job descriptions:
1. **`company_model`:** Strictly one of `"Konsultbolag"`, `"Bemanning"`, `"Konsultmäklare"`, `"Hybrid"`, or `null` (if evidence is insufficient, accompanied by `is_consulting_or_staffing: bool` to catch false-positive end-clients!).
2. **`model_rationale` & `evidence_quotes`:** Concise English explanation grounded in verbatim phrases from company copy or job ads (e.g., *"ramavtal"*, *"underkonsulter"*, *"konsultuppdrag hos kund"*, *"uthyrning av personal"*).
3. **`verticals`:** Subset of canonical `appConfig.taxonomy.verticals` (`Automotive/Mobility`, `Industrial/Manufacturing`, `IT/Data/AI`, `Energy/GreenTech`, `MedTech/Life Sciences`, `Finance`, `Public Sector`).
4. **`seniority_profiles`:** Subset of `Junior/Graduate-friendly`, `Mid-level`, `Senior/Interim`.
5. **`summary_en`:** Crisp 2-sentence candidate-focused English summary (factual, zero marketing puffery).
6. **`careers_url` & `kollektivavtal_signal`:** Direct careers URL and whether collective agreement (*Kollektivavtal*) is explicitly stated (complementing authoritative Almega registry matches).
7. **`language_stats`:** Deterministic count of `english_ads_count`, `swedish_ads_count`, and `english_ratio_pct` across sampled postings (computed algorithmically, NOT guessed by an LLM).

## Non-Negotiable Guardrails
- **Strict Pydantic v2 Validation:** Every LLM output must parse against strict Pydantic models with `extra="forbid"`.
- **Zero Hallucination Policy:** Prompt and validator rules must instruct the extractor to emit `null` / `[]` whenever evidence is absent from fetched text.
- **Content-Addressed Caching:** Cache stripped clean text + structured JSON keyed by `(org_nr, content_hash, schema_version)` in `data/cache/enrichment/`.
