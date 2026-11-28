"""Strict Pydantic v2 schemas for source-grounded company enrichment.

Canonical taxonomy enums (`companyModels`, `verticals`, `seniorityProfiles`) are
loaded dynamically from `config/appConfig.json` so there is a single source of truth
with zero hardcoded brand strings.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_APP_CONFIG_PATH = Path(__file__).resolve().parents[3] / "config" / "appConfig.json"


def load_taxonomy_config(config_path: Path = _APP_CONFIG_PATH) -> dict[str, Any]:
    """Load the canonical taxonomy section from `config/appConfig.json`."""
    with config_path.open("r", encoding="utf-8") as fh:
        data = json.load(fh)
    return data["taxonomy"]


_TAXONOMY = load_taxonomy_config()

CANONICAL_COMPANY_MODELS: tuple[str, ...] = tuple(
    item["id"] for item in _TAXONOMY["companyModels"]
)
CANONICAL_VERTICALS: tuple[str, ...] = tuple(_TAXONOMY["verticals"])
CANONICAL_SENIORITY_PROFILES: tuple[str, ...] = tuple(_TAXONOMY["seniorityProfiles"])

# Dynamically built Literal types from config/appConfig.json so Pydantic v2
# emits exact JSON Schema `enum` constraints for structured LLM output.
CompanyModel = Literal.__getitem__(CANONICAL_COMPANY_MODELS)  # type: ignore[misc]
Vertical = Literal.__getitem__(CANONICAL_VERTICALS)  # type: ignore[misc]
SeniorityProfile = Literal.__getitem__(CANONICAL_SENIORITY_PROFILES)  # type: ignore[misc]


def _normalize_optional_str(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    stripped = value.strip()
    return stripped if stripped else None


def _validate_http_url(value: Optional[str]) -> Optional[str]:
    cleaned = _normalize_optional_str(value)
    if cleaned is None:
        return None
    if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
        raise ValueError(f"URL must start with http:// or https://, got {cleaned!r}")
    return cleaned


class EvidenceQuote(BaseModel):
    """Verbatim source quote supporting a classification or attribute."""

    model_config = ConfigDict(extra="forbid")

    quote: str = Field(..., min_length=1, description="Verbatim snippet from company website or job ad.")
    source_url: Optional[str] = Field(
        default=None,
        description="Exact URL where the verbatim quote was observed, or null if unavailable.",
    )

    @field_validator("quote")
    @classmethod
    def _strip_quote(cls, value: str) -> str:
        stripped = value.strip()
        if not stripped:
            raise ValueError("Evidence quote must not be empty or whitespace.")
        return stripped

    @field_validator("source_url")
    @classmethod
    def _check_source_url(cls, value: Optional[str]) -> Optional[str]:
        return _validate_http_url(value)


class CompanyEnrichmentResult(BaseModel):
    """Strict, source-grounded LLM extraction contract for a candidate company.

    Enforces zero-hallucination invariants:
    - Unknown/extra keys are rejected (`extra="forbid"`).
    - Non-consulting/staffing employers (`is_consulting_or_staffing=False`) MUST
      emit `company_model=None`.
    - Any non-null `company_model` MUST be backed by at least one verbatim
      `evidence_quotes` entry and a positive `classification_confidence`.
    """

    model_config = ConfigDict(extra="forbid")

    is_consulting_or_staffing: bool = Field(
        ...,
        description="False for direct end-client employers (e.g. OEMs, public sector, product companies).",
    )
    company_model: Optional[CompanyModel] = Field(
        default=None,
        description="Canonical Swedish consulting/staffing model, or null if not applicable or unverified.",
    )
    classification_confidence: float = Field(
        ...,
        ge=0.0,
        le=1.0,
        description="Confidence score in [0.0, 1.0]. Must be 0.0 when no evidence supports a model.",
    )
    summary_en: Optional[str] = Field(
        default=None,
        description="Concise 1-2 sentence factual candidate-focused English summary, or null if insufficient evidence.",
    )
    model_rationale_en: Optional[str] = Field(
        default=None,
        description="Concise English rationale explaining the classification from observed evidence.",
    )
    evidence_quotes: list[EvidenceQuote] = Field(
        default_factory=list,
        description="Verbatim source quotes grounding the company_model classification.",
    )
    verticals: list[Vertical] = Field(
        default_factory=list,
        description="Canonical industry verticals evidenced in the supplied text.",
    )
    seniority_profiles: list[SeniorityProfile] = Field(
        default_factory=list,
        description="Canonical candidate seniority profiles evidenced in the supplied text.",
    )
    extracted_careers_url: Optional[str] = Field(
        default=None,
        description="Direct official careers page URL observed in the supplied sources, or null.",
    )
    kollektivavtal_signal: Optional[bool] = Field(
        default=None,
        description="True if Swedish collective agreement (kollektivavtal) is explicitly stated, False if explicitly denied, else null.",
    )
    kollektivavtal_evidence: Optional[str] = Field(
        default=None,
        description="Verbatim phrase evidencing kollektivavtal_signal, or null if absent.",
    )

    @field_validator("summary_en", "model_rationale_en", "kollektivavtal_evidence")
    @classmethod
    def _clean_optional_text(cls, value: Optional[str]) -> Optional[str]:
        return _normalize_optional_str(value)

    @field_validator("extracted_careers_url")
    @classmethod
    def _check_careers_url(cls, value: Optional[str]) -> Optional[str]:
        return _validate_http_url(value)

    @field_validator("verticals", "seniority_profiles")
    @classmethod
    def _deduplicate_preserving_order(cls, values: list[str]) -> list[str]:
        return list(dict.fromkeys(values))

    @model_validator(mode="after")
    def _enforce_grounding_invariants(self) -> CompanyEnrichmentResult:
        if not self.is_consulting_or_staffing and self.company_model is not None:
            raise ValueError(
                "company_model must be None when is_consulting_or_staffing is False."
            )
        if self.classification_confidence == 0.0 and self.company_model is not None:
            raise ValueError(
                "company_model must be None when classification_confidence is 0.0."
            )
        if self.company_model is not None and len(self.evidence_quotes) == 0:
            raise ValueError(
                "evidence_quotes must be non-empty whenever company_model is specified."
            )
        return self
