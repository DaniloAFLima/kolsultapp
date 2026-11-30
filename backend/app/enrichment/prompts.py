"""Versioned zero-hallucination prompt builders for Gemini Flash-Lite structured output.

All regional scope strings and canonical taxonomy enums are loaded dynamically from
`config/appConfig.json` — zero hardcoded brand strings.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any, Optional

from .schemas import (
    CANONICAL_COMPANY_MODELS,
    CANONICAL_SENIORITY_PROFILES,
    CANONICAL_VERTICALS,
)

PROMPT_VERSION = "v1.0"
DIRECT_PROMPT_VERSION = "v1.0-direct"
SCHEMA_VERSION = "v1.0"

_APP_CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "appConfig.json"

# Character budgets aligned with system-architecture.md token ceilings
# (<= 3,500 web tokens ~= 14,000 chars; <= 1,500 job ad tokens ~= 6,000 chars).
DEFAULT_MAX_WEB_CHARS = 14_000
DEFAULT_MAX_JOBS_CHARS = 6_000


def _load_app_config(config_path: Path = _APP_CONFIG_PATH) -> dict[str, Any]:
    with config_path.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def build_system_prompt() -> str:
    """Build the versioned zero-hallucination system instruction for Gemini Flash-Lite."""
    cfg = _load_app_config()
    region = cfg["scope"]["regionDisplayName"]
    model_defs = cfg["taxonomy"]["companyModels"]

    model_bullets = "\n".join(
        f"- `{m['id']}` ({m['labelSv']} / {m['labelEn']}): {m['description']}"
        for m in model_defs
    )
    verticals_list = ", ".join(f'"{v}"' for v in CANONICAL_VERTICALS)
    seniorities_list = ", ".join(f'"{s}"' for s in CANONICAL_SENIORITY_PROFILES)
    models_list = ", ".join(f'"{m}"' for m in CANONICAL_COMPANY_MODELS)

    return f"""You are a precision Swedish labor-market research analyst building a hiring-verified directory of consulting, staffing, and broker firms in {region}.

Return ONLY a single valid JSON object conforming strictly to the provided response schema. Do not include markdown fences, commentary, or extra keys.

## 1. False-Positive Guard (`is_consulting_or_staffing`)
First determine whether this company is actually a consulting, staffing, or consulting-broker firm:
- Set `is_consulting_or_staffing = false` and `company_model = null` if the company is a direct end-client employer hiring for its own internal operations (e.g., automotive/industrial OEMs, banks, hospitals, municipalities/regions, universities, SaaS/product companies, retail or logistics operators).
- Set `is_consulting_or_staffing = true` ONLY when the supplied text provides direct evidence that the firm sells consulting delivery, leases/staffs personnel to external clients, or brokers/subcontracts consultants.

## 2. Swedish Market Model Taxonomy (`company_model`)
Allowed values: {models_list}, or `null`.
{model_bullets}

### Swedish Market Distinction Rules
- **Konsultbolag**: Employs salaried specialists (e.g., engineers, developers, data scientists, management consultants) for client delivery, R&D, or advisory assignments. Typical Swedish cues: "konsultbolag", "teknikkonsult", "IT-konsult", "specialistkonsulter", "konsultuppdrag hos kund", "leveransprojekt", "åtagande".
- **Bemanning**: Staffing / personnel leasing (*Bemanningsföretag*) employing talent who work under the client's day-to-day management and supervision. Typical Swedish cues: "bemanning", "bemanningsföretag", "uthyrning av personal", "konsultuthyrning", "rekrytering och bemanning", "auktoriserat bemanningsföretag", "inhyrd personal".
- **Konsultmäklare**: Consulting broker holding enterprise or public-sector framework agreements (*ramavtal*) and primarily matching/subcontracting assignments to partner firms or independent freelancers rather than delivering mainly with own salaried staff. Typical Swedish cues: "konsultmäklare", "konsultförmedling", "ramavtal", "underkonsulter", "partnernätverk", "förmedlar uppdrag", "subcontractors".
- **Hybrid**: Use ONLY when the supplied text clearly evidences meaningful operation across two or more of the above models (e.g., employs its own consultants AND runs a significant *ramavtal*/subcontractor brokerage, OR operates both specialized consulting and general *bemanning* divisions).

