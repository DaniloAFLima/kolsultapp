"""Persona-driven employer pre-classification, direct-employer & non-target staffing exclusion rules."""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Any

from app.etl.registries import RegistryMatch

# Public sector Swedish org_nr prefixes (stat, kommun, region, församling/kyrka)
PUBLIC_SECTOR_PREFIXES = ("202100", "212000", "232100", "252000", "262000")

# Persona-aligned JobTech `occupation_field.label` sets for Tech, Data, Engineering, Industrial & Ops/Management
TECH_ENG_OCCUPATION_FIELDS: frozenset[str] = frozenset(
    {
        "Data/IT",
        "Yrken med teknisk inriktning",
        "Naturvetenskap",
    }
)

OPS_INDUSTRIAL_BIZ_OCCUPATION_FIELDS: frozenset[str] = frozenset(
    {
        "Industriell tillverkning",
        "Installation, drift, underhåll",
        "Administration, ekonomi, juridik",
        "Chefer och verksamhetsledare",
    }
)

CORE_TARGET_OCCUPATION_FIELDS: frozenset[str] = (
    TECH_ENG_OCCUPATION_FIELDS | OPS_INDUSTRIAL_BIZ_OCCUPATION_FIELDS
)

# Non-target sectors for our Tech/Data/Engineering/Ops MVP persona
EXCLUDED_NOISE_OCCUPATION_FIELDS: frozenset[str] = frozenset(
    {
        "Hotell, restaurang, storhushåll",
        "Hälso- och sjukvård",
        "Yrken med social inriktning",
        "Pedagogik",
        "Sanering och renhållning",
        "Kropps- och skönhetsvård",
        "Säkerhet och bevakning",
        "Naturbruk",
    }
)

BLUE_COLLAR_ONLY_FIELDS: frozenset[str] = frozenset(
    {
        "Transport, distribution, lager",
        "Bygg och anläggning",
        "Hantverk",
    }
)

NAME_KONSULT_RE = re.compile(
    r"\b(konsult\w*|consulting|advisory|teknikkonsult\w*|it-konsult\w*|engineering\s+services|"
    r"capgemini|alten|afry|sweco|combitech|hiq|knowit|sigma|semcon|aleido|knightec|etteplan|"
    r"bertrandt|tata\s+technologies|consid|cybercom|netlight|tietoevry|cgi|accenture|sogeti)\b",
    re.IGNORECASE,
)
NAME_BEMANNING_RE = re.compile(
    r"\b(bemanning\w*|staffing|rekrytering\w*|recruitment|temp\w*|manpower|personaluthyrning|"
    r"academic\s+work|randstad|adecco|experis|uniflex|lernia|poolia|studentconsulting|bravura)\b",
    re.IGNORECASE,
)
NAME_BROKER_RE = re.compile(
    r"\b(mäklare|broker\w*|ework|emagine|verama|brainville|cinode|keyman|nikita|tingent|"
    r"sourcing\s+partner|interim|a\s*society)\b",
    re.IGNORECASE,
)

BODY_BEMANNING_PATTERNS = [
    re.compile(r"\bbemanningsföretag\b", re.I),
    re.compile(r"\bbemanningsuppdrag\b", re.I),
    re.compile(r"\bpersonaluthyrning\b", re.I),
    re.compile(r"\buthyrd\s+konsult\b", re.I),
    re.compile(r"\bhyr\s+ut\s+personal\b", re.I),
    re.compile(r"\bauktoriserat\s+bemanningsföretag\b", re.I),
    re.compile(r"\bbemanning\s+och\s+rekrytering\b", re.I),
    re.compile(r"\brekrytering\s+och\s+bemanning\b", re.I),
    re.compile(r"\brekryteringsföretag\b", re.I),
    re.compile(r"\bvia\s+oss\s+hos\s+vår\s+kund\b", re.I),
    re.compile(r"\banställd\s+hos\s+oss\s+och\s+ut(hyrd|placerad)\b", re.I),
    re.compile(r"\bstaffing\s+(agency|company|firm|partner)\b", re.I),
    re.compile(r"\bfor\s+our\s+client\b", re.I),
    re.compile(r"\bon\s+behalf\s+of\s+our\s+client\b", re.I),
    re.compile(r"\bför\s+vår\s+kunds\s+räkning\b", re.I),
    re.compile(r"\btill\s+vår\s+kund\b", re.I),
    re.compile(r"\bhos\s+vår\s+kund\b", re.I),
    re.compile(r"\bvår\s+kund\s+söker\b", re.I),
]

