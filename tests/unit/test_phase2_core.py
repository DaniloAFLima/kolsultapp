"""Unit tests for Phase 2 core invariants: org_nr, language detector, Pydantic schemas, eligibility."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.core.org_nr import format_org_nr_display, luhn_check, normalize_org_nr
from app.enrichment.language import compute_language_stats, detect_ad_language
from app.enrichment.schemas import CompanyEnrichmentResult, EvidenceQuote
from app.etl.eligibility import evaluate_employer_candidate


def test_org_nr_normalization_and_luhn() -> None:
    # Alten Sverige Aktiebolag: 556420-7453
    assert luhn_check("5564207453") is True
    assert normalize_org_nr("556420-7453") == "5564207453"
    assert normalize_org_nr("16556420-7453") == "5564207453"
    assert normalize_org_nr(" 556420 7453 ") == "5564207453"
    assert format_org_nr_display("5564207453") == "556420-7453"

    # Bad Luhn check digit
    assert normalize_org_nr("5564207454") is None
    # Too short / missing
    assert normalize_org_nr("556420") is None
    assert normalize_org_nr(None) is None


def test_language_detection_and_zero_sample_honesty() -> None:
    # English title + Swedish body -> must classify as 'sv'
    lang_sv, conf_sv, _ = detect_ad_language(
        "Senior Backend Developer",
        "Vi söker dig som vill arbeta med utveckling av moderna lösningar hos våra kunder i Göteborg.",
    )
    assert lang_sv == "sv"
    assert conf_sv >= 0.6

    # English body mentioning Göteborg -> must classify as 'en'
    lang_en, conf_en, _ = detect_ad_language(
        "Senior Embedded Software Engineer - Göteborg",
        "Join our engineering team in Göteborg working on client assignments across automotive and mobility solutions.",
    )
    assert lang_en == "en"
    assert conf_en >= 0.7

    # Zero-sample honesty invariant
    empty_stats = compute_language_stats([])
    assert empty_stats.sampled_ads_count == 0
    assert empty_stats.english_ratio_pct is None

    populated = compute_language_stats(["en", "sv", "sv", "en"])
    assert populated.sampled_ads_count == 4
    assert populated.english_ratio_pct == 50.0


def test_enrichment_schema_forbids_extra_and_enforces_grounding() -> None:
    # Extra field rejected
    with pytest.raises(ValidationError):
        CompanyEnrichmentResult.model_validate(
            {
                "is_consulting_or_staffing": False,
                "company_model": None,
                "classification_confidence": 0.0,
                "unexpected_key": "nope",
            }
        )

    # Non-null model without evidence quotes rejected
    with pytest.raises(ValidationError):
        CompanyEnrichmentResult(
            is_consulting_or_staffing=True,
            company_model="Konsultbolag",
            classification_confidence=0.85,
            evidence_quotes=[],
        )

    # Valid grounded result passes
    valid = CompanyEnrichmentResult(
        is_consulting_or_staffing=True,
        company_model="Konsultbolag",
        classification_confidence=0.9,
        summary_en="Engineering consultancy delivering embedded and IT projects in Gothenburg.",
        evidence_quotes=[EvidenceQuote(quote="Vi är ett teknikkonsultbolag i Göteborg.")],
        verticals=["Automotive/Mobility", "IT/Data/AI"],
        seniority_profiles=["Mid-level", "Senior/Interim"],
    )
    assert valid.company_model == "Konsultbolag"


def test_eligibility_blocks_public_sector_and_strips_undanber_oss() -> None:
    pub = evaluate_employer_candidate("2120001355", "GÖTEBORGS KOMMUN", [{"headline": "Lärare"}])
    assert pub.is_candidate is False
    assert pub.exclusion_reason == "public_sector_org_nr_prefix"

    # Direct employer with Swedish "undanber oss kontakt med bemanningsföretag" footer
    direct = evaluate_employer_candidate(
        "5560625237",
        "Capio Sverige AB",
        [
            {
                "headline": "Sjuksköterska",
                "description": {
                    "text": "Välkommen till vårdcentralen. Vi undanber oss vänligen men bestämt kontakt med bemanningsföretag och rekryteringsföretag."
                },
            }
        ],
    )
    assert direct.is_candidate is False
