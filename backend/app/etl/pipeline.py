"""Idempotent Multi-Hub ETL Pipeline: discovery, persona filtering, deduplication, and cached enrichment.

Usage:
    python -m app.etl.pipeline --limit 90
    python -m app.etl.pipeline --regions all --discover-only
    python -m app.etl.pipeline --regions gothenburg,stockholm --limit 90
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from app.config import (
    REPO_ROOT,
    RegionConfig,
    get_app_config,
    get_regions_config,
    get_runtime_settings,
)
from app.core.org_nr import normalize_org_nr
from app.db.repository import (
    deactivate_stale_postings,
    get_dataset_summary,
    prune_company_regions,
    upsert_company,
    upsert_company_region,
    upsert_enrichment,
    upsert_job_postings,
    utc_now_iso,
)
from app.db.session import db_session, get_connection, init_db
from app.enrichment.classifier import CompanyEnrichmentClassifier
from app.enrichment.language import compute_language_stats, detect_ad_language
from app.enrichment.prompts import DIRECT_PROMPT_VERSION, PROMPT_VERSION
from app.enrichment.schemas import CompanyEnrichmentResult
from app.etl.eligibility import (
    HeuristicEvaluation,
    evaluate_direct_employer_candidate,
    evaluate_employer_candidate,
)
from app.etl.jobtech import (
    extract_valid_application_url,
    fetch_active_region_ads,
    fetch_historical_region_ads,
)
from app.etl.registries import RegistryMatch, load_almega_registries

# Third-party ATS & generic email/job-board hosts excluded from company domain derivation
EXCLUDED_ATS_AND_GENERIC_DOMAINS: frozenset[str] = frozenset(
    {
        "teamtailor.com",
        "workday.com",
        "myworkdayjobs.com",
        "varbi.com",
        "reachmee.com",
        "jobylon.com",
        "greenhouse.io",
        "lever.co",
        "smartrecruiters.com",
        "recruto.se",
        "ponty-system.se",
        "weselect.com",
        "recman.page",
        "recman.no",
        "recman.se",
        "arbetsformedlingen.se",
        "platsbanken.se",
        "linkedin.com",
        "indeed.com",
        "talentech.com",
        "emp.jobylon.com",
        "zerolime.se",
        "grade.com",
        "mynetworkglobal.com",
        "intelliplan.se",
        "cinode.com",
        "cinode.market",
        "brainville.com",
        "aplitrak.com",
        "gmail.com",
        "hotmail.com",
        "outlook.com",
        "yahoo.com",
        "icloud.com",
        "live.se",
        "telia.com",
    }
)


CURATED_FLAGSHIPS_PATH = REPO_ROOT / "data" / "seeds" / "curated_flagships.json"


@dataclass
class EmployerGroup:
    org_nr: str
    legal_name: str
    display_name: str
    live_ads: list[dict[str, Any]]
    hist_ads: list[dict[str, Any]]
    candidate_urls: list[str]
    registry: RegistryMatch | None
    heuristic: HeuristicEvaluation
    discovery_source: str = "platsbanken"
    hiring_signal_mode: str = "platsbanken_tracked"
    employer_type: str = "consultancy"
    curated_careers_url: str | None = None
    curated_verticals_ensure: tuple[str, ...] = ()

    @property
    def all_ads_90d(self) -> list[dict[str, Any]]:
        seen: dict[str, dict[str, Any]] = {}
        for ad in self.hist_ads:
            ad_id = str(ad.get("id") or "")
            if ad_id:
                seen[ad_id] = ad
        for ad in self.live_ads:
            ad_id = str(ad.get("id") or "")
            if ad_id:
                seen[ad_id] = ad
        return list(seen.values())


def _is_excluded_domain(host: str) -> bool:
    clean = host.lower().strip().removeprefix("www.")
    if not clean or "." not in clean:
        return True
    for bad in EXCLUDED_ATS_AND_GENERIC_DOMAINS:
        if clean == bad or clean.endswith(f".{bad}"):
            return True
    return False


def _root_domain_url_from_host(host: str) -> str | None:
    clean = host.lower().strip().split(":", 1)[0]
    if _is_excluded_domain(clean):
        return None
    # Strip recruitment/career subdomains (e.g., recruit.agile.nu -> agile.nu, karriar.uniflex.se -> uniflex.se)
    parts = clean.split(".")
    if len(parts) >= 3 and parts[0] in ("recruit", "karriar", "career", "careers", "jobb", "jobs", "apply", "ansok"):
        clean = ".".join(parts[1:])
    if _is_excluded_domain(clean):
        return None
    return f"https://{clean}"


def _derive_candidate_urls(
    ads: list[dict[str, Any]],
    registry: RegistryMatch | None,
) -> list[str]:
    """Collect ordered candidate website URLs: Almega URL, employer.url, then derived application domains."""
    urls: list[str] = []
    seen: set[str] = set()

    def add_url(raw: str | None) -> None:
        if not raw:
            return
        cleaned = raw.strip()
        if not cleaned:
            return
        if not (cleaned.startswith("http://") or cleaned.startswith("https://")):
            cleaned = f"https://{cleaned}"
        parsed = urlparse(cleaned)
        if not parsed.netloc or _is_excluded_domain(parsed.netloc):
            return
        key = cleaned.rstrip("/").lower()
        if key not in seen:
            seen.add(key)
            urls.append(cleaned)

    ats_employer_fallbacks: list[str] = []

    if registry and registry.website_url:
        add_url(registry.website_url)

    for ad in ads[:10]:
        emp = ad.get("employer") or {}
        for k in ("url", "website"):
            val = emp.get(k)
            if isinstance(val, str) and val.strip():
                raw = val.strip()
                if not raw.startswith(("http://", "https://")):
                    raw = f"https://{raw}"
                parsed = urlparse(raw)
                if parsed.netloc and _is_excluded_domain(parsed.netloc):
                    if raw not in ats_employer_fallbacks:
                        ats_employer_fallbacks.append(raw)
                else:
                    add_url(raw)

    # Derive fallback company domains from application_details.url & email / application_contacts
    for ad in ads[:10]:
        app = ad.get("application_details") or {}
        app_url = app.get("url")
        if isinstance(app_url, str) and app_url.strip():
            raw = app_url.strip()
            if not raw.startswith(("http://", "https://")):
                raw = f"https://{raw}"
            host = urlparse(raw).netloc
            derived = _root_domain_url_from_host(host)
            if derived:
                add_url(derived)

        email = app.get("email")
        if isinstance(email, str) and "@" in email:
            domain = email.strip().split("@", 1)[1]
            derived = _root_domain_url_from_host(domain)
            if derived:
                add_url(derived)

        for contact in ad.get("application_contacts") or []:
            if isinstance(contact, dict) and isinstance(contact.get("email"), str) and "@" in contact["email"]:
                domain = contact["email"].strip().split("@", 1)[1]
                derived = _root_domain_url_from_host(domain)
                if derived:
                    add_url(derived)

    # Last-resort fallback: explicit employer.url on an ATS host (e.g. centio.teamtailor.com)
    for fb in ats_employer_fallbacks:
        key = fb.rstrip("/").lower()
        if key not in seen:
            seen.add(key)
            urls.append(fb)

    return urls


def _compute_hiring_trend(active_count: int, roles_30d: int, roles_90d: int) -> str:
    if active_count == 0:
        return "cooling" if roles_90d > 0 else "inactive"
    if active_count >= 12 or roles_30d >= 10:
        return "surging"
    if active_count >= 2:
        return "steady"
    return "cooling"


def _parse_iso_dt(value: str | None) -> dt.datetime | None:
    if not value:
        return None
    try:
        parsed = dt.datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=dt.timezone.utc)
        return parsed
    except ValueError:
        return None


def _select_enrichment_batch(groups: list[EmployerGroup], limit: int) -> list[EmployerGroup]:
    """Select top `limit` persona-aligned firms ranked by Tech/Eng/Ops relevance score."""
    candidates = [g for g in groups if g.heuristic.is_candidate]
    recall_queue = [g for g in groups if g.heuristic.is_recall_candidate]

    candidates.sort(key=lambda g: (-g.heuristic.persona_score, -len(g.live_ads), -len(g.all_ads_90d), g.org_nr))
    recall_queue.sort(key=lambda g: (-g.heuristic.persona_score, -len(g.live_ads), g.org_nr))

    selected: list[EmployerGroup] = []
    seen: set[str] = set()

    recall_slots = min(5, len(recall_queue))
    main_quota = max(1, limit - recall_slots)

    for g in candidates[:main_quota]:
        selected.append(g)
        seen.add(g.org_nr)

    for g in recall_queue[:recall_slots]:
        if g.org_nr not in seen and len(selected) < limit:
            selected.append(g)
            seen.add(g.org_nr)

    for g in candidates[main_quota:]:
        if len(selected) >= limit:
            break
        if g.org_nr not in seen:
            selected.append(g)
            seen.add(g.org_nr)

    return selected


def _parse_target_regions(regions_arg: str) -> list[RegionConfig]:
    regions_cfg = get_regions_config()
    region_map = regions_cfg.region_map()
    raw = (regions_arg or regions_cfg.defaultRegionId).strip().lower()
    if raw == "all":
        return list(regions_cfg.regions)
    selected: list[RegionConfig] = []
    seen: set[str] = set()
    for part in raw.split(","):
        rid = part.strip()
        if not rid:
            continue
        if rid not in region_map:
            raise ValueError(
                f"Unknown region {rid!r}. Valid options: {', '.join(region_map.keys())}, all"
            )
        if rid not in seen:
            seen.add(rid)
            selected.append(region_map[rid])
    if not selected:
        selected.append(regions_cfg.get_region(regions_cfg.defaultRegionId))
    return selected


def _load_existing_enrichment_orgs(
    db_path: Path,
    cache_dir: Path,
) -> dict[str, dict[str, Any]]:
    """Return existing SQLite `enrichments` keyed by `org_nr`, plus any disk-cached org_nrs."""
    existing: dict[str, dict[str, Any]] = {}
    if db_path.exists():
        conn = get_connection(db_path)
        try:
            tables = {
                row[0]
                for row in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            if "enrichments" in tables:
                for row in conn.execute("SELECT * FROM enrichments").fetchall():
                    existing[row["org_nr"]] = dict(row)
        finally:
            conn.close()
    return existing


def _disk_cached_enrichment_orgs(cache_dir: Path) -> set[str]:
    enr_dir = cache_dir / "enrichment"
    if not enr_dir.exists():
        return set()
    found: set[str] = set()
    for path in enr_dir.glob("enr_*_*.json"):
        parts = path.stem.split("_")
        if len(parts) >= 2 and len(parts[1]) == 10 and parts[1].isdigit():
            found.add(parts[1])
    return found


def _build_posting_rows_for_group(
    group: EmployerGroup,
    *,
    region: RegionConfig,
    cutoff_30d: dt.datetime,
) -> tuple[list[dict[str, Any]], list[str], int, int]:
    live_ids = {str(a["id"]) for a in group.live_ads if a.get("id")}
    all_90d = group.all_ads_90d
    posting_rows: list[dict[str, Any]] = []
    detected_langs: list[str] = []
    roles_30d = 0
    roles_90d = len(all_90d)
    today_utc = dt.datetime.now(dt.timezone.utc).date()

    for ad in all_90d:
        ad_id = str(ad.get("id") or "").strip()
        if not ad_id:
            continue
        is_live = ad_id in live_ids
        deadline_raw = ad.get("application_deadline")
        if is_live and deadline_raw:
            deadline_dt = _parse_iso_dt(str(deadline_raw))
            if deadline_dt and deadline_dt.date() < today_utc:
                is_live = False
        headline = str(ad.get("headline") or "").strip()
        desc_text = str((ad.get("description") or {}).get("text") or "").strip()
        lang, conf, _ = detect_ad_language(headline, desc_text)
        detected_langs.append(lang)

        pub_str = str(ad.get("publication_date") or utc_now_iso())
        pub_dt = _parse_iso_dt(pub_str)
        if pub_dt and pub_dt >= cutoff_30d:
            roles_30d += 1

        wp_addr = ad.get("workplace_address") or {}
        muni_code = str(wp_addr.get("municipality_code") or region.primaryMunicipality.code)
        muni_name = str(wp_addr.get("municipality") or region.primaryMunicipality.name)
        county_code = str(wp_addr.get("region_code") or region.county.code)
        occ_label = (ad.get("occupation") or {}).get("label")
        app_url = extract_valid_application_url(ad)
        source_url = str(ad.get("webpage_url") or f"https://arbetsformedlingen.se/platsbanken/annonser/{ad_id}")

        posting_rows.append(
            {
                "ad_id": ad_id,
                "org_nr": group.org_nr,
                "region_id": region.id,
                "headline": headline or "(Untitled role)",
                "description_snippet": desc_text[:500] if desc_text else None,
                "detected_language": lang,
                "language_confidence": conf,
                "county_code": county_code,
                "municipality_code": muni_code,
                "municipality_name": muni_name,
                "occupation_label": str(occ_label) if occ_label else None,
                "number_of_vacancies": int(ad.get("number_of_vacancies") or 1),
                "application_url": app_url,
                "source_url": source_url,
                "published_at": pub_str,
                "application_deadline_at": deadline_raw,
                "removed_at": None if is_live else str(ad.get("removed_date") or utc_now_iso()),
                "is_active": is_live,
            }
        )

    return posting_rows, detected_langs, roles_30d, roles_90d


def _discover_region_batch(
    region: RegionConfig,
    *,
    limit: int,
    registries: dict[str, RegistryMatch],
    curated_entries: list[dict[str, Any]],
    app_config: Any,
    settings: Any,
    refresh_jobtech: bool,
    include_historical: bool,
) -> tuple[list[EmployerGroup], dict[str, Any]]:
    live_raw_ads = fetch_active_region_ads(
        region,
        app_config=app_config,
        settings=settings,
        refresh=refresh_jobtech,
    )
    hist_raw_ads: list[dict[str, Any]] = []
    if include_historical:
        try:
            hist_raw_ads = fetch_historical_region_ads(
                region,
                app_config=app_config,
                settings=settings,
                refresh=refresh_jobtech,
            )
        except Exception as exc:
            print(
                f"[ETL:{region.id}] Warning: Historical API unavailable ({exc}); using active pool only.",
                flush=True,
            )

    live_by_org: dict[str, list[dict[str, Any]]] = defaultdict(list)
    hist_by_org: dict[str, list[dict[str, Any]]] = defaultdict(list)
    skipped_missing_org = 0

    for ad in live_raw_ads:
        org_nr = normalize_org_nr((ad.get("employer") or {}).get("organization_number"), require_legal_entity=True)
        if not org_nr:
            skipped_missing_org += 1
            continue
        live_by_org[org_nr].append(ad)

    for ad in hist_raw_ads:
        org_nr = normalize_org_nr((ad.get("employer") or {}).get("organization_number"), require_legal_entity=True)
        if org_nr:
            hist_by_org[org_nr].append(ad)

    all_org_nrs = sorted(set(live_by_org.keys()) | set(hist_by_org.keys()))
    groups: list[EmployerGroup] = []
    for org_nr in all_org_nrs:
        live_ads = live_by_org.get(org_nr, [])
        hist_ads = hist_by_org.get(org_nr, [])
        combined_ads = live_ads if live_ads else hist_ads
        if not combined_ads:
            continue

        first_emp = combined_ads[0].get("employer") or {}
        legal_name = str(first_emp.get("name") or org_nr).strip()
        reg = registries.get(org_nr)

        seen_90d: dict[str, dict[str, Any]] = {}
        for ad in hist_ads:
            if ad.get("id"):
                seen_90d[str(ad["id"])] = ad
        for ad in live_ads:
            if ad.get("id"):
                seen_90d[str(ad["id"])] = ad
        eval_ads = list(seen_90d.values())

        candidate_urls = _derive_candidate_urls(live_ads + hist_ads, reg)
        heuristic = evaluate_employer_candidate(
            org_nr,
            legal_name,
            eval_ads,
            reg,
            live_ads_count=len(live_ads),
        )
        groups.append(
            EmployerGroup(
                org_nr=org_nr,
                legal_name=legal_name,
                display_name=legal_name,
                live_ads=live_ads,
                hist_ads=hist_ads,
                candidate_urls=candidate_urls,
                registry=reg,
                heuristic=heuristic,
            )
        )

    batch = _select_enrichment_batch(groups, limit=limit)
    batch_by_org = {g.org_nr: g for g in batch}

    for entry in curated_entries:
        c_org = normalize_org_nr(entry.get("org_nr"), require_legal_entity=True)
        if not c_org:
            continue
        c_web = entry.get("website_url")
        c_careers = entry.get("careers_url")
        c_mode = str(entry.get("hiring_signal_mode") or "career_site_only")
        c_verts = tuple(entry.get("verticals_ensure") or ())
        live_ads = live_by_org.get(c_org, [])
        hist_ads = hist_by_org.get(c_org, [])

        if c_org in batch_by_org:
            existing = batch_by_org[c_org]
            existing.discovery_source = "curated_flagship"
            existing.hiring_signal_mode = c_mode
            existing.curated_careers_url = c_careers
            existing.curated_verticals_ensure = c_verts
            if c_web and c_web not in existing.candidate_urls:
                existing.candidate_urls.insert(0, c_web)
            continue

        # Only force-inject zero-ad curated flagships into Gothenburg (or if they have regional ads)
        if region.id != "gothenburg" and not (live_ads or hist_ads):
            continue

        reg = registries.get(c_org)
        cand_urls = [u for u in (c_web, c_careers) if u]
        for derived in _derive_candidate_urls(live_ads + hist_ads, reg):
            if derived not in cand_urls:
                cand_urls.append(derived)
        curated_group = EmployerGroup(
            org_nr=c_org,
            legal_name=str(entry["legal_name"]).strip(),
            display_name=str(entry.get("display_name") or entry["legal_name"]).strip(),
            live_ads=live_ads,
            hist_ads=hist_ads,
            candidate_urls=cand_urls,
            registry=reg,
            heuristic=HeuristicEvaluation(
                is_candidate=True,
                is_recall_candidate=False,
                eligibility_status="eligible",
                exclusion_reason=None,
                suspected_model="Konsultmäklare" if c_mode == "broker_portal" else "Konsultbolag",
                persona_score=100.0,
                signals=["curated_flagship"],
            ),
            discovery_source="curated_flagship",
            hiring_signal_mode=c_mode,
            curated_careers_url=c_careers,
            curated_verticals_ensure=c_verts,
        )
        batch.append(curated_group)
        batch_by_org[c_org] = curated_group

    stats = {
        "region_id": region.id,
        "display_name": region.displayName,
        "live_ads": len(live_raw_ads),
        "hist_ads": len(hist_raw_ads),
        "unique_employers_with_org_nr": len(groups),
        "selected_qualifying": len(batch),
        "skipped_missing_org": skipped_missing_org,
    }
    print(
        f"[ETL:{region.id}] {region.displayName}: {len(live_raw_ads)} live ads, {len(hist_raw_ads)} 90d ads | "
        f"{len(groups)} employers -> {len(batch)} qualifying firms selected.",
        flush=True,
    )
    return batch, stats, live_raw_ads, hist_raw_ads


def _discover_direct_region_batch(
    region: RegionConfig,
    *,
    live_raw_ads: list[dict[str, Any]],
    hist_raw_ads: list[dict[str, Any]],
    limit: int = 120,
    min_live_ads: int = 1,
    exclude_orgs: set[str],
    registries: dict[str, RegistryMatch],
) -> tuple[list[EmployerGroup], dict[str, Any]]:
    """Evaluate private high-signal Direct Employers from regional JobTech ads."""
    live_by_org: dict[str, list[dict[str, Any]]] = defaultdict(list)
    hist_by_org: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for ad in live_raw_ads:
        org_nr = normalize_org_nr((ad.get("employer") or {}).get("organization_number"), require_legal_entity=True)
        if org_nr:
            live_by_org[org_nr].append(ad)
    for ad in hist_raw_ads:
        org_nr = normalize_org_nr((ad.get("employer") or {}).get("organization_number"), require_legal_entity=True)
        if org_nr:
            hist_by_org[org_nr].append(ad)

    candidates: list[EmployerGroup] = []
    for org_nr in sorted(live_by_org.keys()):
        if org_nr in exclude_orgs:
            continue
        live_ads = live_by_org[org_nr]
        hist_ads = hist_by_org.get(org_nr, [])
        first_emp = live_ads[0].get("employer") or {}
        legal_name = str(first_emp.get("name") or org_nr).strip()
        reg = registries.get(org_nr)

        seen_90d: dict[str, dict[str, Any]] = {}
        for ad in hist_ads:
            if ad.get("id"):
                seen_90d[str(ad["id"])] = ad
        for ad in live_ads:
            if ad.get("id"):
                seen_90d[str(ad["id"])] = ad
        eval_ads = list(seen_90d.values())

        heuristic = evaluate_direct_employer_candidate(
            org_nr,
            legal_name,
            eval_ads,
            reg,
            live_ads_count=len(live_ads),
            min_live_ads=min_live_ads,
        )
        if not heuristic.is_candidate:
            continue
        candidates.append(
            EmployerGroup(
                org_nr=org_nr,
                legal_name=legal_name,
                display_name=legal_name,
                live_ads=live_ads,
                hist_ads=hist_ads,
                candidate_urls=_derive_candidate_urls(live_ads + hist_ads, reg),
                registry=reg,
                heuristic=heuristic,
                discovery_source="platsbanken",
                hiring_signal_mode="platsbanken_tracked",
                employer_type="direct_employer",
            )
        )

    candidates.sort(
        key=lambda g: (
            -(len(g.live_ads) * 3 + len(g.all_ads_90d)),
            -g.heuristic.persona_score,
            -len(g.live_ads),
            g.org_nr,
        )
    )
    selected = candidates[:limit]
    stats = {
        "region_id": region.id,
        "display_name": region.displayName,
        "live_ads": len(live_raw_ads),
        "hist_ads": len(hist_raw_ads),
        "direct_candidates_meeting_threshold": len(candidates),
        "selected_direct_employers": len(selected),
    }
    print(
        f"[ETL-DIRECT:{region.id}] {region.displayName}: {len(candidates)} private direct candidates "
        f"(>= {min_live_ads} live ads) -> top {len(selected)} selected.",
        flush=True,
    )
    return selected, stats


def _load_existing_consultancy_orgs(db_path: Path) -> set[str]:
    if not db_path.exists():
        return set()
    conn = get_connection(db_path)
    try:
        cols = {row[1] for row in conn.execute("PRAGMA table_info(companies);").fetchall()}
        if "employer_type" in cols:
            rows = conn.execute(
                "SELECT org_nr FROM companies WHERE is_directory_eligible = 1 AND employer_type = 'consultancy'"
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT org_nr FROM companies WHERE is_directory_eligible = 1"
            ).fetchall()
        return {row[0] for row in rows}
    finally:
        conn.close()


def run_pipeline(
    *,
    limit: int = 90,
    regions: str = "gothenburg",
    include_direct: bool = False,
    direct_only: bool = False,
    direct_limit: int = 120,
    direct_min_live: int = 1,
    discover_only: bool = False,
    refresh_jobtech: bool = False,
    refresh_registries: bool = False,
    refresh_web: bool = False,
    retry_failed_web: bool = False,
    refresh_llm: bool = False,
    skip_web_fetch: bool = False,
    include_historical: bool = True,
) -> dict[str, Any]:
    """Execute idempotent multi-hub ETL discovery, deduplication, and cached enrichment."""
    cfg = get_app_config()
    rt = get_runtime_settings()
    target_regions = _parse_target_regions(regions)

    mode_label = "DIRECT_ONLY" if direct_only else ("CONSULTANCY+DIRECT" if include_direct else "CONSULTANCY_ONLY")
    print(
        f"[ETL] Brand={cfg.brand.name} | Regions={[r.id for r in target_regions]} | "
        f"Scope={mode_label} | Run={'DISCOVER_ONLY' if discover_only else 'FULL_ETL'}",
        flush=True,
    )

    registries = load_almega_registries(app_config=cfg, settings=rt, refresh=refresh_registries)
    curated_entries: list[dict[str, Any]] = []
    if CURATED_FLAGSHIPS_PATH.exists():
        curated_entries = json.loads(CURATED_FLAGSHIPS_PATH.read_text(encoding="utf-8"))

    existing_consultancy_orgs = _load_existing_consultancy_orgs(rt.sqlite_db_path) if direct_only else set()

    # 1. Discover & persona-filter per region
    regional_batches: dict[str, list[EmployerGroup]] = {}
    regional_stats: dict[str, dict[str, Any]] = {}
    for region in target_regions:
        if direct_only:
            live_raw_ads = fetch_active_region_ads(
                region,
                app_config=cfg,
                settings=rt,
                refresh=refresh_jobtech,
            )
            hist_raw_ads: list[dict[str, Any]] = []
            if include_historical:
                try:
                    hist_raw_ads = fetch_historical_region_ads(
                        region,
                        app_config=cfg,
                        settings=rt,
                        refresh=refresh_jobtech,
                    )
                except Exception as exc:
                    print(
                        f"[ETL-DIRECT:{region.id}] Warning: Historical API unavailable ({exc}).",
                        flush=True,
                    )
            batch: list[EmployerGroup] = []
            d_batch, d_stats = _discover_direct_region_batch(
                region,
                live_raw_ads=live_raw_ads,
                hist_raw_ads=hist_raw_ads,
                limit=direct_limit,
                min_live_ads=direct_min_live,
                exclude_orgs=existing_consultancy_orgs,
                registries=registries,
            )
            batch.extend(d_batch)
            stats = d_stats
        else:
            batch, stats, live_raw_ads, hist_raw_ads = _discover_region_batch(
                region,
                limit=limit,
                registries=registries,
                curated_entries=curated_entries,
                app_config=cfg,
                settings=rt,
                refresh_jobtech=refresh_jobtech,
                include_historical=include_historical,
            )
            if include_direct:
                c_orgs = existing_consultancy_orgs | {g.org_nr for g in batch}
                d_batch, d_stats = _discover_direct_region_batch(
                    region,
                    live_raw_ads=live_raw_ads,
                    hist_raw_ads=hist_raw_ads,
                    limit=direct_limit,
                    min_live_ads=direct_min_live,
                    exclude_orgs=c_orgs,
                    registries=registries,
                )
                batch.extend(d_batch)
                stats["selected_direct_employers"] = d_stats["selected_direct_employers"]
        regional_batches[region.id] = batch
        regional_stats[region.id] = stats

    # 2. Global deduplication by canonical 10-digit org_nr across all processed hubs
    merged_by_org: dict[str, EmployerGroup] = {}
    org_regions_presence: dict[str, list[str]] = defaultdict(list)
    for region in target_regions:
        for g in regional_batches[region.id]:
            org_regions_presence[g.org_nr].append(region.id)
            if g.org_nr not in merged_by_org:
                merged_by_org[g.org_nr] = EmployerGroup(
                    org_nr=g.org_nr,
                    legal_name=g.legal_name,
                    display_name=g.display_name,
                    live_ads=list(g.live_ads),
                    hist_ads=list(g.hist_ads),
                    candidate_urls=list(g.candidate_urls),
                    registry=g.registry,
                    heuristic=g.heuristic,
                    discovery_source=g.discovery_source,
                    hiring_signal_mode=g.hiring_signal_mode,
                    employer_type=g.employer_type,
                    curated_careers_url=g.curated_careers_url,
                    curated_verticals_ensure=g.curated_verticals_ensure,
                )
            else:
                acc = merged_by_org[g.org_nr]
                acc.live_ads.extend(g.live_ads)
                acc.hist_ads.extend(g.hist_ads)
                for u in g.candidate_urls:
                    if u not in acc.candidate_urls:
                        acc.candidate_urls.append(u)
                if g.discovery_source == "curated_flagship":
                    acc.discovery_source = "curated_flagship"
                    acc.hiring_signal_mode = g.hiring_signal_mode
                    acc.curated_careers_url = g.curated_careers_url or acc.curated_careers_url
                    acc.curated_verticals_ensure = tuple(
                        dict.fromkeys([*acc.curated_verticals_ensure, *g.curated_verticals_ensure])
                    )

    existing_db_enrichments = _load_existing_enrichment_orgs(rt.sqlite_db_path, rt.data_cache_dir)

    def _is_org_reused(org: str) -> bool:
        group = merged_by_org[org]
        expected_ver = DIRECT_PROMPT_VERSION if group.employer_type == "direct_employer" else PROMPT_VERSION
        row = existing_db_enrichments.get(org)
        return row is not None and str(row.get("prompt_version")) == expected_ver

    new_unique_orgs = sorted(org for org in merged_by_org if not _is_org_reused(org))
    reused_orgs = sorted(org for org in merged_by_org if _is_org_reused(org))

    for rid, rstats in regional_stats.items():
        r_orgs = {g.org_nr for g in regional_batches[rid]}
        rstats["new_unique_orgs"] = len([o for o in r_orgs if not _is_org_reused(o)])
        rstats["reused_existing_orgs"] = len([o for o in r_orgs if _is_org_reused(o)])

    if discover_only:
        sample_new = [
            {
                "org_nr": org,
                "display_name": merged_by_org[org].display_name,
                "regions": org_regions_presence[org],
                "live_ads": len(merged_by_org[org].live_ads),
                "ads_90d": len(merged_by_org[org].all_ads_90d),
            }
            for org in sorted(
                new_unique_orgs,
                key=lambda o: (-len(merged_by_org[o].live_ads), -len(merged_by_org[o].all_ads_90d), o),
            )[:25]
        ]
        telemetry = {
            "discover_only": True,
            "regions_processed": [r.id for r in target_regions],
            "regional_stats": regional_stats,
            "total_unique_selected": len(merged_by_org),
            "reused_existing_orgs": len(reused_orgs),
            "new_unique_orgs_needing_llm": len(new_unique_orgs),
            "sample_new_orgs": sample_new,
        }
        print(
            f"\n[DISCOVERY COST CHECK] UniqueSelected={len(merged_by_org)} | "
            f"ReusedCachedOrgs={len(reused_orgs)} | NewUniqueOrgsNeedingLLM={len(new_unique_orgs)}",
            flush=True,
        )
        return telemetry

    db_path = init_db(rt.sqlite_db_path)
    classifier = CompanyEnrichmentClassifier(app_config=cfg, settings=rt)
    now_dt = dt.datetime.now(dt.timezone.utc)
    cutoff_30d = now_dt - dt.timedelta(days=30)

    enriched_count = 0
    eligible_stored = 0
    excluded_by_llm = 0
    reused_db_enrichments_count = 0

    all_global_orgs = sorted(merged_by_org.keys())

    with db_session(db_path) as conn:
        # 3. Enrich & upsert deduplicated company entities
        for idx, org_nr in enumerate(all_global_orgs, start=1):
            g = merged_by_org[org_nr]

            # Compute cross-processed-region aggregate rollup for `companies` table
            agg_langs: list[str] = []
            agg_live_ids: set[str] = set()
            agg_all_90d_ids: set[str] = set()
            agg_roles_30d = 0
            for region in target_regions:
                for rg in regional_batches[region.id]:
                    if rg.org_nr == org_nr:
                        _, langs_r, r30, _ = _build_posting_rows_for_group(
                            rg, region=region, cutoff_30d=cutoff_30d
                        )
                        agg_langs.extend(langs_r)
                        agg_roles_30d += r30
                        agg_live_ids.update(str(a["id"]) for a in rg.live_ads if a.get("id"))
                        agg_all_90d_ids.update(str(a["id"]) for a in rg.all_ads_90d if a.get("id"))

            lang_stats = compute_language_stats(agg_langs)
            live_count = len(agg_live_ids)
            roles_90d = len(agg_all_90d_ids)

            expected_prompt_ver = (
                DIRECT_PROMPT_VERSION if g.employer_type == "direct_employer" else PROMPT_VERSION
            )
            existing_enr = existing_db_enrichments.get(org_nr)
            if (
                not refresh_llm
                and existing_enr is not None
                and str(existing_enr.get("prompt_version")) == expected_prompt_ver
            ):
                reused_db_enrichments_count += 1
                res = CompanyEnrichmentResult(
                    is_consulting_or_staffing=bool(existing_enr["is_consulting_or_staffing"]),
                    company_model=existing_enr["company_model"],
                    classification_confidence=float(existing_enr["classification_confidence"]),
                    summary_en=existing_enr["summary_en"],
                    model_rationale_en=existing_enr["model_rationale_en"],
                    evidence_quotes=json.loads(existing_enr["evidence_quotes_json"] or "[]"),
                    verticals=json.loads(existing_enr["verticals_json"] or "[]"),
                    seniority_profiles=json.loads(existing_enr["seniority_profiles_json"] or "[]"),
                    extracted_careers_url=existing_enr["extracted_careers_url"],
                    kollektivavtal_signal=(
                        None
                        if existing_enr["kollektivavtal_signal"] is None
                        else bool(existing_enr["kollektivavtal_signal"])
                    ),
                    kollektivavtal_evidence=existing_enr["kollektivavtal_evidence"],
                )
                resolved_website_url = None
                source_urls = json.loads(existing_enr["source_urls_json"] or "[]")
                input_sha = str(existing_enr["input_content_sha256"])
                prompt_ver = str(existing_enr["prompt_version"])
                schema_ver = str(existing_enr["schema_version"])
                llm_model = existing_enr["llm_model"]
                cache_tag = "DB_RE"
                web_chars = 0
            else:
                all_90d = g.all_ads_90d
                sample_source = g.live_ads if g.live_ads else all_90d
                sampled_ads_for_llm = [
                    {
                        "headline": str(ad.get("headline") or ""),
                        "description": str((ad.get("description") or {}).get("text") or "")[:1100],
                        "municipality": str((ad.get("workplace_address") or {}).get("municipality") or ""),
                        "source_url": str(
                            ad.get("webpage_url")
                            or f"https://arbetsformedlingen.se/platsbanken/annonser/{ad['id']}"
                        ),
                    }
                    for ad in sorted(sample_source, key=lambda a: str(a.get("id") or ""))[:5]
                ]
                outcome = classifier.enrich_company(
                    org_nr=g.org_nr,
                    legal_name=g.legal_name,
                    display_name=g.display_name,
                    website_url=g.candidate_urls[0] if g.candidate_urls else None,
                    candidate_website_urls=g.candidate_urls[1:],
                    job_postings=sampled_ads_for_llm,
                    employer_mode=g.employer_type,
                    refresh_web=refresh_web,
                    retry_failed_web=retry_failed_web,
                    refresh_llm=refresh_llm,
                    skip_web_fetch=skip_web_fetch,
                )
                res = outcome.result
                resolved_website_url = outcome.resolved_website_url
                source_urls = outcome.source_urls
                input_sha = outcome.input_content_sha256
                prompt_ver = outcome.prompt_version
                schema_ver = outcome.schema_version
                llm_model = outcome.llm_model
                cache_tag = "CACHE" if outcome.from_cache else "LIVE "
                web_chars = outcome.website_chars

            enriched_count += 1
            has_kf = bool(g.registry and g.registry.has_almega_kompetensforetagen)
            has_if = bool(g.registry and g.registry.has_innovationsforetagen)
            has_kollektivavtal = bool(
                (g.registry and g.registry.has_kollektivavtal)
                or (res.kollektivavtal_signal is True)
            )
            is_curated = g.discovery_source == "curated_flagship"
            is_direct = g.employer_type == "direct_employer"
            if is_direct:
                is_verified_private_direct = not bool(res.is_consulting_or_staffing) and not (has_kf or has_if)
                if is_verified_private_direct and len(res.verticals) > 0:
                    is_eligible = True
                    elig_status = "eligible"
                    excl_reason = None
                    final_employer_type = "direct_employer"
                    final_model = None
                    eligible_stored += 1
                else:
                    is_eligible = False
                    elig_status = "excluded_out_of_scope"
                    excl_reason = (
                        "llm_classified_as_consulting_or_staffing"
                        if (bool(res.is_consulting_or_staffing) or has_kf or has_if)
                        else "no_target_verticals"
                    )
                    final_employer_type = "direct_employer"
                    final_model = None
                    excluded_by_llm += 1
            else:
                is_verified_consulting = bool(res.is_consulting_or_staffing) or has_kf or has_if or is_curated
                final_employer_type = "consultancy"
                final_model = res.company_model
                if is_verified_consulting and final_model is None and (has_kf or has_if or is_curated):
                    final_model = g.heuristic.suspected_model

                if is_verified_consulting and not is_curated and len(res.verticals) == 0:
                    is_eligible = False
                    elig_status = "excluded_out_of_scope"
                    excl_reason = "no_target_verticals"
                    excluded_by_llm += 1
                elif is_verified_consulting:
                    is_eligible = True
                    elig_status = "eligible"
                    excl_reason = None
                    eligible_stored += 1
                else:
                    is_eligible = False
                    elig_status = "excluded_direct_employer"
                    excl_reason = "llm_verified_non_consulting"
                    excluded_by_llm += 1

            final_careers_url = g.curated_careers_url or res.extracted_careers_url
            logo_url = next(
                (
                    str(a["logo_url"]).strip()
                    for a in (g.live_ads + g.hist_ads)
                    if isinstance(a.get("logo_url"), str) and str(a["logo_url"]).strip()
                ),
                None,
            )
            upsert_company(
                conn,
                {
                    "org_nr": g.org_nr,
                    "legal_name": g.legal_name,
                    "display_name": g.display_name,
                    "is_directory_eligible": is_eligible,
                    "eligibility_status": elig_status,
                    "exclusion_reason": excl_reason,
                    "discovery_source": g.discovery_source,
                    "hiring_signal_mode": g.hiring_signal_mode,
                    "employer_type": final_employer_type,
                    "company_model": final_model,
                    "summary_en": res.summary_en,
                    "hq_municipality": g.registry.hq_municipality if g.registry else None,
                    "has_gothenburg_office": "gothenburg" in org_regions_presence[org_nr],
                    "website_url": resolved_website_url,
                    "careers_url": final_careers_url,
                    "logo_url": logo_url,
                    "has_almega_kompetensforetagen": has_kf,
                    "has_innovationsforetagen": has_if,
                    "has_kollektivavtal": has_kollektivavtal,
                    "almega_verified_at": g.registry.verified_at if g.registry else None,
                    "trust_source_url": g.registry.trust_source_url if g.registry else None,
                    "sampled_ads_count": lang_stats.sampled_ads_count,
                    "english_ads_count": lang_stats.english_ads_count,
                    "swedish_ads_count": lang_stats.swedish_ads_count,
                    "other_lang_ads_count": lang_stats.other_lang_ads_count,
                    "english_ratio_pct": lang_stats.english_ratio_pct,
                    "active_vgr_roles_count": live_count,
                    "active_gbg_roles_count": live_count,
                    "roles_posted_30d_count": agg_roles_30d,
                    "roles_posted_90d_count": roles_90d,
                    "hiring_trend_90d": _compute_hiring_trend(live_count, agg_roles_30d, roles_90d),
                },
            )
            final_verticals = list(dict.fromkeys([*res.verticals, *g.curated_verticals_ensure]))
            upsert_enrichment(
                conn,
                g.org_nr,
                is_consulting_or_staffing=res.is_consulting_or_staffing,
                company_model=res.company_model,
                classification_confidence=res.classification_confidence,
                summary_en=res.summary_en,
                model_rationale_en=res.model_rationale_en,
                evidence_quotes=[q.model_dump(mode="json") for q in res.evidence_quotes],
                verticals=final_verticals,
                seniority_profiles=res.seniority_profiles,
                extracted_careers_url=res.extracted_careers_url,
                kollektivavtal_signal=res.kollektivavtal_signal,
                kollektivavtal_evidence=res.kollektivavtal_evidence,
                source_urls=source_urls,
                input_content_sha256=input_sha,
                prompt_version=prompt_ver,
                schema_version=schema_ver,
                llm_model=llm_model,
            )

            model_tag = final_model or ("DIRECT" if is_direct and is_eligible else "EXCLUDED")
            print(
                f"  [{idx:03d}/{len(all_global_orgs):03d}] [{cache_tag}] {g.org_nr} | {g.display_name[:30]:<30} | "
                f"model={model_tag:<14} | regions={','.join(org_regions_presence[org_nr])}",
                flush=True,
            )

        # 4. Sync per-region postings & `company_regions` metrics for processed regions
        for region in target_regions:
            kept_orgs_for_region: list[str] = []
            region_live_ad_ids: set[str] = set()
            for rg in regional_batches[region.id]:
                posting_rows, r_langs, r_30d, r_90d = _build_posting_rows_for_group(
                    rg, region=region, cutoff_30d=cutoff_30d
                )
                region_live_ad_ids.update(
                    str(row["ad_id"]) for row in posting_rows if row.get("is_active")
                )
                r_lang_stats = compute_language_stats(r_langs)
                r_live_count = len(rg.live_ads)
                upsert_job_postings(conn, posting_rows)
                upsert_company_region(
                    conn,
                    {
                        "org_nr": rg.org_nr,
                        "region_id": region.id,
                        "is_curated_in_region": rg.discovery_source == "curated_flagship",
                        "sampled_ads_count": r_lang_stats.sampled_ads_count,
                        "english_ads_count": r_lang_stats.english_ads_count,
                        "swedish_ads_count": r_lang_stats.swedish_ads_count,
                        "other_lang_ads_count": r_lang_stats.other_lang_ads_count,
                        "english_ratio_pct": r_lang_stats.english_ratio_pct,
                        "active_roles_count": r_live_count,
                        "roles_posted_30d_count": r_30d,
                        "roles_posted_90d_count": r_90d,
                        "hiring_trend_90d": _compute_hiring_trend(r_live_count, r_30d, r_90d),
                    },
                )
                kept_orgs_for_region.append(rg.org_nr)
            prune_scope = "direct_employer" if direct_only else (None if include_direct else "consultancy")
            prune_company_regions(conn, region.id, kept_orgs_for_region, employer_type=prune_scope)
            deactivate_stale_postings(
                conn,
                region.id,
                region_live_ad_ids,
                employer_type=prune_scope,
                mark_missing_inactive=refresh_jobtech,
            )

        # Reconcile `is_directory_eligible`: eligible iff company has >= 1 active `company_regions` row AND isn't excluded
        conn.execute(
            """
            UPDATE companies
            SET is_directory_eligible = 0,
                eligibility_status = 'excluded_out_of_scope',
                exclusion_reason = 'no_active_region_presence',
                updated_at = ?
            WHERE is_directory_eligible = 1
              AND NOT EXISTS (SELECT 1 FROM company_regions cr WHERE cr.org_nr = companies.org_nr)
            """,
            (utc_now_iso(),),
        )

        summary = get_dataset_summary(conn)

    telemetry = {
        "discover_only": False,
        "db_path": str(db_path),
        "regions_processed": [r.id for r in target_regions],
        "regional_stats": regional_stats,
        "batch_size": len(all_global_orgs),
        "enriched_count": enriched_count,
        "reused_db_enrichments": reused_db_enrichments_count,
        "eligible_stored": eligible_stored,
        "excluded_by_llm": excluded_by_llm,
        "llm_calls_made": classifier.llm_calls_made,
        "cache_hits": classifier.cache_hits,
        "db_summary": summary,
    }
    print(
        f"\n[ETL Complete] Eligible={summary['eligible_companies']} | TotalPostings={summary['total_postings']} "
        f"(Active={summary['active_postings']}) | LLMCalls={classifier.llm_calls_made} | "
        f"DiskCacheHits={classifier.cache_hits} | ReusedDB={reused_db_enrichments_count} | Models={summary['eligible_by_model']}",
        flush=True,
    )
    return telemetry


def main() -> int:
    parser = argparse.ArgumentParser(description="Run multi-hub Swedish Consultancy & Broker Radar ETL pipeline.")
    parser.add_argument("--limit", type=int, default=90, help="Target number of qualifying firms per hub (default: 90).")
    parser.add_argument(
        "--regions",
        type=str,
        default="gothenburg",
        help="Comma-separated region IDs (gothenburg,stockholm,malmo_skane,linkoping_ostergotland) or 'all' (default: gothenburg).",
    )
    parser.add_argument(
        "--discover-only",
        action="store_true",
        help="Fetch JobTech ads and report new unique org_nr counts without calling LLM or writing SQLite.",
    )
    parser.add_argument(
        "--include-direct",
        action="store_true",
        help="Also discover and enrich private high-signal Direct Employers alongside Consultancies.",
    )
    parser.add_argument(
        "--direct-only",
        action="store_true",
        help="Discover and enrich ONLY private high-signal Direct Employers (preserving existing Consultancies).",
    )
    parser.add_argument(
        "--direct-limit",
        type=int,
        default=120,
        help="Target cap of private Direct Employers per hub (default: 120).",
    )
    parser.add_argument(
        "--direct-min-live",
        type=int,
        default=1,
        help="Minimum live ads required for a Direct Employer candidate per hub (default: 1).",
    )
    parser.add_argument("--refresh-jobtech", action="store_true", help="Re-fetch live & historical JobTech ads.")
    parser.add_argument("--refresh-registries", action="store_true", help="Re-fetch Almega/IF registries.")
    parser.add_argument("--refresh-web", action="store_true", help="Re-fetch all company web pages.")
    parser.add_argument("--retry-failed-web", action="store_true", help="Retry previously failed web fetches with browser UA.")
    parser.add_argument("--refresh-llm", action="store_true", help="Bypass enrichment cache and re-call Gemini.")
    parser.add_argument("--skip-web-fetch", action="store_true", help="Skip scraping company websites.")
    parser.add_argument("--no-historical", action="store_true", help="Skip 90-day Historical API recall.")
    args = parser.parse_args()

    run_pipeline(
        limit=args.limit,
        regions=args.regions,
        include_direct=args.include_direct,
        direct_only=args.direct_only,
        direct_limit=args.direct_limit,
        direct_min_live=args.direct_min_live,
        discover_only=args.discover_only,
        refresh_jobtech=args.refresh_jobtech,
        refresh_registries=args.refresh_registries,
        refresh_web=args.refresh_web,
        retry_failed_web=args.retry_failed_web,
        refresh_llm=args.refresh_llm,
        skip_web_fetch=args.skip_web_fetch,
        include_historical=not args.no_historical,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