BODY_KONSULT_PATTERNS = [
    re.compile(r"\bkonsultuppdrag\b", re.I),
    re.compile(r"\bkonsultbolag\b", re.I),
    re.compile(r"\bkonsultföretag\b", re.I),
    re.compile(r"\bteknikkonsult\w*\b", re.I),
    re.compile(r"\bit-konsult\w*\b", re.I),
    re.compile(r"\bmanagementkonsult\w*\b", re.I),
    re.compile(r"\bsom\s+konsult\s+hos\s+oss\b", re.I),
    re.compile(r"\bkonsultchef\b", re.I),
    re.compile(r"\bconsulting\s+(firm|company|assignment|services|partner)\b", re.I),
    re.compile(r"\bconsultancy\b", re.I),
    re.compile(r"\b(as\s+a\s+|our\s+|tech\s+|it\s+|engineering\s+|management\s+)consultant\b", re.I),
    re.compile(r"\bclient\s+(assignments?|engagements?)\b", re.I),
    re.compile(r"\bom\s+uppdraget\b", re.I),
    re.compile(r"\btill\s+ett\s+\w+\s+uppdrag\b", re.I),
]

BODY_BROKER_PATTERNS = [
    re.compile(r"\bkonsultmäklare\b", re.I),
    re.compile(r"\bunderkonsult\w*\b", re.I),
    re.compile(r"\bramavtal\b", re.I),
    re.compile(r"\bsubcontract\w*\b", re.I),
    re.compile(r"\bfreelance\s+(consultant|network)\b", re.I),
    re.compile(r"\begenföretagare\s+.*konsult\b", re.I),
    re.compile(r"\binterim(skonsult|suppdrag|schef)?\b", re.I),
]

DIRECT_EMPLOYER_NAME_RE = re.compile(
    r"\b(kommun|stad|region\w*|universitet|högskola|sjukhus|vårdcentral|apotek|"
    r"förskola|gymnasium|skola|kyrka|församling|polismyndigheten|skatteverket|"
    r"trafikverket|försäkringskassan|arbetsförmedlingen|myndighet|stiftelsen|"
    r"restaurang|hotell|hotel|bageri|café|kafé|livsmedel|ica\b|coop\b|willys|hemköp|"
    r"fastighet\w*|bostads\w*|åkeri|transport\b|logistik\b|bygg\b|entreprenad|"
    r"måleri|elinstallation|vvs|städ\b|lokalvård|frisör|tandvård|veterinär|"
    r"försäkring|bank\b|finans\b|energi\b|volvo\b|skf\b|astrazeneca|essity|"
    r"stena\b|polestar|zeekr|geely|ericsson|saab\b|gkn\b|nordea|seb\b|handelsbanken|"
    r"swedbank|liseberg|göteborgs\s+spårvägar|västtrafik|chalmers|capio|attendo|"
    r"göteborgsfamiljen|telemarketing|sales\s+tm|"
    r"axis\s+communications|siemens\s+energy|siemens\b|scania\b|spotify\b|klarna\b|"
    r"atlas\s+copco|tetra\s+pak|alfa\s+laval|sandvik\b|ikea\b|vattenfall|electrolux|"
    r"husqvarna|epiroc|autoliv|securitas|postnord|fortnox|telia\b|telenor|tele2)\b",
    re.IGNORECASE,
)

# Explicit non-target niche staffing name cues (hospitality, medical/nurse, cleaning)
NON_TARGET_STAFFING_NAME_RE = re.compile(
    r"\b(hospitality|dryck|vård\w*|medcura|läkar\w*|sjukskötersk\w*|nurse\w*|care\s+staffing|"
    r"bemanning\s+vård|hemtjänst|restaurangbemanning)\b",
    re.IGNORECASE,
)

UNDANBER_RE = re.compile(
    r"[^\n.!?]*\bundanber\s+oss\b[^\n.!?]*[.!?]?",
    re.IGNORECASE,
)


@dataclass
class HeuristicEvaluation:
    is_candidate: bool
    is_recall_candidate: bool
    eligibility_status: str
    exclusion_reason: str | None
    suspected_model: str | None
    persona_score: float = 0.0
    tech_eng_ads: int = 0
    ops_biz_ads: int = 0
    target_ads: int = 0
    signals: list[str] = field(default_factory=list)


