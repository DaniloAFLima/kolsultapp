"""Source-grounded enrichment contracts, prompts, and deterministic language detection."""

from .language import (
    DetectedLanguage,
    LanguageStats,
    compute_language_stats,
    detect_ad_language,
)
from .prompts import (
    PROMPT_VERSION,
    SCHEMA_VERSION,
    build_system_prompt,
    build_user_prompt,
    compute_content_sha256,
    compute_enrichment_cache_key,
)
from .schemas import (
    CANONICAL_COMPANY_MODELS,
    CANONICAL_SENIORITY_PROFILES,
    CANONICAL_VERTICALS,
    CompanyEnrichmentResult,
    CompanyModel,
    EvidenceQuote,
    SeniorityProfile,
    Vertical,
    load_taxonomy_config,
)

__all__ = [
    "CANONICAL_COMPANY_MODELS",
    "CANONICAL_SENIORITY_PROFILES",
    "CANONICAL_VERTICALS",
    "CompanyEnrichmentResult",
    "CompanyModel",
    "DetectedLanguage",
    "EvidenceQuote",
    "LanguageStats",
    "PROMPT_VERSION",
    "SCHEMA_VERSION",
    "SeniorityProfile",
    "Vertical",
    "build_system_prompt",
    "build_user_prompt",
    "compute_content_sha256",
    "compute_enrichment_cache_key",
    "compute_language_stats",
    "detect_ad_language",
    "load_taxonomy_config",
]