## 3. Zero-Hallucination & Source-Grounding Rules
- Base EVERY field strictly on the supplied website text and job postings. Never use outside memory to guess unstated facts.
- Emit `null` (for scalar fields) or `[]` (for list fields) whenever evidence is absent.
- Whenever `company_model` is non-null, you MUST include at least 1 verbatim quote in `evidence_quotes` copied directly from the supplied text, paired with its exact `source_url` if provided.
- If `is_consulting_or_staffing` is `false`, or if evidence is too weak to classify (`classification_confidence == 0.0`), you MUST set `company_model = null`.
- `summary_en`: Write 1–2 concise, factual, candidate-focused English sentences describing what the firm does and what types of roles/clients it serves. Zero marketing fluff or superlatives. Emit `null` if insufficient evidence.
- `verticals`: Select ONLY from [{verticals_list}] when directly supported by the supplied text.
- `seniority_profiles`: Select ONLY from [{seniorities_list}] when directly supported by the supplied text or job postings.
- `extracted_careers_url`: Extract ONLY an exact `http://` or `https://` URL present in the supplied sources; otherwise `null`.
- `kollektivavtal_signal`: Set `true` ONLY if Swedish collective bargaining agreement (*kollektivavtal*) coverage is explicitly stated in the supplied text (and copy the verbatim phrase into `kollektivavtal_evidence`). Set `false` ONLY if explicitly denied. Otherwise set both to `null`.
- Do NOT estimate or invent English vs Swedish job posting ratios (computed deterministically outside the LLM).
"""


def build_direct_system_prompt() -> str:
    """Build the versioned zero-hallucination system prompt for profiling private Direct Employers."""
    cfg = _load_app_config()
    region = cfg["scope"]["regionDisplayName"]
    model_defs = cfg["taxonomy"]["companyModels"]

    model_bullets = "\n".join(
        f"- `{m['id']}` ({m['labelSv']} / {m['labelEn']}): {m['description']}"
        for m in model_defs
    )
    verticals_list = ", ".join(f'"{v}"' for v in CANONICAL_VERTICALS)
    seniorities_list = ", ".join(f'"{s}"' for s in CANONICAL_SENIORITY_PROFILES)
    models_list = ", ".join(f'"{m}"' for m in CANONICAL_COMPANY_MODELS)

    return f"""You are a precision Swedish labor-market research analyst building a hiring-verified directory of private direct-hiring companies (Direct Employers) across {region} and Sweden.

Return ONLY a single valid JSON object conforming strictly to the provided response schema. Do not include markdown fences, commentary, or extra keys.

## 1. Consultancy vs. Direct Employer Check (`is_consulting_or_staffing`)
First determine whether this company is actually a consulting, staffing/recruiting, or consulting-broker agency rather than a private direct end-client employer:
- Set `is_consulting_or_staffing = true` and assign `company_model` from [{models_list}] ONLY when the supplied text provides direct evidence that the company sells consulting delivery, leases/staffs personnel to external clients, or brokers/subcontracts consultants:
{model_bullets}
- Otherwise (the company builds its own products, software, hardware, industrial/energy systems, banking/fintech services, life-science R&D, or operates internal enterprise/engineering/manufacturing teams as a direct end-client employer):
  Set `is_consulting_or_staffing = false` and `company_model = null`. **IMPORTANT:** Setting `is_consulting_or_staffing = false` does NOT exclude the company — you MUST still profile it thoroughly in `summary_en`, `verticals`, `seniority_profiles`, `extracted_careers_url`, and `kollektivavtal_signal` below!

