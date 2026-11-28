"""Idempotent Phase 2 ETL Pipeline: Greater Gothenburg active + 90d historical discovery, persona filter, cached enrichment.

Usage:
    python -m app.etl.pipeline --limit 90
    python -m app.etl.pipeline --limit 90 --retry-failed-web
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

from app.config import REPO_ROOT, get_app_config, get_runtime_settings
from app.core.org_nr import normalize_org_nr
from app.db.repository import (
    get_dataset_summary,
    upsert_company,
    upsert_enrichment,
    upsert_job_postings,
    utc_now_iso,
)
from app.db.session import db_session, init_db
from app.enrichment.classifier import CompanyEnrichmentClassifier
from app.enrichment.language import compute_language_stats, detect_ad_language
from app.etl.eligibility import HeuristicEvaluation, evaluate_employer_candidate
from app.etl.jobtech import fetch_active_gothenburg_ads, fetch_historical_metro_ads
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


def run_pipeline(
    *,
    limit: int = 90,
    refresh_jobtech: bool = False,
    refresh_registries: bool = False,
    refresh_web: bool = False,
    retry_failed_web: bool = False,
    refresh_llm: bool = False,
    skip_web_fetch: bool = False,
    include_historical: bool = True,
) -> dict[str, Any]:
    """Execute the full idempotent Phase 2 ETL pipeline and return telemetry."""
    cfg = get_app_config()
    rt = get_runtime_settings()
    db_path = init_db(rt.sqlite_db_path)

    print(f"[ETL] Brand={cfg.brand.name} | Scope={cfg.scope.regionDisplayName} | DB={db_path}", flush=True)

    # 1. Ingest Greater Gothenburg active ads + optional 90-day Historical ads + Almega registries
    live_raw_ads = fetch_active_gothenburg_ads(app_config=cfg, settings=rt, refresh=refresh_jobtech)
    hist_raw_ads: list[dict[str, Any]] = []
    if include_historical:
        try:
            hist_raw_ads = fetch_historical_metro_ads(app_config=cfg, settings=rt, refresh=refresh_jobtech)
        except Exception as exc:
            print(f"[ETL] Warning: Historical API unavailable ({exc}); continuing with active pool only.", flush=True)
    registries = load_almega_registries(app_config=cfg, settings=rt, refresh=refresh_registries)
    print(
        f"[ETL] Loaded {len(live_raw_ads)} live Greater Gothenburg ads, "
        f"{len(hist_raw_ads)} 90d historical ads, and {len(registries)} Almega/IF registry org_nrs.",
        flush=True,
    )

    # 2. Group live & historical ads by canonical 10-digit org_nr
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

    # 3. Evaluate all Greater Gothenburg employers using persona-driven scoring
    groups: list[EmployerGroup] = []
    for org_nr in all_org_nrs:
        live_ads = live_by_org.get(org_nr, [])
        hist_ads = hist_by_org.get(org_nr, [])
        combined_ads = live_ads if live_ads else hist_ads
        if not combined_ads:
            continue

        first_emp = combined_ads[0].get("employer") or {}
        legal_name = str(first_emp.get("name") or org_nr).strip()
        display_name = legal_name
        reg = registries.get(org_nr)

        # Deduplicated 90-day ads for occupation_field & consulting/staffing signal evaluation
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
                display_name=display_name,
                live_ads=live_ads,
                hist_ads=hist_ads,
                candidate_urls=candidate_urls,
                registry=reg,
                heuristic=heuristic,
            )
        )

    batch = _select_enrichment_batch(groups, limit=limit)
    batch_by_org = {g.org_nr: g for g in batch}

    # Merge verified curated flagship consultancies & brokers (data/seeds/curated_flagships.json)
    if CURATED_FLAGSHIPS_PATH.exists():
        curated_raw = json.loads(CURATED_FLAGSHIPS_PATH.read_text(encoding="utf-8"))
        for entry in curated_raw:
            c_org = normalize_org_nr(entry.get("org_nr"), require_legal_entity=True)
            if not c_org:
                continue
            c_web = entry.get("website_url")
            c_careers = entry.get("careers_url")
            c_mode = str(entry.get("hiring_signal_mode") or "career_site_only")
            c_verts = tuple(entry.get("verticals_ensure") or ())
            if c_org in batch_by_org:
                existing = batch_by_org[c_org]
                existing.discovery_source = "curated_flagship"
                existing.hiring_signal_mode = c_mode
                existing.curated_careers_url = c_careers
                existing.curated_verticals_ensure = c_verts
                if c_web and c_web not in existing.candidate_urls:
                    existing.candidate_urls.insert(0, c_web)
                continue

            live_ads = live_by_org.get(c_org, [])
            hist_ads = hist_by_org.get(c_org, [])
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

    selected_org_set = {g.org_nr for g in batch}
    print(
        f"[ETL] Evaluated {len(groups)} unique Greater Gothenburg employers (skipped {skipped_missing_org} live ads w/o valid org_nr). "
        f"Selected {len(batch)} firms total (including curated flagships).",
        flush=True,
    )

    classifier = CompanyEnrichmentClassifier(app_config=cfg, settings=rt)
    now_dt = dt.datetime.now(dt.timezone.utc)
    cutoff_30d = now_dt - dt.timedelta(days=30)
    cutoff_90d = now_dt - dt.timedelta(days=cfg.scope.lookbackDaysDefault)

    enriched_count = 0
    eligible_stored = 0
    excluded_by_llm = 0

    with db_session(db_path) as conn:
        # Mark previously stored firms that fell out of the persona-filtered batch as out of scope
        existing_eligible = [
            row[0]
            for row in conn.execute("SELECT org_nr FROM companies WHERE is_directory_eligible = 1").fetchall()
        ]
        for old_org in existing_eligible:
            if old_org not in selected_org_set:
                conn.execute(
                    """
                    UPDATE companies
                    SET is_directory_eligible = 0,
                        eligibility_status = 'excluded_out_of_scope',
                        exclusion_reason = 'non_target_occupation_field_or_below_persona_cutoff',
                        updated_at = ?
                    WHERE org_nr = ?
                    """,
                    (utc_now_iso(), old_org),
                )

        for idx, g in enumerate(batch, start=1):
            live_ids = {str(a["id"]) for a in g.live_ads if a.get("id")}
            all_90d = g.all_ads_90d

            # Standardize deterministic EN/SV language detection on the FULL 90-day stored sample
            # so 1 live ad never distorts en_pct ratios (zero-sample honesty preserved when 0 ads).
            posting_rows: list[dict[str, Any]] = []
            detected_langs: list[str] = []
            roles_30d = 0
            roles_90d = len(all_90d)

            for ad in all_90d:
                ad_id = str(ad.get("id") or "").strip()
                if not ad_id:
                    continue
                is_live = ad_id in live_ids
                headline = str(ad.get("headline") or "").strip()
                desc_text = str((ad.get("description") or {}).get("text") or "").strip()
                lang, conf, _ = detect_ad_language(headline, desc_text)
                detected_langs.append(lang)

                pub_str = str(ad.get("publication_date") or utc_now_iso())
                pub_dt = _parse_iso_dt(pub_str)
                if pub_dt and pub_dt >= cutoff_30d:
                    roles_30d += 1

                wp_addr = ad.get("workplace_address") or {}
                muni_code = str(wp_addr.get("municipality_code") or cfg.scope.primaryMunicipality.code)
                muni_name = str(wp_addr.get("municipality") or cfg.scope.primaryMunicipality.name)
                county_code = str(wp_addr.get("region_code") or cfg.scope.county.code)
                occ_label = (ad.get("occupation") or {}).get("label")
                app_url = (ad.get("application_details") or {}).get("url")
                source_url = str(ad.get("webpage_url") or f"https://arbetsformedlingen.se/platsbanken/annonser/{ad_id}")

                posting_rows.append(
                    {
                        "ad_id": ad_id,
                        "org_nr": g.org_nr,
                        "headline": headline or "(Untitled role)",
                        "description_snippet": desc_text[:500] if desc_text else None,
                        "detected_language": lang,
                        "language_confidence": conf,
                        "county_code": county_code,
                        "municipality_code": muni_code,
                        "municipality_name": muni_name,
                        "occupation_label": str(occ_label) if occ_label else None,
                        "number_of_vacancies": int(ad.get("number_of_vacancies") or 1),
                        "application_url": str(app_url) if app_url else None,
                        "source_url": source_url,
                        "published_at": pub_str,
                        "application_deadline_at": ad.get("application_deadline"),
                        "removed_at": None if is_live else str(ad.get("removed_date") or utc_now_iso()),
                        "is_active": is_live,
                    }
                )

            lang_stats = compute_language_stats(detected_langs)

            # Sample up to 5 representative ads deterministically for bounded LLM input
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
                refresh_web=refresh_web,
                retry_failed_web=retry_failed_web,
                refresh_llm=refresh_llm,
                skip_web_fetch=skip_web_fetch,
            )
            res = outcome.result
            enriched_count += 1

            has_kf = bool(g.registry and g.registry.has_almega_kompetensforetagen)
            has_if = bool(g.registry and g.registry.has_innovationsforetagen)
            has_kollektivavtal = bool(
                (g.registry and g.registry.has_kollektivavtal)
                or (res.kollektivavtal_signal is True)
            )

            is_curated = g.discovery_source == "curated_flagship"
            is_verified_consulting = bool(res.is_consulting_or_staffing) or has_kf or has_if or is_curated
            final_model = res.company_model
            if is_verified_consulting and final_model is None and (has_kf or has_if or is_curated):
                final_model = g.heuristic.suspected_model

            # Exclude Platsbanken noise firms with empty target verticals (e.g., Needo, OIO Väst, Ekonza)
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

            live_count = len(g.live_ads)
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
                    "company_model": final_model,
                    "summary_en": res.summary_en,
                    "hq_municipality": g.registry.hq_municipality if g.registry else None,
                    "has_gothenburg_office": True,
                    "website_url": outcome.resolved_website_url,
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
                    "roles_posted_30d_count": roles_30d,
                    "roles_posted_90d_count": roles_90d,
                    "hiring_trend_90d": _compute_hiring_trend(live_count, roles_30d, roles_90d),
                },
            )
            upsert_job_postings(conn, posting_rows)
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
                source_urls=outcome.source_urls,
                input_content_sha256=outcome.input_content_sha256,
                prompt_version=outcome.prompt_version,
                schema_version=outcome.schema_version,
                llm_model=outcome.llm_model,
            )

            cache_tag = "CACHE" if outcome.from_cache else "LIVE "
            print(
                f"  [{idx:02d}/{len(batch):02d}] [{cache_tag}] {g.org_nr} | {g.display_name[:32]:<32} | "
                f"model={str(final_model or 'EXCLUDED'):<14} | live={live_count:2d} (90d={roles_90d:3d}) | "
                f"EN={lang_stats.english_ratio_pct}% | web={outcome.website_chars}",
                flush=True,
            )

        summary = get_dataset_summary(conn)

    telemetry = {
        "db_path": str(db_path),
        "batch_size": len(batch),
        "enriched_count": enriched_count,
        "eligible_stored": eligible_stored,
        "excluded_by_llm": excluded_by_llm,
        "llm_calls_made": classifier.llm_calls_made,
        "cache_hits": classifier.cache_hits,
        "db_summary": summary,
    }
    print(
        f"\n[ETL Complete] Eligible={summary['eligible_companies']} | TotalPostings={summary['total_postings']} "
        f"(Active={summary['active_postings']}) | LLMCalls={classifier.llm_calls_made} | "
        f"CacheHits={classifier.cache_hits} | Models={summary['eligible_by_model']}",
        flush=True,
    )
    return telemetry


def main() -> int:
    parser = argparse.ArgumentParser(description="Run recalibrated Phase 2 Greater Gothenburg ETL pipeline.")
    parser.add_argument("--limit", type=int, default=90, help="Target number of qualifying firms (default: 90).")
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
