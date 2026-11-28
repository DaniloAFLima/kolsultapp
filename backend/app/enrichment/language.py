"""Deterministic $0-cost EN vs SV job ad language classifier.

Designed for Swedish (Gothenburg / Västra Götaland) job postings where tech roles
frequently combine English job titles with Swedish body copy, or English body copy
with Swedish city/company names containing diacritics (e.g., "Göteborg", "Västra Götaland").
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

DetectedLanguage = Literal["en", "sv", "other"]

_TOKEN_RE = re.compile(r"[a-zA-ZåäöÅÄÖ]+")
_SV_DIACRITIC_RE = re.compile(r"[åäöÅÄÖ]")

# Strictly disjoint high-frequency Swedish and English stopwords & job-ad cues.
_SV_STOPWORDS: frozenset[str] = frozenset(
    {
        "och",
        "att",
        "det",
        "som",
        "för",
        "med",
        "till",
        "den",
        "har",
        "inte",
        "ett",
        "om",
        "vi",
        "du",
        "din",
        "dina",
        "ditt",
        "vår",
        "våra",
        "vårt",
        "hos",
        "på",
        "av",
        "från",
        "kan",
        "ska",
        "skall",
        "är",
        "var",
        "blir",
        "bli",
        "söker",
        "rollen",
        "arbeta",
        "arbete",
        "erfarenhet",
        "kunskap",
        "kunskaper",
        "teamet",
        "företaget",
        "uppdrag",
        "konsult",
        "kund",
        "kunder",
        "svenska",
        "engelska",
        "gärna",
        "meriterande",
        "krav",
        "ansökan",
        "ansök",
        "tjänsten",
        "erbjuder",
        "tillsammans",
        "utveckling",
        "lösningar",
        "kompetens",
        "möjlighet",
        "vidare",
        "även",
        "samt",
        "eller",
        "men",
        "efter",
        "över",
        "under",
        "genom",
        "mellan",
        "inom",
        "utöver",
        "där",
        "här",
        "nu",
        "vill",
        "dig",
        "oss",
        "utvecklare",
        "ingenjör",
        "projektledare",
        "konsultchef",
        "bemanning",
        "rekrytering",
        "kollektivavtal",
    }
)

_EN_STOPWORDS: frozenset[str] = frozenset(
    {
        "the",
        "and",
        "to",
        "of",
        "in",
        "for",
        "with",
        "on",
        "at",
        "by",
        "from",
        "is",
        "are",
        "be",
        "will",
        "you",
        "your",
        "we",
        "our",
        "us",
        "this",
        "that",
        "as",
        "an",
        "or",
        "not",
        "have",
        "has",
        "can",
        "about",
        "role",
        "work",
        "working",
        "experience",
        "skills",
        "team",
        "company",
        "looking",
        "join",
        "seeking",
        "requirements",
        "responsibilities",
        "apply",
        "application",
        "position",
        "opportunity",
        "strong",
        "ability",
        "knowledge",
        "clients",
        "client",
        "solutions",
        "development",
        "consultant",
        "consulting",
        "english",
        "swedish",
        "fluent",
        "years",
        "must",
        "should",
        "would",
        "offer",
        "benefits",
        "including",
        "across",
        "within",
        "through",
        "between",
        "into",
        "more",
        "who",
        "what",
        "where",
        "how",
        "developer",
        "engineer",
        "manager",
        "architect",
        "analyst",
    }
)

# Common Swedish place/entity names containing å/ä/ö that frequently appear
# verbatim inside otherwise 100% English job postings in Gothenburg / VGR.
_SWEDISH_PROPER_NOUN_EXCLUSIONS: frozenset[str] = frozenset(
    {
        "göteborg",
        "göteborgs",
        "västra",
        "götaland",
        "götalands",
        "mölndal",
        "mölndals",
        "borås",
        "skövde",
        "trollhättan",
        "kungälv",
        "alingsås",
        "lidköping",
        "vänersborg",
        "falköping",
        "malmö",
        "linköping",
        "norrköping",
        "jönköping",
        "örebro",
        "västerås",
        "umeå",
        "luleå",
        "örnsköldsvik",
        "södertälje",
        "län",
        "åf",
    }
)

_METADATA_EN_VALUES: frozenset[str] = frozenset({"en", "eng", "english"})
_METADATA_SV_VALUES: frozenset[str] = frozenset({"sv", "swe", "swedish", "svenska"})


class LanguageStats(BaseModel):
    """Aggregated language statistics for a company's sampled job postings.

    Enforces zero-sample honesty: `english_ratio_pct` is strictly `None` when
    `sampled_ads_count == 0`.
    """

    model_config = ConfigDict(extra="forbid")

    sampled_ads_count: int = Field(..., ge=0)
    english_ads_count: int = Field(..., ge=0)
    swedish_ads_count: int = Field(..., ge=0)
    other_lang_ads_count: int = Field(..., ge=0)
    english_ratio_pct: Optional[float] = Field(default=None, ge=0.0, le=100.0)

    @model_validator(mode="after")
    def _validate_invariants(self) -> LanguageStats:
        total = self.english_ads_count + self.swedish_ads_count + self.other_lang_ads_count
        if total != self.sampled_ads_count:
            raise ValueError(
                f"Language counts sum ({total}) must equal sampled_ads_count ({self.sampled_ads_count})."
            )
        if self.sampled_ads_count == 0 and self.english_ratio_pct is not None:
            raise ValueError("english_ratio_pct must be None when sampled_ads_count == 0.")
        if self.sampled_ads_count > 0 and self.english_ratio_pct is None:
            raise ValueError("english_ratio_pct must not be None when sampled_ads_count > 0.")
        return self


def _normalize_metadata_lang(metadata_lang: Optional[str]) -> Optional[DetectedLanguage]:
    if metadata_lang is None:
        return None
    cleaned = metadata_lang.strip().lower()
    if not cleaned:
        return None
    primary = re.split(r"[-_]", cleaned, maxsplit=1)[0]
    if cleaned in _METADATA_EN_VALUES or primary in _METADATA_EN_VALUES:
        return "en"
    if cleaned in _METADATA_SV_VALUES or primary in _METADATA_SV_VALUES:
        return "sv"
    return "other"


def _score_tokens(tokens: list[str]) -> tuple[float, float, int, int]:
    """Return (en_score, sv_score, en_hits, sv_hits) for lowercase word tokens."""
    en_hits = 0
    sv_hits = 0
    sv_diacritic_extra = 0

    for tok in tokens:
        if tok in _EN_STOPWORDS:
            en_hits += 1
        elif tok in _SV_STOPWORDS:
            sv_hits += 1
        elif _SV_DIACRITIC_RE.search(tok) and tok not in _SWEDISH_PROPER_NOUN_EXCLUSIONS:
            sv_diacritic_extra += 1

    # Swedish diacritic words (excluding common VGR/SE place names) are strong
    # morphological evidence of Swedish, weighted slightly below core stopwords
    # so isolated loanwords cannot override an otherwise clear English ad.
    en_score = float(en_hits)
    sv_score = float(sv_hits) + (0.65 * sv_diacritic_extra)
    return en_score, sv_score, en_hits, sv_hits + sv_diacritic_extra


def detect_ad_language(
    headline: Optional[str],
    description: Optional[str],
    metadata_lang: Optional[str] = None,
) -> tuple[DetectedLanguage, float, Optional[bool]]:
    """Deterministically classify a job ad as `'en'`, `'sv'`, or `'other'`.

    Uses Swedish diacritics (`åäöÅÄÖ`, excluding common Swedish place names),
    disjoint Swedish/English stopword density, and bilingual ad dampening.
    Description text dominates over headline text because Swedish tech ads
    frequently pair an English job title with a Swedish body description.

    Returns:
        `(detected_language, confidence, metadata_agrees)` where:
        - `detected_language`: `'en'`, `'sv'`, or `'other'`
        - `confidence`: float in `[0.0, 1.0]`
        - `metadata_agrees`: `True`/`False` if `metadata_lang` was provided, else `None`
    """
    norm_meta = _normalize_metadata_lang(metadata_lang)

    headline_tokens = [t.lower() for t in _TOKEN_RE.findall(headline or "")]
    desc_tokens = [t.lower() for t in _TOKEN_RE.findall(description or "")]

    h_en, h_sv, h_en_hits, h_sv_hits = _score_tokens(headline_tokens)
    d_en, d_sv, d_en_hits, d_sv_hits = _score_tokens(desc_tokens)

    # When a substantive description exists, down-weight the headline so an
    # English title like "Senior Backend Developer" does not distort a Swedish ad.
    headline_weight = 0.35 if len(desc_tokens) >= 15 else 1.0
    en_score = d_en + (headline_weight * h_en)
    sv_score = d_sv + (headline_weight * h_sv)
    total_tokens = len(desc_tokens) + len(headline_tokens)
    total_signal = en_score + sv_score

    if total_tokens == 0 or total_signal == 0.0:
        if norm_meta in ("en", "sv"):
            return norm_meta, 0.5, True
        detected: DetectedLanguage = "other"
        agrees = (detected == norm_meta) if norm_meta is not None else None
        return detected, 0.0, agrees

    # Reject non-EN/non-SV prose (e.g., German/French/Spanish) when a multi-sentence
    # ad has very low English/Swedish signal density (real EN/SV prose is typically 25-55%).
    signal_density = total_signal / max(total_tokens, 1)
    if total_tokens >= 15 and signal_density < 0.12:
        detected = "other"
        agrees = (detected == norm_meta) if norm_meta is not None else None
        return detected, round(max(0.5, 1.0 - signal_density * 4.0), 3), agrees

    # Detect genuinely bilingual ads (both languages have substantial presence).
    en_share = en_score / total_signal
    sv_share = sv_score / total_signal
    is_bilingual = (
        (d_en_hits + h_en_hits) >= 4
        and (d_sv_hits + h_sv_hits) >= 4
        and min(en_share, sv_share) >= 0.25
    )

    if sv_score > en_score:
        detected = "sv"
        dominant_share = sv_share
    elif en_score > sv_score:
        detected = "en"
        dominant_share = en_share
    else:
        # Exact tie: use metadata tiebreaker if available, else default to 'en'
        # only if metadata says 'en', otherwise 'sv' for Swedish market ads.
        if norm_meta in ("en", "sv"):
            detected = norm_meta
        else:
            detected = "sv"
        dominant_share = 0.5

    # Calibrate confidence in [0.0, 1.0]:
    # - Penalize very low evidence counts (e.g., 1-2 words in a short headline)
    # - Cap bilingual confidence at 0.72 to signal mixed-language ambiguity
    evidence_factor = min(1.0, total_signal / 6.0)
    raw_confidence = dominant_share * (0.6 + 0.4 * evidence_factor)
    if is_bilingual:
        raw_confidence = min(raw_confidence, 0.72)

    confidence = round(max(0.0, min(1.0, raw_confidence)), 3)
    agrees = (detected == norm_meta) if norm_meta is not None else None
    return detected, confidence, agrees


def compute_language_stats(detected_languages: Iterable[str]) -> LanguageStats:
    """Compute language counts and English ratio with zero-sample honesty."""
    en_count = 0
    sv_count = 0
    other_count = 0

    for lang in detected_languages:
        if lang == "en":
            en_count += 1
        elif lang == "sv":
            sv_count += 1
        elif lang == "other":
            other_count += 1
        else:
            raise ValueError(f"Unsupported detected language value: {lang!r}")

    total = en_count + sv_count + other_count
    english_ratio_pct = round((en_count / total) * 100.0, 1) if total > 0 else None

    return LanguageStats(
        sampled_ads_count=total,
        english_ads_count=en_count,
        swedish_ads_count=sv_count,
        other_lang_ads_count=other_count,
        english_ratio_pct=english_ratio_pct,
    )