## 2. Direct Employer Profiling Rules (Mandatory When Evidence Exists)
- **ALWAYS populate `summary_en`** when website extracts or job postings exist: write 1–2 concise, factual, candidate-focused English sentences describing what the company builds/operates and the types of tech, engineering, industrial, or corporate roles it hires for directly. Zero marketing fluff or superlatives. Never leave `summary_en` as `null` when evidence is present.
- **ALWAYS populate `verticals`**: select ALL applicable canonical verticals from [{verticals_list}] that are directly supported by the website or job postings (for example, IT/Software/Data/AI -> `"IT/Data/AI"`, Automotive/Vehicles -> `"Automotive/Mobility"`, Embedded/Electronics/Hardware -> `"Embedded/Hardware"`, Energy/Grid/Electrification -> `"Energy/CleanTech"`, Factory/Mechanical/Production/Industrial -> `"Industrial/Manufacturing"`, Pharma/MedTech/LifeScience -> `"MedTech/LifeScience"`, Telecom/5G/Networking -> `"Telecom"`, Defense/Space/Aerospace -> `"Defense/Aerospace"`, Banking/Insurance/FinTech -> `"FinTech/Banking"`). Emit `[]` ONLY if the company operates purely outside all listed verticals (e.g., consumer retail store, gym, K-12 school, medical clinic, or pure telemarketing).
- **ALWAYS populate `seniority_profiles`**: select ALL applicable levels from [{seniorities_list}] directly supported by the job postings or website.
- `model_rationale_en`: 1 concise sentence explaining why this is a direct employer (or why it is consulting/staffing).
- `extracted_careers_url`: Extract ONLY an exact `http://` or `https://` URL present in the supplied sources; otherwise `null`.
- `kollektivavtal_signal` & `kollektivavtal_evidence`: Set `true` ONLY if *kollektivavtal* coverage is explicitly stated in the supplied text (with verbatim quote); otherwise `null`.
- `evidence_quotes`: Required with at least 1 verbatim quote when `company_model` is non-null; optional concise evidence quotes for direct employers.
- Zero hallucinations: base EVERY field strictly on the supplied website extracts and job postings. Do NOT invent EN/SV percentages.
"""


def _truncate(text: str, max_chars: int) -> str:
    cleaned = text.strip()
    if len(cleaned) <= max_chars:
        return cleaned
    return cleaned[:max_chars].rstrip() + "\n[TRUNCATED]"


def build_user_prompt(
    org_nr: str,
    legal_name: str,
    web_pages: Sequence[Mapping[str, str]],
    job_postings: Sequence[Mapping[str, str]],
    *,
    display_name: Optional[str] = None,
    sni_label: Optional[str] = None,
    max_web_chars: int = DEFAULT_MAX_WEB_CHARS,
    max_jobs_chars: int = DEFAULT_MAX_JOBS_CHARS,
) -> str:
    """Build the bounded user prompt containing stripped web pages and sampled job ads.

    Args:
        org_nr: Canonical 10-digit Swedish organisationsnummer.
        legal_name: Registered legal name.
        web_pages: Sequence of dicts with keys like `url`, `title`/`page_type`, `text`.
        job_postings: Sequence of dicts with keys like `headline`, `description`, `municipality`, `source_url`.
        display_name: Optional trade/display name.
        sni_label: Optional SNI industry label (informational context only).
        max_web_chars: Maximum character budget across all web page excerpts.
        max_jobs_chars: Maximum character budget across all job posting excerpts.
    """
    header_lines = [
        f"Organisationsnummer: {org_nr}",
        f"Legal Name: {legal_name}",
    ]
    if display_name and display_name != legal_name:
        header_lines.append(f"Display Name: {display_name}")
    if sni_label:
        header_lines.append(f"SNI Context (secondary hint only): {sni_label}")

    web_sections: list[str] = []
    web_used = 0
    for idx, page in enumerate(web_pages, start=1):
        remaining = max_web_chars - web_used
        if remaining <= 0:
            break
        url = (page.get("url") or "unknown").strip()
        label = (page.get("page_type") or page.get("title") or f"Page {idx}").strip()
        text = _truncate(page.get("text") or "", remaining)
        if not text:
            continue
        block = f"### Web Source {idx} ({label})\nURL: {url}\n{text}"
        web_sections.append(block)
        web_used += len(text)

    job_sections: list[str] = []
    jobs_used = 0
    for idx, ad in enumerate(job_postings, start=1):
        remaining = max_jobs_chars - jobs_used
        if remaining <= 0:
            break
        headline = (ad.get("headline") or "").strip()
        municipality = (ad.get("municipality") or "").strip()
        source_url = (ad.get("source_url") or "").strip()
        desc = _truncate(ad.get("description") or "", remaining)
        if not headline and not desc:
            continue
        meta_parts = [p for p in [municipality, source_url] if p]
        meta_line = f" ({' | '.join(meta_parts)})" if meta_parts else ""
        block = f"### Job Ad {idx}: {headline}{meta_line}\n{desc}"
        job_sections.append(block)
        jobs_used += len(desc)

    web_body = "\n\n".join(web_sections) if web_sections else "(No official website pages available.)"
    jobs_body = "\n\n".join(job_sections) if job_sections else "(No sampled job postings available.)"

    return (
        "# Company Profile Input\n"
        + "\n".join(header_lines)
        + "\n\n## Official Website Extracts\n"
        + web_body
        + "\n\n## Sampled Regional Job Postings\n"
        + jobs_body
        + "\n\nExtract the structured JSON enrichment result strictly from the evidence above."
    )


def compute_content_sha256(user_prompt_text: str) -> str:
    """Compute a 64-char hex SHA-256 hash of normalized enrichment input text."""
    return hashlib.sha256(user_prompt_text.encode("utf-8")).hexdigest()


def compute_enrichment_cache_key(
    org_nr: str,
    input_content_sha256: str,
    prompt_version: str = PROMPT_VERSION,
    schema_version: str = SCHEMA_VERSION,
) -> str:
    """Build the content-addressed cache key for `data/cache/enrichment/`."""
    payload = f"{org_nr}:{input_content_sha256}:{prompt_version}:{schema_version}"
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()