def evaluate_employer_candidate(
    org_nr: str,
    name: str,
    ads: Sequence[dict[str, Any]],
    registry_match: RegistryMatch | None = None,
    *,
    live_ads_count: int | None = None,
) -> HeuristicEvaluation:
    """Evaluate whether an employer is a persona-aligned consulting/staffing/broker candidate."""
    signals: list[str] = []

    if org_nr.startswith(PUBLIC_SECTOR_PREFIXES):
        return HeuristicEvaluation(
            is_candidate=False,
            is_recall_candidate=False,
            eligibility_status="excluded_direct_employer",
            exclusion_reason="public_sector_org_nr_prefix",
            suspected_model=None,
            signals=[f"public_prefix:{org_nr[:6]}"],
        )

    in_kf_auth = bool(registry_match and registry_match.has_almega_kompetensforetagen)
    in_kf_member = bool(registry_match and registry_match.is_kf_member)
    in_if_member = bool(registry_match and registry_match.has_innovationsforetagen)
    strong_registry = in_kf_auth or in_kf_member or in_if_member

    if len(ads) == 0 and not strong_registry:
        return HeuristicEvaluation(
            is_candidate=False,
            is_recall_candidate=False,
            eligibility_status="excluded_solo_ab",
            exclusion_reason="zero_active_ads_and_no_registry",
            suspected_model=None,
            signals=[],
        )

    # 1. Inspect JobTech occupation_field distribution for persona alignment
    tech_eng_ads = 0
    ops_biz_ads = 0
    noise_ads = 0
    blue_collar_ads = 0
    has_any_field = False

    for ad in ads:
        field_label = str((ad.get("occupation_field") or {}).get("label") or "").strip()
        if not field_label:
            continue
        has_any_field = True
        if field_label in TECH_ENG_OCCUPATION_FIELDS:
            tech_eng_ads += 1
        elif field_label in OPS_INDUSTRIAL_BIZ_OCCUPATION_FIELDS:
            ops_biz_ads += 1
        elif field_label in EXCLUDED_NOISE_OCCUPATION_FIELDS:
            noise_ads += 1
        elif field_label in BLUE_COLLAR_ONLY_FIELDS:
            blue_collar_ads += 1

    target_ads = tech_eng_ads + ops_biz_ads
    n_ads = max(len(ads), 1)
    noise_ratio = noise_ads / n_ads
    blue_collar_ratio = blue_collar_ads / n_ads

    # Exclude pure hospitality, healthcare/nursing, social, education, cleaning, or blue-collar-only staffing
    if NON_TARGET_STAFFING_NAME_RE.search(name) and tech_eng_ads == 0:
        return HeuristicEvaluation(
            is_candidate=False,
            is_recall_candidate=False,
            eligibility_status="excluded_out_of_scope",
            exclusion_reason="non_target_niche_staffing",
            suspected_model=None,
            signals=["non_target_name"],
        )

    if has_any_field:
        if target_ads == 0:
            return HeuristicEvaluation(
                is_candidate=False,
                is_recall_candidate=False,
                eligibility_status="excluded_out_of_scope",
                exclusion_reason="non_target_occupation_field",
                suspected_model=None,
                signals=[f"noise_ads={noise_ads}", f"blue_collar_ads={blue_collar_ads}"],
            )
        if noise_ratio >= 0.60 and tech_eng_ads == 0:
            return HeuristicEvaluation(
                is_candidate=False,
                is_recall_candidate=False,
                eligibility_status="excluded_out_of_scope",
                exclusion_reason="dominated_by_non_target_occupation_field",
                suspected_model=None,
                signals=[f"noise_ratio={noise_ratio:.2f}"],
            )
        if blue_collar_ratio >= 0.70 and tech_eng_ads == 0:
            return HeuristicEvaluation(
                is_candidate=False,
                is_recall_candidate=False,
                eligibility_status="excluded_out_of_scope",
                exclusion_reason="blue_collar_only_staffing",
                suspected_model=None,
                signals=[f"blue_collar_ratio={blue_collar_ratio:.2f}"],
            )

    name_konsult = bool(NAME_KONSULT_RE.search(name))
    name_bemanning = bool(NAME_BEMANNING_RE.search(name))
    name_broker = bool(NAME_BROKER_RE.search(name))
    name_direct = bool(DIRECT_EMPLOYER_NAME_RE.search(name))

    bemanning_hits = 0
    konsult_hits = 0
    broker_hits = 0

    for ad in ads:
        raw_text = f"{ad.get('headline') or ''}\n{(ad.get('description') or {}).get('text') or ''}"
        text = UNDANBER_RE.sub(" ", raw_text)
        if any(p.search(text) for p in BODY_BEMANNING_PATTERNS):
            bemanning_hits += 1
        if any(p.search(text) for p in BODY_KONSULT_PATTERNS):
            konsult_hits += 1
        if any(p.search(text) for p in BODY_BROKER_PATTERNS):
            broker_hits += 1

    bem_ratio = bemanning_hits / n_ads
    kon_ratio = konsult_hits / n_ads
    brk_ratio = broker_hits / n_ads

    if in_kf_auth:
        signals.append("Almega_Kompetensforetagen_Authorized")
    elif in_kf_member:
        signals.append("Almega_Kompetensforetagen_Member")
    if in_if_member:
        signals.append("Innovationsforetagen_Member")
    if name_konsult:
        signals.append("name:konsult")
    if name_bemanning:
        signals.append("name:bemanning")
    if name_broker:
        signals.append("name:broker")

    strong_name = (name_konsult or name_bemanning or name_broker) and not name_direct
    strong_body = not name_direct and (
        (bem_ratio >= 0.40 or kon_ratio >= 0.40 or brk_ratio >= 0.40)
        or (
            (bemanning_hits + konsult_hits + broker_hits) >= 3
            and (bem_ratio + kon_ratio + brk_ratio) >= 0.35
        )
    )

    if not (strong_registry or strong_name or strong_body):
        is_recall = (not name_direct) and (tech_eng_ads >= 3 or target_ads >= 8)
        return HeuristicEvaluation(
            is_candidate=False,
            is_recall_candidate=is_recall,
            eligibility_status="excluded_direct_employer" if name_direct else "pending_review",
            exclusion_reason="direct_employer_name" if name_direct else "no_consulting_staffing_signal",
            suspected_model=None,
            persona_score=round(tech_eng_ads * 3.0 + ops_biz_ads * 1.2, 2),
            tech_eng_ads=tech_eng_ads,
            ops_biz_ads=ops_biz_ads,
            target_ads=target_ads,
            signals=signals,
        )

    if name_broker or (brk_ratio >= 0.35 and not in_kf_auth):
        model = "Konsultmäklare"
    elif (in_kf_auth or in_kf_member) and in_if_member:
        model = "Hybrid"
    elif in_if_member:
        model = "Hybrid" if bem_ratio >= 0.45 else "Konsultbolag"
    elif in_kf_auth or in_kf_member:
        model = "Hybrid" if (name_konsult or kon_ratio >= 0.45) else "Bemanning"
    elif name_bemanning and name_konsult:
        model = "Hybrid"
    elif name_bemanning or (bem_ratio >= 0.40 and bem_ratio > kon_ratio):
        model = "Bemanning"
    elif name_konsult or kon_ratio >= 0.30:
        model = "Konsultbolag"
    else:
        model = "Hybrid"

    # Persona-driven relevance score (replaces raw total ad-volume ranking):
    # - Tech/Data/IT & Engineering ads weighted 3.0x
    # - Industrial/Ops/Business/Management ads weighted 1.2x
    # - Bonus for Innovationsföretagen (+10), Konsultbolag/Konsultmäklare (+6), and currently live ads (+4)
    effective_live = live_ads_count if live_ads_count is not None else len(ads)
    score = (
        (tech_eng_ads * 3.0)
        + (ops_biz_ads * 1.2)
        + (10.0 if in_if_member else 0.0)
        + (6.0 if model in ("Konsultbolag", "Konsultmäklare") else 0.0)
        + (4.0 if effective_live > 0 else 0.0)
    )

    return HeuristicEvaluation(
        is_candidate=True,
        is_recall_candidate=False,
        eligibility_status="eligible",
        exclusion_reason=None,
        suspected_model=model,
        persona_score=round(score, 2),
        tech_eng_ads=tech_eng_ads,
        ops_biz_ads=ops_biz_ads,
        target_ads=target_ads,
        signals=signals,
    )
