#!/usr/bin/env python3
"""
Phase 1 Empirical Validation Script: JobTech APIs & Swedish Public Registries
Scoped strictly by config/appConfig.json (Gothenburg / Västra Götaland MVP).

Zero external dependencies (Python 3.12 stdlib only).
Caches raw responses under gitignored data/cache/.
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = REPO_ROOT / "config" / "appConfig.json"
CACHE_JOBTECH_DIR = REPO_ROOT / "data" / "cache" / "jobtech"
CACHE_REGISTRIES_DIR = REPO_ROOT / "data" / "cache" / "registries"

JOBSEARCH_BASE = "https://jobsearch.api.jobtechdev.se/search"
HISTORICAL_BASE = "https://historical.api.jobtechdev.se/search"

# JobTech Search API hard cap: offset + limit <= 2000
JOBTECH_MAX_WINDOW = 2000
PAGE_LIMIT = 100
POLITE_DELAY_SEC = 0.12

# Public sector Swedish org_nr prefixes (stat, kommun, region, församling/kyrka)
PUBLIC_SECTOR_PREFIXES = ("202100", "212000", "232100", "252000", "262000")

# Deterministic EN vs SV stopword lists
SV_STOPWORDS = frozenset({
    "och", "att", "det", "som", "för", "med", "till", "den", "har", "inte",
    "ett", "om", "på", "är", "av", "vi", "du", "din", "dina", "vår", "våra",
    "söker", "hos", "inom", "samt", "eller", "från", "kan", "ska", "skall",
    "erfarenhet", "arbete", "arbeta", "tjänsten", "rollen", "ansökan",
    "välkommen", "arbetsuppgifter", "kvalifikationer", "företag", "uppdrag",
    "utveckling", "kunskap", "gärna", "mycket", "bra", "stor", "olika",
})

EN_STOPWORDS = frozenset({
    "and", "the", "to", "of", "in", "for", "with", "on", "is", "are", "you",
    "we", "our", "your", "that", "this", "will", "be", "have", "from", "as",
    "at", "by", "an", "or", "not", "all", "can", "about", "role", "team",
    "experience", "work", "working", "skills", "looking", "join", "apply",
    "company", "position", "responsibilities", "requirements", "strong",
    "development", "solutions", "engineering", "business", "support",
})

# Consulting / Staffing / Broker structural signals
NAME_KONSULT_RE = re.compile(
    r"\b(konsult\w*|consulting|advisory|teknikkonsult\w*|it-konsult\w*|engineering\s+services)\b",
    re.IGNORECASE,
)
NAME_BEMANNING_RE = re.compile(
    r"\b(bemanning\w*|staffing|rekrytering\w*|recruitment|temp\w*|manpower|personaluthyrning|care\s+staffing|nurse\w*|läkar\w*bemanning)\b",
    re.IGNORECASE,
)
NAME_BROKER_RE = re.compile(
    r"\b(mäklare|broker\w*|ework|emagine|verama|brainville|cinode|keyman|nikita|tingent|sourcing\s+partner)\b",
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
    re.compile(r"\bteknik,\s+design\s+och\s+rådgivning\b", re.I),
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

# Non-consulting direct employer name patterns (used as negative signal unless Almega/IF member)
DIRECT_EMPLOYER_NAME_RE = re.compile(
    r"\b(kommun|stad|region\w*|universitet|högskola|sjukhus|vårdcentral|apotek|"
    r"förskola|gymnasium|skola|kyrka|församling|polismyndigheten|skatteverket|"
    r"trafikverket|försäkringskassan|arbetsförmedlingen|myndighet|stiftelsen|"
    r"restaurang|hotell|hotel|bageri|café|kafé|livsmedel|ica\b|coop\b|willys|hemköp|"
    r"fastighet\w*|bostads\w*|åkeri|transport\b|logistik\b|bygg\b|entreprenad|"
    r"måleri|elinstallation|vvs|städ\b|lokalvård|frisör|tandvård|veterinär|"
    r"försäkring|bank\b|finans\b|energi\b|volvo\b|skf\b|astrazeneca|essity|"
    r"stena\b|polestar|zeekr|geely|ericsson|saab\b|gkn\b|nordea|seb\b|handelsbanken|"
    r"swedbank|liseberg|göteborgs\s+spårvägar|västtrafik|chalmers)\b",
    re.IGNORECASE,
)


def load_config() -> dict[str, Any]:
    with CONFIG_PATH.open("r", encoding="utf-8") as fh:
        return json.load(fh)


def build_user_agent(cfg: dict[str, Any]) -> str:
    brand_name = cfg["brand"]["name"]
    template = cfg["brand"]["userAgentTemplate"]
    return template.format(brandName=brand_name)


def luhn_check(digits_10: str) -> bool:
    """Validate Swedish 10-digit organisationsnummer Luhn checksum."""
    if not re.fullmatch(r"[0-9]{10}", digits_10):
        return False
    total = 0
    for idx, ch in enumerate(digits_10[:-1]):
        val = int(ch) * (2 if idx % 2 == 0 else 1)
        total += val // 10 + val % 10
    check = (10 - (total % 10)) % 10
    return check == int(digits_10[-1])


def normalize_org_nr(raw: Any) -> tuple[str | None, str]:
    """
    Normalize Swedish organisationsnummer to canonical 10 digits.
    Returns (normalized_10_digits_or_None, status_code).
    Status codes:
      - 'valid': 10 digits, 3rd digit >= 2 (legal entity), passes Luhn
      - 'valid_person_or_sole_prop': 10 digits, 3rd digit < 2, passes Luhn
      - 'missing': None or empty string
      - 'invalid_format': non-10-digit after cleaning
      - 'invalid_luhn': 10 digits, fails Luhn check
    """
    if raw is None:
        return None, "missing"
    text = str(raw).strip()
    if not text:
        return None, "missing"
    digits = re.sub(r"[^0-9]", "", text)
    if len(digits) == 12 and digits.startswith("16"):
        digits = digits[2:]
    if len(digits) != 10:
        return None, "invalid_format"
    if not luhn_check(digits):
        return None, "invalid_luhn"
    if int(digits[2]) < 2:
        return digits, "valid_person_or_sole_prop"
    return digits, "valid"


def http_get_json(
    url: str, user_agent: str, timeout: int = 30, retries: int = 4
) -> tuple[int, Any]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": user_agent, "Accept": "application/json"},
    )
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            last_err = exc
            if exc.code in (429, 500, 502, 503, 504) and attempt < retries - 1:
                time.sleep(1.5 * (2 ** attempt))
                continue
            raise
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_err = exc
            if attempt < retries - 1:
                time.sleep(1.5 * (2 ** attempt))
                continue
            raise
    raise RuntimeError(f"Failed GET {url}: {last_err}")


def http_probe(url: str, user_agent: str, timeout: int = 15) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": user_agent})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            ct = resp.headers.get("Content-Type", "")
            raw = resp.read(2048)
            return {
                "url": url,
                "final_url": resp.url,
                "status": resp.status,
                "content_type": ct,
                "bytes_sampled": len(raw),
                "ok": True,
            }
    except urllib.error.HTTPError as exc:
        return {
            "url": url,
            "status": exc.code,
            "reason": str(exc.reason),
            "ok": False,
        }
    except Exception as exc:
        return {"url": url, "status": None, "error": str(exc), "ok": False}


def fetch_jobtech_slice(
    base_url: str,
    params: dict[str, str],
    user_agent: str,
    start_dt: dt.datetime | None = None,
    end_dt: dt.datetime | None = None,
    depth: int = 0,
) -> tuple[list[dict[str, Any]], int, list[dict[str, Any]]]:
    """
    Fetch all ads for a JobTech Search query, recursively splitting by
    published-after / published-before if total > JOBTECH_MAX_WINDOW (2000).
    Returns (hits, total_reported_at_root, slice_log).
    """
    q = dict(params)
    if start_dt is not None:
        q["published-after"] = start_dt.strftime("%Y-%m-%dT%H:%M:%S")
    if end_dt is not None:
        q["published-before"] = end_dt.strftime("%Y-%m-%dT%H:%M:%S")

    probe_q = dict(q, limit="1", offset="0")
    url = f"{base_url}?{urllib.parse.urlencode(probe_q)}"
    _, probe_data = http_get_json(url, user_agent)
    total = int(probe_data.get("total", {}).get("value", 0))
    time.sleep(POLITE_DELAY_SEC)

    slice_log: list[dict[str, Any]] = []
    if total == 0:
        return [], 0, slice_log

    if total > JOBTECH_MAX_WINDOW and depth < 6:
        # Establish bounds if not yet set: active Platsbanken ads cluster in last 60 days
        now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)
        if start_dt is None and end_dt is None:
            pivot = (now - dt.timedelta(days=14)).replace(microsecond=0)
            left_hits, _, left_log = fetch_jobtech_slice(
                base_url, params, user_agent, None, pivot, depth + 1
            )
            right_hits, _, right_log = fetch_jobtech_slice(
                base_url, params, user_agent, pivot, now + dt.timedelta(days=1), depth + 1
            )
            return left_hits + right_hits, total, left_log + right_log
        elif start_dt is None and end_dt is not None:
            pivot = (end_dt - dt.timedelta(days=30)).replace(microsecond=0)
            left_hits, _, left_log = fetch_jobtech_slice(
                base_url, params, user_agent, None, pivot, depth + 1
            )
            right_hits, _, right_log = fetch_jobtech_slice(
                base_url, params, user_agent, pivot, end_dt, depth + 1
            )
            return left_hits + right_hits, total, left_log + right_log
        elif start_dt is not None and end_dt is not None:
            mid_dt = (start_dt + (end_dt - start_dt) / 2).replace(microsecond=0)
            if mid_dt > start_dt and mid_dt < end_dt:
                left_hits, _, left_log = fetch_jobtech_slice(
                    base_url, params, user_agent, start_dt, mid_dt, depth + 1
                )
                right_hits, _, right_log = fetch_jobtech_slice(
                    base_url, params, user_agent, mid_dt, end_dt, depth + 1
                )
                return left_hits + right_hits, total, left_log + right_log

    # Paginate cleanly up to min(total, JOBTECH_MAX_WINDOW)
    hits: list[dict[str, Any]] = []
    cap = min(total, JOBTECH_MAX_WINDOW)
    print(
        f"  [Slice depth={depth}] after={q.get('published-after')} before={q.get('published-before')} -> fetching {cap}/{total} ads...",
        flush=True,
    )
    for offset in range(0, cap, PAGE_LIMIT):
        page_q = dict(q, limit=str(PAGE_LIMIT), offset=str(offset))
        page_url = f"{base_url}?{urllib.parse.urlencode(page_q)}"
        _, page_data = http_get_json(page_url, user_agent)
        batch = page_data.get("hits", [])
        hits.extend(batch)
        time.sleep(POLITE_DELAY_SEC)
        if len(batch) < PAGE_LIMIT:
            break

    slice_log.append({
        "published_after": q.get("published-after"),
        "published_before": q.get("published-before"),
        "reported_total": total,
        "fetched": len(hits),
        "depth": depth,
    })
    return hits, total, slice_log


def detect_language_deterministic(headline: str, description: str) -> tuple[str, dict[str, Any]]:
    """
    Deterministic EN vs SV classifier using Swedish diacritics (åäö) and
    high-frequency function/recruiting stopwords.
    """
    text = f"{headline or ''} {description or ''}"
    tokens = re.findall(r"[a-zA-ZåäöÅÄÖéÉ]+", text.lower())
    if not tokens:
        return "UNKNOWN", {"sv_hits": 0, "en_hits": 0, "sv_diacritics": 0, "tokens": 0}

    sv_hits = sum(1 for t in tokens if t in SV_STOPWORDS)
    en_hits = sum(1 for t in tokens if t in EN_STOPWORDS)
    sv_diacritics = sum(1 for ch in text.lower() if ch in "åäö")
    # Diacritic density per 100 chars
    diacritic_rate = (sv_diacritics / max(len(text), 1)) * 100.0

    sv_score = sv_hits + (3.0 if diacritic_rate >= 1.5 else (1.0 if sv_diacritics >= 3 else 0.0))
    en_score = float(en_hits)

    if en_score >= 4 and en_score > sv_score * 1.4 and diacritic_rate < 1.2:
        lang = "EN"
    elif sv_score >= 3 and sv_score >= en_score:
        lang = "SV"
    elif en_score > sv_score and en_score >= 2:
        lang = "EN"
    elif sv_diacritics >= 2 or sv_score > 0:
        lang = "SV"
    else:
        lang = "OTHER"

    return lang, {
        "sv_hits": sv_hits,
        "en_hits": en_hits,
        "sv_diacritics": sv_diacritics,
        "diacritic_rate": round(diacritic_rate, 2),
        "tokens": len(tokens),
    }


def fetch_almega_wp_members(
    api_url: str, cache_file: Path, user_agent: str, refresh: bool
) -> list[dict[str, Any]]:
    """
    Fetch and decode public Almega/Innovationsföretagen WordPress Member-search
    `data-members` base64+deflate payload.
    """
    if cache_file.exists() and not refresh:
        return json.loads(cache_file.read_text(encoding="utf-8"))

    _, page = http_get_json(api_url, user_agent)
    html = page.get("content", {}).get("rendered", "")
    m = re.search(r'data-members="([^"]+)"', html)
    if not m:
        return []
    raw = base64.b64decode(m.group(1))
    records = json.loads(zlib.decompress(raw, -zlib.MAX_WBITS).decode("utf-8"))
    cache_file.parent.mkdir(parents=True, exist_ok=True)
    cache_file.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
    return records


def recursively_scan_keys(obj: Any, prefix: str = "") -> set[str]:
    keys: set[str] = set()
    if isinstance(obj, dict):
        for k, v in obj.items():
            full = f"{prefix}.{k}" if prefix else k
            keys.add(full)
            if isinstance(v, dict):
                keys.update(recursively_scan_keys(v, full))
            elif isinstance(v, list) and v and isinstance(v[0], dict):
                keys.update(recursively_scan_keys(v[0], f"{full}[]"))
    return keys


def classify_employer(
    org_nr: str,
    name: str,
    ads: list[dict[str, Any]],
    kf_auth_set: set[str],
    kf_member_set: set[str],
    if_member_set: set[str],
) -> dict[str, Any]:
    """
    Multi-signal heuristic pre-classification separating true consulting,
    staffing, and broker firms from direct/public employers.
    """
    signals: list[str] = []
    is_public = org_nr.startswith(PUBLIC_SECTOR_PREFIXES)
    in_kf_auth = org_nr in kf_auth_set
    in_kf_member = org_nr in kf_member_set
    in_if_member = org_nr in if_member_set

    if is_public:
        return {
            "included": False,
            "exclusion_reason": "public_sector_org_nr_prefix",
            "suspected_model": None,
            "signals": [f"public_prefix:{org_nr[:6]}"],
        }

    name_konsult = bool(NAME_KONSULT_RE.search(name))
    name_bemanning = bool(NAME_BEMANNING_RE.search(name))
    name_broker = bool(NAME_BROKER_RE.search(name))
    name_direct = bool(DIRECT_EMPLOYER_NAME_RE.search(name))

    bemanning_ad_hits = 0
    konsult_ad_hits = 0
    broker_ad_hits = 0

    undanber_re = re.compile(
        r"[^\n.!?]*\bundanber\s+oss\b[^\n.!?]*[.!?]?", re.IGNORECASE
    )

    for ad in ads:
        raw_text = f"{ad.get('headline') or ''}\n{(ad.get('description') or {}).get('text') or ''}"
        text = undanber_re.sub(" ", raw_text)
        if any(p.search(text) for p in BODY_BEMANNING_PATTERNS):
            bemanning_ad_hits += 1
        if any(p.search(text) for p in BODY_KONSULT_PATTERNS):
            konsult_ad_hits += 1
        if any(p.search(text) for p in BODY_BROKER_PATTERNS):
            broker_ad_hits += 1

    n_ads = len(ads)
    bem_ratio = bemanning_ad_hits / max(n_ads, 1)
    kon_ratio = konsult_ad_hits / max(n_ads, 1)
    brk_ratio = broker_ad_hits / max(n_ads, 1)

    if in_kf_auth:
        signals.append("Almega_Kompetensforetagen_Authorized")
    elif in_kf_member:
        signals.append("Almega_Kompetensforetagen_Member")
    if in_if_member:
        signals.append("Innovationsforetagen_Member")
    if name_konsult:
        signals.append("name:konsult/consulting")
    if name_bemanning:
        signals.append("name:bemanning/staffing/rekrytering")
    if name_broker:
        signals.append("name:broker")
    if bemanning_ad_hits > 0:
        signals.append(f"body:staffing({bemanning_ad_hits}/{n_ads})")
    if konsult_ad_hits > 0:
        signals.append(f"body:konsult({konsult_ad_hits}/{n_ads})")
    if broker_ad_hits > 0:
        signals.append(f"body:broker({broker_ad_hits}/{n_ads})")

    # Inclusion logic:
    # 1) Authoritative Almega Kompetensföretagen or Innovationsföretagen membership
    # 2) Explicit consulting/staffing/broker employer name (unless strong direct-employer clash)
    # 3) Strong ad-body consulting/staffing/broker ratio (>= 40% of ads, or >= 2 matching ads with >= 25% ratio) AND not a direct-employer name
    strong_registry = in_kf_auth or in_kf_member or in_if_member
    strong_name = (name_konsult or name_bemanning or name_broker) and not name_direct
    strong_body = (
        not name_direct
        and (
            (bem_ratio >= 0.40 or kon_ratio >= 0.40 or brk_ratio >= 0.40)
            or ((bemanning_ad_hits + konsult_ad_hits + broker_ad_hits) >= 3 and (bem_ratio + kon_ratio + brk_ratio) >= 0.35)
        )
    )

    included = strong_registry or strong_name or strong_body
    if not included:
        reason = "direct_employer_name" if name_direct else "no_consulting_staffing_signal"
        return {
            "included": False,
            "exclusion_reason": reason,
            "suspected_model": None,
            "signals": signals,
        }

    # Heuristic model assignment (strictly within appConfig taxonomy)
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

    return {
        "included": True,
        "exclusion_reason": None,
        "suspected_model": model,
        "signals": signals,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate JobTech APIs & Swedish registries for VGR/Gothenburg.")
    parser.add_argument("--refresh", action="store_true", help="Ignore cached files and re-fetch live APIs.")
    parser.add_argument("--full-vgr", action="store_true", help="Fetch full active Västra Götaland pool (region=14) in addition to Göteborg (1480).")
    args = parser.parse_args()

    cfg = load_config()
    ua = build_user_agent(cfg)
    county_code = cfg["scope"]["county"]["code"]
    county_name = cfg["scope"]["county"]["name"]
    muni_code = cfg["scope"]["primaryMunicipality"]["code"]
    muni_name = cfg["scope"]["primaryMunicipality"]["name"]
    lookback_days = int(cfg["scope"]["lookbackDaysDefault"])

    CACHE_JOBTECH_DIR.mkdir(parents=True, exist_ok=True)
    CACHE_REGISTRIES_DIR.mkdir(parents=True, exist_ok=True)

    print(f"[Config] Region: {county_name} ({county_code}) | Primary: {muni_name} ({muni_code}) | Lookback: {lookback_days}d", flush=True)
    print(f"[Config] User-Agent: {ua}", flush=True)

    # 1. Fetch FULL active ads for Göteborg (municipality=1480)
    gbg_cache = CACHE_JOBTECH_DIR / f"active_muni_{muni_code}.json"
    if gbg_cache.exists() and not args.refresh:
        print(f"[Cache] Loading {gbg_cache}", flush=True)
        gbg_payload = json.loads(gbg_cache.read_text(encoding="utf-8"))
        gbg_ads = gbg_payload["hits"]
        muni_reported_total = gbg_payload["reported_total"]
        gbg_slices = gbg_payload["slices"]
    else:
        print(f"[Live] Fetching active JobTech Search ads for municipality={muni_code} ({muni_name})...", flush=True)
        raw_hits, muni_reported_total, gbg_slices = fetch_jobtech_slice(
            JOBSEARCH_BASE, {"municipality": muni_code}, ua
        )
        dedup: dict[str, dict[str, Any]] = {}
        for h in raw_hits:
            ad_id = str(h.get("id"))
            if ad_id not in dedup:
                dedup[ad_id] = h
        gbg_ads = list(dedup.values())
        gbg_payload = {
            "fetched_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "municipality_code": muni_code,
            "reported_total": muni_reported_total,
            "unique_fetched": len(gbg_ads),
            "slices": gbg_slices,
            "hits": gbg_ads,
        }
        gbg_cache.write_text(json.dumps(gbg_payload, ensure_ascii=False), encoding="utf-8")
        print(f"[Live] Cached {len(gbg_ads)} unique {muni_name} ads (reported total={muni_reported_total}) in {len(gbg_slices)} slices.", flush=True)

    # Probe Västra Götaland (region=14) total active volume + occupation-field stats
    vgr_probe_cache = CACHE_JOBTECH_DIR / f"probe_region_{county_code}.json"
    if vgr_probe_cache.exists() and not args.refresh:
        vgr_probe = json.loads(vgr_probe_cache.read_text(encoding="utf-8"))
    else:
        _, vgr_probe = http_get_json(
            f"{JOBSEARCH_BASE}?region={county_code}&limit=0&stats=occupation-field&stats.limit=30",
            ua,
        )
        vgr_probe_cache.write_text(json.dumps(vgr_probe, ensure_ascii=False, indent=2), encoding="utf-8")
    vgr_reported_total = int(vgr_probe.get("total", {}).get("value", 0))

    vgr_ads = gbg_ads
    vgr_slices = gbg_slices
    if args.full_vgr:
        vgr_cache = CACHE_JOBTECH_DIR / f"active_region_{county_code}.json"
        if vgr_cache.exists() and not args.refresh:
            vgr_payload = json.loads(vgr_cache.read_text(encoding="utf-8"))
            vgr_ads = vgr_payload["hits"]
            vgr_slices = vgr_payload["slices"]
        else:
            print(f"[Live] Fetching full active VGR ads for region={county_code}...", flush=True)
            raw_vgr, _, vgr_slices = fetch_jobtech_slice(JOBSEARCH_BASE, {"region": county_code}, ua)
            vgr_ads = list({str(h.get("id")): h for h in raw_vgr}.values())
            vgr_cache.write_text(
                json.dumps({"reported_total": vgr_reported_total, "slices": vgr_slices, "hits": vgr_ads}, ensure_ascii=False),
                encoding="utf-8",
            )

    print(f"[Volume] Active {muni_name} ({muni_code}): {len(gbg_ads)} unique fetched / {muni_reported_total} reported", flush=True)
    print(f"[Volume] Active {county_name} ({county_code}): {vgr_reported_total} reported total", flush=True)

    # 2. Probe JobTech Historical API (90-day lookback)
    hist_cache = CACHE_JOBTECH_DIR / f"historical_probe_{lookback_days}d.json"
    if hist_cache.exists() and not args.refresh:
        hist_info = json.loads(hist_cache.read_text(encoding="utf-8"))
    else:
        today = dt.date.today()
        d_from = (today - dt.timedelta(days=lookback_days)).isoformat() + "T00:00:00"
        d_to = today.isoformat() + "T23:59:59"
        _, h_muni = http_get_json(
            f"{HISTORICAL_BASE}?municipality={muni_code}&historical-from={d_from}&historical-to={d_to}&limit=1",
            ua,
        )
        time.sleep(POLITE_DELAY_SEC)
        _, h_reg = http_get_json(
            f"{HISTORICAL_BASE}?region={county_code}&historical-from={d_from}&historical-to={d_to}&limit=1",
            ua,
        )
        hist_info = {
            "probed_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "historical_from": d_from,
            "historical_to": d_to,
            "muni_total": h_muni.get("total", {}).get("value"),
            "muni_positions": h_muni.get("positions"),
            "region_total": h_reg.get("total", {}).get("value"),
            "region_positions": h_reg.get("positions"),
            "auth_required": False,
        }
        hist_cache.write_text(json.dumps(hist_info, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[Historical {lookback_days}d] {muni_name}: {hist_info['muni_total']} ads | {county_name}: {hist_info['region_total']} ads")

    # 3. Fetch & cache public Almega Kompetensföretagen & Innovationsföretagen directories
    print("[Registries] Loading Almega Kompetensföretagen & Innovationsföretagen public directories...")
    kf_auth_recs = fetch_almega_wp_members(
        "https://www.kompetensforetagen.se/api/wp/v2/pages/18692",
        CACHE_REGISTRIES_DIR / "kompetensforetagen_authorized.json",
        ua,
        args.refresh,
    )
    kf_all_recs = fetch_almega_wp_members(
        "https://www.kompetensforetagen.se/api/wp/v2/pages/1990",
        CACHE_REGISTRIES_DIR / "kompetensforetagen_all_members.json",
        ua,
        args.refresh,
    )
    if_all_recs = fetch_almega_wp_members(
        "https://www.innovationsforetagen.se/api/wp/v2/pages/7288",
        CACHE_REGISTRIES_DIR / "innovationsforetagen_members.json",
        ua,
        args.refresh,
    )

    def extract_org_set(recs: list[dict[str, Any]]) -> set[str]:
        out: set[str] = set()
        for r in recs:
            norm, status = normalize_org_nr(r.get("orgnr"))
            if norm and status == "valid":
                out.add(norm)
        return out

    kf_auth_set = extract_org_set(kf_auth_recs)
    kf_member_set = extract_org_set(kf_all_recs)
    if_member_set = extract_org_set(if_all_recs)
    print(
        f"[Registries] KF Authorized: {len(kf_auth_recs)} ({len(kf_auth_set)} valid org_nr) | "
        f"KF Members: {len(kf_all_recs)} ({len(kf_member_set)} valid) | "
        f"Innovationsföretagen: {len(if_all_recs)} ({len(if_member_set)} valid)"
    )

    # Probe Bolagsverket / SCB reachability (cached)
    ext_probes_cache = CACHE_REGISTRIES_DIR / "external_api_probes.json"
    if ext_probes_cache.exists() and not args.refresh:
        ext_probes = json.loads(ext_probes_cache.read_text(encoding="utf-8"))
    else:
        ext_probes = {
            "bolagsverket_vdm_isalive": http_probe("https://gw.api.bolagsverket.se/vardefulla-datamangder/v1/isalive", ua),
            "bolagsverket_portal": http_probe("https://portal.api.bolagsverket.se/", ua),
            "scb_pxweb_start": http_probe("https://api.scb.se/OV0104/v1/doris/sv/ssd/START", ua),
            "kompetensforetagen_aukt_page": http_probe("https://www.kompetensforetagen.se/hitta-ett-auktoriserat-foretag/", ua),
            "innovationsforetagen_members_page": http_probe("https://www.innovationsforetagen.se/om-oss/vara-medlemmar/", ua),
        }
        ext_probes_cache.write_text(json.dumps(ext_probes, ensure_ascii=False, indent=2), encoding="utf-8")

    # 4. Schema & SNI / Language field inspection across Göteborg ads
    all_keys: set[str] = set()
    for ad in gbg_ads[:500]:
        all_keys.update(recursively_scan_keys(ad))
    sni_related_keys = sorted(k for k in all_keys if any(tok in k.lower() for tok in ("sni", "nace", "industry", "branch")))
    lang_related_keys = sorted(k for k in all_keys if "lang" in k.lower())

    # 5. Canonical org_nr extraction + Language analysis across Göteborg & VGR
    org_status_gbg: Counter[str] = Counter()
    org_status_vgr: Counter[str] = Counter()
    lang_counts_gbg: Counter[str] = Counter()
    must_have_lang_stats: Counter[str] = Counter()
    lang_vs_musthave_agreement = {"both_present": 0, "en_req_and_en_ad": 0, "en_req_but_sv_ad": 0, "sv_req_and_sv_ad": 0, "sv_req_but_en_ad": 0}

    gbg_by_org: dict[str, list[dict[str, Any]]] = defaultdict(list)
    vgr_by_org: dict[str, list[dict[str, Any]]] = defaultdict(list)
    org_names: dict[str, Counter[str]] = defaultdict(Counter)
    org_urls: dict[str, str] = {}

    for ad in vgr_ads:
        emp = ad.get("employer") or {}
        norm, status = normalize_org_nr(emp.get("organization_number"))
        org_status_vgr[status] += 1
        if norm and status == "valid":
            vgr_by_org[norm].append(ad)
            if emp.get("name"):
                org_names[norm][emp["name"].strip()] += 1
            if emp.get("url") and norm not in org_urls:
                org_urls[norm] = emp["url"]

    for ad in gbg_ads:
        emp = ad.get("employer") or {}
        norm, status = normalize_org_nr(emp.get("organization_number"))
        org_status_gbg[status] += 1

        headline = ad.get("headline") or ""
        desc_text = (ad.get("description") or {}).get("text") or ""
        det_lang, _ = detect_language_deterministic(headline, desc_text)
        ad["_det_lang"] = det_lang
        lang_counts_gbg[det_lang] += 1

        # Inspect must_have.languages (the ONLY language metadata present in JobTech!)
        mh_langs = [
            (item.get("label") or "").lower()
            for item in ((ad.get("must_have") or {}).get("languages") or [])
        ]
        if mh_langs:
            must_have_lang_stats["has_must_have_languages"] += 1
            lang_vs_musthave_agreement["both_present"] += 1
            has_en = any("engelska" in l or "english" in l for l in mh_langs)
            has_sv = any("svenska" in l or "swedish" in l for l in mh_langs)
            if has_sv and det_lang == "SV":
                lang_vs_musthave_agreement["sv_req_and_sv_ad"] += 1
            elif has_sv and det_lang == "EN":
                lang_vs_musthave_agreement["sv_req_but_en_ad"] += 1
            if has_en and not has_sv and det_lang == "EN":
                lang_vs_musthave_agreement["en_req_and_en_ad"] += 1
            elif has_en and not has_sv and det_lang == "SV":
                lang_vs_musthave_agreement["en_req_but_sv_ad"] += 1
        else:
            must_have_lang_stats["no_must_have_languages"] += 1

        if norm and status == "valid":
            gbg_by_org[norm].append(ad)

    # 6. Classify every active Göteborg employer
    included_firms: list[dict[str, Any]] = []
    excluded_firms: list[dict[str, Any]] = []

    single_ad_employers = sum(1 for ads in gbg_by_org.values() if len(ads) == 1)
    multi_ad_employers = sum(1 for ads in gbg_by_org.values() if len(ads) >= 2)

    for org_nr, ads in gbg_by_org.items():
        display_name = org_names[org_nr].most_common(1)[0][0] if org_names[org_nr] else org_nr
        cls = classify_employer(org_nr, display_name, ads, kf_auth_set, kf_member_set, if_member_set)
        en_cnt = sum(1 for a in ads if a.get("_det_lang") == "EN")
        sv_cnt = sum(1 for a in ads if a.get("_det_lang") == "SV")
        other_cnt = len(ads) - en_cnt - sv_cnt
        en_pct = round((en_cnt / len(ads)) * 100.0, 1) if ads else 0.0

        row = {
            "org_nr": org_nr,
            "name": display_name,
            "url": org_urls.get(org_nr),
            "gbg_ads": len(ads),
            "vgr_ads": len(vgr_by_org.get(org_nr, [])),
            "en_ads": en_cnt,
            "sv_ads": sv_cnt,
            "other_ads": other_cnt,
            "en_pct": en_pct,
            "suspected_model": cls["suspected_model"],
            "signals": cls["signals"],
            "exclusion_reason": cls["exclusion_reason"],
            "in_kf_auth": org_nr in kf_auth_set,
            "in_kf_member": org_nr in kf_member_set,
            "in_if_member": org_nr in if_member_set,
        }
        if cls["included"]:
            included_firms.append(row)
        else:
            excluded_firms.append(row)

    included_firms.sort(key=lambda r: (-r["gbg_ads"], -r["vgr_ads"], r["name"]))
    excluded_firms.sort(key=lambda r: (-r["gbg_ads"], -r["vgr_ads"], r["name"]))

    model_dist = Counter(r["suspected_model"] for r in included_firms)
    excl_dist = Counter(r["exclusion_reason"] for r in excluded_firms)

    summary = {
        "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "scope": cfg["scope"],
        "volumes": {
            "vgr_reported_total": vgr_reported_total,
            "vgr_unique_fetched": len(vgr_ads),
            "vgr_slices": vgr_slices,
            "gbg_reported_total": muni_reported_total,
            "gbg_extracted_from_vgr": len(gbg_ads),
            "historical_90d": hist_info,
        },
        "org_nr_quality": {
            "gbg": dict(org_status_gbg),
            "vgr": dict(org_status_vgr),
            "unique_valid_gbg_employers": len(gbg_by_org),
            "unique_valid_vgr_employers": len(vgr_by_org),
            "gbg_single_ad_employers": single_ad_employers,
            "gbg_multi_ad_employers": multi_ad_employers,
        },
        "schema_checks": {
            "sni_related_keys": sni_related_keys,
            "lang_related_keys": lang_related_keys,
        },
        "language_analysis_gbg": {
            "deterministic_counts": dict(lang_counts_gbg),
            "must_have_lang_presence": dict(must_have_lang_stats),
            "must_have_cross_check": lang_vs_musthave_agreement,
        },
        "registries": {
            "kf_authorized_total": len(kf_auth_recs),
            "kf_authorized_valid_org": len(kf_auth_set),
            "kf_all_members_total": len(kf_all_recs),
            "kf_all_members_valid_org": len(kf_member_set),
            "if_members_total": len(if_all_recs),
            "if_members_valid_org": len(if_member_set),
            "gbg_matched_kf_auth": sum(1 for r in included_firms if r["in_kf_auth"]),
            "gbg_matched_kf_member": sum(1 for r in included_firms if r["in_kf_member"]),
            "gbg_matched_if_member": sum(1 for r in included_firms if r["in_if_member"]),
            "external_probes": ext_probes,
        },
        "classification_summary_gbg": {
            "included_consulting_staffing_firms": len(included_firms),
            "included_ads_total": sum(r["gbg_ads"] for r in included_firms),
            "excluded_employers": len(excluded_firms),
            "excluded_ads_total": sum(r["gbg_ads"] for r in excluded_firms),
            "model_distribution": dict(model_dist),
            "exclusion_reasons": dict(excl_dist),
        },
        "top_50_included_gbg": included_firms[:50],
        "top_25_excluded_gbg": excluded_firms[:25],
    }

    summary_path = CACHE_JOBTECH_DIR / "phase1_summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n[Done] Wrote empirical summary to {summary_path}")
    print(f"  -> Valid GBG employers: {len(gbg_by_org)} (Included: {len(included_firms)}, Excluded: {len(excluded_firms)})")
    print(f"  -> Model distribution: {dict(model_dist)}")
    print(f"  -> SNI keys in JobTech: {sni_related_keys}")
    print(f"  -> Language keys in JobTech: {lang_related_keys}")
    print(f"  -> Deterministic GBG languages: {dict(lang_counts_gbg)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
