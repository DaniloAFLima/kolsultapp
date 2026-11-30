"""Parameterized SQLite/ANSI SQL repository for companies, job postings, and enrichments."""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
from collections.abc import Iterable, Mapping, Sequence
from typing import Any
from urllib.parse import urlparse

from app.core.occupations import translate_occupation_label
from app.core.org_nr import validate_org_nr
from app.enrichment.language import detect_ad_language

_ATS_HOSTS_FOR_DOMAIN: frozenset[str] = frozenset(
    {
        "teamtailor.com",
        "ponty-system.se",
        "weselect.com",
        "recman.page",
        "arbetsformedlingen.se",
        "platsbanken.se",
        "workday.com",
        "myworkdayjobs.com",
        "varbi.com",
        "reachmee.com",
        "jobylon.com",
    }
)


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _normalize_http_url(raw: Any) -> str | None:
    if not isinstance(raw, str):
        return None
    cleaned = raw.strip()
    if not cleaned:
        return None
    try:
        parsed = urlparse(cleaned)
    except ValueError:
        return None
    if parsed.scheme.lower() in ("http", "https") and bool(parsed.netloc):
        return cleaned
    return None


def upsert_company(conn: sqlite3.Connection, data: Mapping[str, Any]) -> None:
    """Idempotently insert or update a company record keyed by canonical 10-digit org_nr."""
    org_nr = validate_org_nr(str(data["org_nr"]))
    now = utc_now_iso()
    params = {
        "org_nr": org_nr,
        "legal_name": str(data["legal_name"]).strip(),
        "display_name": str(data.get("display_name") or data["legal_name"]).strip(),
        "is_directory_eligible": int(bool(data.get("is_directory_eligible", False))),
        "eligibility_status": str(data.get("eligibility_status", "pending_review")),
        "exclusion_reason": data.get("exclusion_reason"),
        "discovery_source": str(data.get("discovery_source", "platsbanken")),
        "hiring_signal_mode": str(data.get("hiring_signal_mode", "platsbanken_tracked")),
        "employer_type": str(data.get("employer_type", "consultancy")),
        "company_model": data.get("company_model"),
        "summary_en": data.get("summary_en"),
        "sni_primary_code": data.get("sni_primary_code"),
        "sni_primary_label": data.get("sni_primary_label"),
        "hq_municipality": data.get("hq_municipality"),
        "has_gothenburg_office": int(bool(data.get("has_gothenburg_office", True))),
        "website_url": data.get("website_url"),
        "careers_url": data.get("careers_url"),
        "logo_url": data.get("logo_url"),
        "has_almega_kompetensforetagen": int(bool(data.get("has_almega_kompetensforetagen", False))),
        "has_innovationsforetagen": int(bool(data.get("has_innovationsforetagen", False))),
        "has_kollektivavtal": int(bool(data.get("has_kollektivavtal", False))),
        "almega_verified_at": data.get("almega_verified_at"),
        "trust_source_url": data.get("trust_source_url"),
        "sampled_ads_count": int(data.get("sampled_ads_count", 0)),
        "english_ads_count": int(data.get("english_ads_count", 0)),
        "swedish_ads_count": int(data.get("swedish_ads_count", 0)),
        "other_lang_ads_count": int(data.get("other_lang_ads_count", 0)),
        "english_ratio_pct": data.get("english_ratio_pct"),
        "active_vgr_roles_count": int(data.get("active_vgr_roles_count", 0)),
        "active_gbg_roles_count": int(data.get("active_gbg_roles_count", 0)),
        "roles_posted_30d_count": int(data.get("roles_posted_30d_count", 0)),
        "roles_posted_90d_count": int(data.get("roles_posted_90d_count", 0)),
        "hiring_trend_90d": str(data.get("hiring_trend_90d", "inactive")),
        "first_seen_at": str(data.get("first_seen_at") or now),
        "updated_at": str(data.get("updated_at") or now),
    }

    conn.execute(
        """
        INSERT INTO companies (
            org_nr, legal_name, display_name,
            is_directory_eligible, eligibility_status, exclusion_reason,
            discovery_source, hiring_signal_mode,
            employer_type, company_model, summary_en,
            sni_primary_code, sni_primary_label, hq_municipality,
            has_gothenburg_office, website_url, careers_url, logo_url,
            has_almega_kompetensforetagen, has_innovationsforetagen, has_kollektivavtal,
            almega_verified_at, trust_source_url,
            sampled_ads_count, english_ads_count, swedish_ads_count,
            other_lang_ads_count, english_ratio_pct,
            active_vgr_roles_count, active_gbg_roles_count,
            roles_posted_30d_count, roles_posted_90d_count, hiring_trend_90d,
            first_seen_at, updated_at
        ) VALUES (
            :org_nr, :legal_name, :display_name,
            :is_directory_eligible, :eligibility_status, :exclusion_reason,
            :discovery_source, :hiring_signal_mode,
            :employer_type, :company_model, :summary_en,
            :sni_primary_code, :sni_primary_label, :hq_municipality,
            :has_gothenburg_office, :website_url, :careers_url, :logo_url,
            :has_almega_kompetensforetagen, :has_innovationsforetagen, :has_kollektivavtal,
            :almega_verified_at, :trust_source_url,
            :sampled_ads_count, :english_ads_count, :swedish_ads_count,
            :other_lang_ads_count, :english_ratio_pct,
            :active_vgr_roles_count, :active_gbg_roles_count,
            :roles_posted_30d_count, :roles_posted_90d_count, :hiring_trend_90d,
            :first_seen_at, :updated_at
        )
        ON CONFLICT(org_nr) DO UPDATE SET
            legal_name = excluded.legal_name,
            display_name = excluded.display_name,
            is_directory_eligible = excluded.is_directory_eligible,
            eligibility_status = excluded.eligibility_status,
            exclusion_reason = excluded.exclusion_reason,
            discovery_source = excluded.discovery_source,
            hiring_signal_mode = excluded.hiring_signal_mode,
            employer_type = excluded.employer_type,
            company_model = excluded.company_model,
            summary_en = COALESCE(excluded.summary_en, companies.summary_en),
            sni_primary_code = COALESCE(excluded.sni_primary_code, companies.sni_primary_code),
            sni_primary_label = COALESCE(excluded.sni_primary_label, companies.sni_primary_label),
            hq_municipality = COALESCE(excluded.hq_municipality, companies.hq_municipality),
            has_gothenburg_office = excluded.has_gothenburg_office,
            website_url = COALESCE(excluded.website_url, companies.website_url),
            careers_url = COALESCE(excluded.careers_url, companies.careers_url),
            logo_url = COALESCE(excluded.logo_url, companies.logo_url),
            has_almega_kompetensforetagen = excluded.has_almega_kompetensforetagen,
            has_innovationsforetagen = excluded.has_innovationsforetagen,
            has_kollektivavtal = excluded.has_kollektivavtal,
            almega_verified_at = COALESCE(excluded.almega_verified_at, companies.almega_verified_at),
            trust_source_url = COALESCE(excluded.trust_source_url, companies.trust_source_url),
            sampled_ads_count = excluded.sampled_ads_count,
            english_ads_count = excluded.english_ads_count,
            swedish_ads_count = excluded.swedish_ads_count,
            other_lang_ads_count = excluded.other_lang_ads_count,
            english_ratio_pct = excluded.english_ratio_pct,
            active_vgr_roles_count = excluded.active_vgr_roles_count,
            active_gbg_roles_count = excluded.active_gbg_roles_count,
            roles_posted_30d_count = excluded.roles_posted_30d_count,
            roles_posted_90d_count = excluded.roles_posted_90d_count,
            hiring_trend_90d = excluded.hiring_trend_90d,
            updated_at = excluded.updated_at
        """,
        params,
    )


def upsert_job_postings(conn: sqlite3.Connection, postings: Iterable[Mapping[str, Any]]) -> int:
    """Idempotently upsert JobTech job postings keyed by `ad_id`."""
    now = utc_now_iso()
    rows: list[dict[str, Any]] = []
    for p in postings:
        org_nr = validate_org_nr(str(p["org_nr"]))
        rows.append(
            {
                "ad_id": str(p["ad_id"]),
                "org_nr": org_nr,
                "region_id": str(p.get("region_id") or "gothenburg"),
                "headline": str(p["headline"]).strip(),
                "description_snippet": p.get("description_snippet"),
                "detected_language": str(p["detected_language"]),
                "language_confidence": float(p.get("language_confidence", 1.0)),
                "county_code": str(p["county_code"]),
                "municipality_code": p.get("municipality_code"),
                "municipality_name": p.get("municipality_name"),
                "occupation_label": p.get("occupation_label"),
                "number_of_vacancies": max(1, int(p.get("number_of_vacancies") or 1)),
                "application_url": p.get("application_url"),
                "source_url": str(p["source_url"]),
                "published_at": str(p["published_at"]),
                "application_deadline_at": p.get("application_deadline_at"),
                "removed_at": p.get("removed_at"),
                "is_active": int(bool(p.get("is_active", True))),
                "ingested_at": str(p.get("ingested_at") or now),
            }
        )

    if not rows:
        return 0

    conn.executemany(
        """
        INSERT INTO job_postings (
            ad_id, org_nr, region_id, headline, description_snippet,
            detected_language, language_confidence,
            county_code, municipality_code, municipality_name,
            occupation_label, number_of_vacancies,
            application_url, source_url,
            published_at, application_deadline_at, removed_at,
            is_active, ingested_at
        ) VALUES (
            :ad_id, :org_nr, :region_id, :headline, :description_snippet,
            :detected_language, :language_confidence,
            :county_code, :municipality_code, :municipality_name,
            :occupation_label, :number_of_vacancies,
            :application_url, :source_url,
            :published_at, :application_deadline_at, :removed_at,
            :is_active, :ingested_at
        )
        ON CONFLICT(ad_id) DO UPDATE SET
            org_nr = excluded.org_nr,
            region_id = excluded.region_id,
            headline = excluded.headline,
            description_snippet = excluded.description_snippet,
            detected_language = excluded.detected_language,
            language_confidence = excluded.language_confidence,
            county_code = excluded.county_code,
            municipality_code = excluded.municipality_code,
            municipality_name = excluded.municipality_name,
            occupation_label = excluded.occupation_label,
            number_of_vacancies = excluded.number_of_vacancies,
            application_url = excluded.application_url,
            source_url = excluded.source_url,
            published_at = excluded.published_at,
            application_deadline_at = excluded.application_deadline_at,
            removed_at = excluded.removed_at,
            is_active = excluded.is_active,
            ingested_at = excluded.ingested_at
        """,
        rows,
    )
    return len(rows)


def upsert_company_region(conn: sqlite3.Connection, data: Mapping[str, Any]) -> None:
    """Idempotently upsert per-region metrics for a company `(org_nr, region_id)`."""
    org_nr = validate_org_nr(str(data["org_nr"]))
    now = utc_now_iso()
    conn.execute(
        """
        INSERT INTO company_regions (
            org_nr, region_id, is_curated_in_region,
            sampled_ads_count, english_ads_count, swedish_ads_count,
            other_lang_ads_count, english_ratio_pct,
            active_roles_count, roles_posted_30d_count, roles_posted_90d_count,
            hiring_trend_90d, updated_at
        ) VALUES (
            :org_nr, :region_id, :is_curated_in_region,
            :sampled_ads_count, :english_ads_count, :swedish_ads_count,
            :other_lang_ads_count, :english_ratio_pct,
            :active_roles_count, :roles_posted_30d_count, :roles_posted_90d_count,
            :hiring_trend_90d, :updated_at
        )
        ON CONFLICT(org_nr, region_id) DO UPDATE SET
            is_curated_in_region = excluded.is_curated_in_region,
            sampled_ads_count = excluded.sampled_ads_count,
            english_ads_count = excluded.english_ads_count,
            swedish_ads_count = excluded.swedish_ads_count,
            other_lang_ads_count = excluded.other_lang_ads_count,
            english_ratio_pct = excluded.english_ratio_pct,
            active_roles_count = excluded.active_roles_count,
            roles_posted_30d_count = excluded.roles_posted_30d_count,
            roles_posted_90d_count = excluded.roles_posted_90d_count,
            hiring_trend_90d = excluded.hiring_trend_90d,
            updated_at = excluded.updated_at
        """,
        {
            "org_nr": org_nr,
            "region_id": str(data["region_id"]),
            "is_curated_in_region": int(bool(data.get("is_curated_in_region", False))),
            "sampled_ads_count": int(data.get("sampled_ads_count", 0)),
            "english_ads_count": int(data.get("english_ads_count", 0)),
            "swedish_ads_count": int(data.get("swedish_ads_count", 0)),
            "other_lang_ads_count": int(data.get("other_lang_ads_count", 0)),
            "english_ratio_pct": data.get("english_ratio_pct"),
            "active_roles_count": int(data.get("active_roles_count", 0)),
            "roles_posted_30d_count": int(data.get("roles_posted_30d_count", 0)),
            "roles_posted_90d_count": int(data.get("roles_posted_90d_count", 0)),
            "hiring_trend_90d": str(data.get("hiring_trend_90d", "inactive")),
            "updated_at": str(data.get("updated_at") or now),
        },
    )


def prune_company_regions(
    conn: sqlite3.Connection,
    region_id: str,
    keep_org_nrs: Iterable[str],
    *,
    employer_type: str | None = None,
) -> None:
    """Remove stale `company_regions` rows for `region_id` (optionally scoped by `employer_type`)."""
    keep_list = sorted({validate_org_nr(o) for o in keep_org_nrs})
    type_clause = ""
    extra_params: list[Any] = []
    if employer_type in ("consultancy", "direct_employer"):
        type_clause = " AND org_nr IN (SELECT org_nr FROM companies WHERE employer_type = ?)"
        extra_params.append(employer_type)

    if not keep_list:
        conn.execute(
            f"DELETE FROM company_regions WHERE region_id = ?{type_clause}",
            [region_id, *extra_params],
        )
        return
    placeholders = ",".join("?" for _ in keep_list)
    conn.execute(
        f"DELETE FROM company_regions WHERE region_id = ?{type_clause} AND org_nr NOT IN ({placeholders})",
        [region_id, *extra_params, *keep_list],
    )


def deactivate_stale_postings(
    conn: sqlite3.Connection,
    region_id: str,
    live_ad_ids: Iterable[str],
    *,
    employer_type: str | None = None,
    mark_missing_inactive: bool = False,
) -> int:
    """Mark past-deadline postings (and optionally postings missing from live feed) `is_active = 0`."""
    now = utc_now_iso()
    type_clause = ""
    extra_params: list[Any] = []
    if employer_type in ("consultancy", "direct_employer"):
        type_clause = " AND org_nr IN (SELECT org_nr FROM companies WHERE employer_type = ?)"
        extra_params.append(employer_type)

    updated = 0
    cur = conn.execute(
        f"""
        UPDATE job_postings
        SET is_active = 0,
            removed_at = COALESCE(removed_at, ?)
        WHERE region_id = ?
          AND is_active = 1
          AND application_deadline_at IS NOT NULL
          AND date(application_deadline_at) < date('now')
          {type_clause}
        """,
        [now, region_id, *extra_params],
    )
    updated += cur.rowcount

    if mark_missing_inactive:
        live_list = sorted({str(aid).strip() for aid in live_ad_ids if str(aid).strip()})
        if not live_list:
            cur2 = conn.execute(
                f"""
                UPDATE job_postings
                SET is_active = 0,
                    removed_at = COALESCE(removed_at, ?)
                WHERE region_id = ?
                  AND is_active = 1
                  {type_clause}
                """,
                [now, region_id, *extra_params],
            )
            updated += cur2.rowcount
        else:
            # SQLite parameter limit safety via temp table or chunked check
            placeholders = ",".join("?" for _ in live_list)
            if len(live_list) <= 800:
                cur2 = conn.execute(
                    f"""
                    UPDATE job_postings
                    SET is_active = 0,
                        removed_at = COALESCE(removed_at, ?)
                    WHERE region_id = ?
                      AND is_active = 1
                      {type_clause}
                      AND ad_id NOT IN ({placeholders})
                    """,
                    [now, region_id, *extra_params, *live_list],
                )
                updated += cur2.rowcount
            else:
                active_rows = conn.execute(
                    f"""
                    SELECT ad_id FROM job_postings
                    WHERE region_id = ? AND is_active = 1{type_clause}
                    """,
                    [region_id, *extra_params],
                ).fetchall()
                live_set = set(live_list)
                stale_ids = [r["ad_id"] for r in active_rows if r["ad_id"] not in live_set]
                for i in range(0, len(stale_ids), 500):
                    chunk = stale_ids[i : i + 500]
                    c_ph = ",".join("?" for _ in chunk)
                    cur2 = conn.execute(
                        f"""
                        UPDATE job_postings
                        SET is_active = 0,
                            removed_at = COALESCE(removed_at, ?)
                        WHERE region_id = ? AND ad_id IN ({c_ph})
                        """,
                        [now, region_id, *chunk],
                    )
                    updated += cur2.rowcount

    return updated


def upsert_enrichment(
    conn: sqlite3.Connection,
    org_nr: str,
    *,
    is_consulting_or_staffing: bool | None,
    company_model: str | None,
    classification_confidence: float,
    summary_en: str | None,
    model_rationale_en: str | None,
    evidence_quotes: Sequence[Mapping[str, Any]],
    verticals: Sequence[str],
    seniority_profiles: Sequence[str],
    extracted_careers_url: str | None,
    kollektivavtal_signal: bool | None,
    kollektivavtal_evidence: str | None,
    source_urls: Sequence[str],
    input_content_sha256: str,
    prompt_version: str,
    schema_version: str,
    llm_model: str | None,
    enriched_at: str | None = None,
) -> None:
    """Idempotently upsert 1:1 canonical enrichment provenance and sync facet tables."""
    clean_org = validate_org_nr(org_nr)
    now = enriched_at or utc_now_iso()

    conn.execute(
        """
        INSERT INTO enrichments (
            org_nr, is_consulting_or_staffing, company_model,
            classification_confidence, summary_en, model_rationale_en,
            evidence_quotes_json, verticals_json, seniority_profiles_json,
            extracted_careers_url, kollektivavtal_signal, kollektivavtal_evidence,
            source_urls_json, input_content_sha256,
            prompt_version, schema_version, llm_model, enriched_at
        ) VALUES (
            :org_nr, :is_consulting_or_staffing, :company_model,
            :classification_confidence, :summary_en, :model_rationale_en,
            :evidence_quotes_json, :verticals_json, :seniority_profiles_json,
            :extracted_careers_url, :kollektivavtal_signal, :kollektivavtal_evidence,
            :source_urls_json, :input_content_sha256,
            :prompt_version, :schema_version, :llm_model, :enriched_at
        )
        ON CONFLICT(org_nr) DO UPDATE SET
            is_consulting_or_staffing = excluded.is_consulting_or_staffing,
            company_model = excluded.company_model,
            classification_confidence = excluded.classification_confidence,
            summary_en = excluded.summary_en,
            model_rationale_en = excluded.model_rationale_en,
            evidence_quotes_json = excluded.evidence_quotes_json,
            verticals_json = excluded.verticals_json,
            seniority_profiles_json = excluded.seniority_profiles_json,
            extracted_careers_url = excluded.extracted_careers_url,
            kollektivavtal_signal = excluded.kollektivavtal_signal,
            kollektivavtal_evidence = excluded.kollektivavtal_evidence,
            source_urls_json = excluded.source_urls_json,
            input_content_sha256 = excluded.input_content_sha256,
            prompt_version = excluded.prompt_version,
            schema_version = excluded.schema_version,
            llm_model = excluded.llm_model,
            enriched_at = excluded.enriched_at
        """,
        {
            "org_nr": clean_org,
            "is_consulting_or_staffing": (
                None if is_consulting_or_staffing is None else int(bool(is_consulting_or_staffing))
            ),
            "company_model": company_model,
            "classification_confidence": float(classification_confidence),
            "summary_en": summary_en,
            "model_rationale_en": model_rationale_en,
            "evidence_quotes_json": json.dumps(list(evidence_quotes), ensure_ascii=False),
            "verticals_json": json.dumps(list(verticals), ensure_ascii=False),
            "seniority_profiles_json": json.dumps(list(seniority_profiles), ensure_ascii=False),
            "extracted_careers_url": extracted_careers_url,
            "kollektivavtal_signal": (
                None if kollektivavtal_signal is None else int(bool(kollektivavtal_signal))
            ),
            "kollektivavtal_evidence": kollektivavtal_evidence,
            "source_urls_json": json.dumps(list(source_urls), ensure_ascii=False),
            "input_content_sha256": input_content_sha256,
            "prompt_version": prompt_version,
            "schema_version": schema_version,
            "llm_model": llm_model,
            "enriched_at": now,
        },
    )

    replace_company_facets(conn, clean_org, verticals=verticals, seniorities=seniority_profiles)


def replace_company_facets(
    conn: sqlite3.Connection,
    org_nr: str,
    *,
    verticals: Sequence[str],
    seniorities: Sequence[str],
) -> None:
    """Idempotently replace normalized M:N facet rows for a company."""
    clean_org = validate_org_nr(org_nr)
    conn.execute("DELETE FROM company_verticals WHERE org_nr = ?", (clean_org,))
    conn.execute("DELETE FROM company_seniorities WHERE org_nr = ?", (clean_org,))

    unique_verticals = list(dict.fromkeys(verticals))
    unique_seniorities = list(dict.fromkeys(seniorities))

    if unique_verticals:
        conn.executemany(
            "INSERT INTO company_verticals (org_nr, vertical) VALUES (?, ?)",
            [(clean_org, v) for v in unique_verticals],
        )
    if unique_seniorities:
        conn.executemany(
            "INSERT INTO company_seniorities (org_nr, seniority) VALUES (?, ?)",
            [(clean_org, s) for s in unique_seniorities],
        )


def get_dataset_summary(conn: sqlite3.Connection) -> dict[str, Any]:
    """Return high-level counts for ETL verification and QA audits."""
    total_companies = conn.execute("SELECT COUNT(*) FROM companies").fetchone()[0]
    eligible_companies = conn.execute(
        "SELECT COUNT(*) FROM companies WHERE is_directory_eligible = 1"
    ).fetchone()[0]
    total_postings = conn.execute("SELECT COUNT(*) FROM job_postings").fetchone()[0]
    active_postings = conn.execute(
        """
        SELECT COUNT(*) FROM job_postings
        WHERE is_active = 1
          AND (application_deadline_at IS NULL OR date(application_deadline_at) >= date('now'))
        """
    ).fetchone()[0]
    total_enrichments = conn.execute("SELECT COUNT(*) FROM enrichments").fetchone()[0]
    models = dict(
        conn.execute(
            """
            SELECT COALESCE(company_model, 'NULL'), COUNT(*)
            FROM companies
            WHERE is_directory_eligible = 1
            GROUP BY company_model
            """
        ).fetchall()
    )
    return {
        "total_companies": total_companies,
        "eligible_companies": eligible_companies,
        "total_postings": total_postings,
        "active_postings": active_postings,
        "total_enrichments": total_enrichments,
        "eligible_by_model": models,
    }


def _regional_stats_cte(region: str = "gothenburg") -> tuple[str, list[Any]]:
    """Build the `rs` CTE aggregating per-region or cross-hub company metrics."""
    if region == "all":
        cte = """
        WITH rs AS (
            SELECT
                org_nr,
                SUM(active_roles_count) AS active_roles_count,
                SUM(roles_posted_90d_count) AS roles_posted_90d_count,
                SUM(sampled_ads_count) AS sampled_ads_count,
                SUM(english_ads_count) AS english_ads_count,
                SUM(swedish_ads_count) AS swedish_ads_count,
                SUM(other_lang_ads_count) AS other_lang_ads_count,
                CASE
                    WHEN SUM(sampled_ads_count) > 0
                    THEN ROUND(100.0 * SUM(english_ads_count) / SUM(sampled_ads_count), 1)
                    ELSE NULL
                END AS english_ratio_pct,
                CASE
                    WHEN MAX(CASE
                        WHEN hiring_trend_90d = 'surging' THEN 3
                        WHEN hiring_trend_90d = 'steady' THEN 2
                        WHEN hiring_trend_90d = 'cooling' THEN 1
                        ELSE 0
                    END) = 3 THEN 'surging'
                    WHEN MAX(CASE
                        WHEN hiring_trend_90d = 'surging' THEN 3
                        WHEN hiring_trend_90d = 'steady' THEN 2
                        WHEN hiring_trend_90d = 'cooling' THEN 1
                        ELSE 0
                    END) = 2 THEN 'steady'
                    WHEN MAX(CASE
                        WHEN hiring_trend_90d = 'surging' THEN 3
                        WHEN hiring_trend_90d = 'steady' THEN 2
                        WHEN hiring_trend_90d = 'cooling' THEN 1
                        ELSE 0
                    END) = 1 THEN 'cooling'
                    ELSE 'inactive'
                END AS hiring_trend_90d,
                MAX(updated_at) AS region_updated_at
            FROM company_regions
            GROUP BY org_nr
        )
        """
        return cte, []

    cte = """
    WITH rs AS (
        SELECT
            org_nr,
            active_roles_count,
            roles_posted_90d_count,
            sampled_ads_count,
            english_ads_count,
            swedish_ads_count,
            other_lang_ads_count,
            english_ratio_pct,
            hiring_trend_90d,
            updated_at AS region_updated_at
        FROM company_regions
        WHERE region_id = ?
    )
    """
    return cte, [region]


def _mode_to_employer_type(mode: str | None) -> str:
    return "direct_employer" if mode == "direct" else "consultancy"


def get_meta_stats(
    conn: sqlite3.Connection,
    region: str = "gothenburg",
    mode: str = "consultancies",
) -> dict[str, Any]:
    """Return live summary stats for GET /api/v1/meta scoped to a hub and employer mode."""
    cte_sql, cte_params = _regional_stats_cte(region)
    target_type = _mode_to_employer_type(mode)
    row = conn.execute(
        f"""
        {cte_sql}
        SELECT
            COALESCE(SUM(CASE WHEN c.employer_type = ? THEN 1 ELSE 0 END), 0) AS total_eligible,
            COALESCE(SUM(CASE WHEN c.employer_type = ? AND rs.active_roles_count > 0 THEN 1 ELSE 0 END), 0) AS actively_hiring,
            COALESCE(SUM(CASE WHEN c.employer_type = ? THEN rs.active_roles_count ELSE 0 END), 0) AS total_active_roles,
            COALESCE(SUM(CASE WHEN c.employer_type = ? AND rs.sampled_ads_count > 0 AND rs.english_ratio_pct >= 50.0 THEN 1 ELSE 0 END), 0) AS en_50_plus,
            COALESCE(SUM(CASE WHEN c.employer_type = 'consultancy' THEN 1 ELSE 0 END), 0) AS consultancy_count,
            COALESCE(SUM(CASE WHEN c.employer_type = 'direct_employer' THEN 1 ELSE 0 END), 0) AS direct_employer_count,
            MAX(COALESCE(rs.region_updated_at, c.updated_at)) AS last_updated_at
        FROM companies c
        JOIN rs ON rs.org_nr = c.org_nr
        WHERE c.is_directory_eligible = 1
        """,
        [*cte_params, target_type, target_type, target_type, target_type],
    ).fetchone()
    return {
        "totalEligibleCompanies": int(row["total_eligible"] or 0),
        "activelyHiringCompanies": int(row["actively_hiring"] or 0),
        "totalActiveVgrRoles": int(row["total_active_roles"] or 0),
        "englishFriendly50PlusCompanies": int(row["en_50_plus"] or 0),
        "consultancyCount": int(row["consultancy_count"] or 0),
        "directEmployerCount": int(row["direct_employer_count"] or 0),
        "lastUpdatedAt": row["last_updated_at"],
    }


def _extract_website_domain(website_url: str | None, careers_url: str | None) -> str | None:
    """Return clean canonical host domain for favicon/logo fallback, excluding third-party ATS hosts."""
    for raw in (website_url, careers_url):
        if not raw or not raw.strip():
            continue
        cleaned = raw.strip()
        if not cleaned.startswith(("http://", "https://")):
            cleaned = f"https://{cleaned}"
        host = urlparse(cleaned).netloc.lower().split(":", 1)[0].removeprefix("www.")
        if not host or "." not in host:
            continue
        if any(host == ats or host.endswith(f".{ats}") for ats in _ATS_HOSTS_FOR_DOMAIN):
            continue
        return host
    return None


def _build_where_clause(
    *,
    mode: str = "consultancies",
    q: str | None = None,
    models: Sequence[str] = (),
    min_en: float | None = None,
    active_only: bool = False,
    source: str | None = None,
    org_nrs: Sequence[str] = (),
    verticals: Sequence[str] = (),
    seniorities: Sequence[str] = (),
    trust_badges: Sequence[str] = (),
) -> tuple[str, list[Any]]:
    target_type = _mode_to_employer_type(mode)
    clauses: list[str] = ["c.is_directory_eligible = 1", "c.employer_type = ?"]
    params: list[Any] = [target_type]

    if q and q.strip():
        like = f"%{q.strip().lower()}%"
        clauses.append(
            "("
            "lower(c.display_name) LIKE ? OR "
            "lower(c.legal_name) LIKE ? OR "
            "c.org_nr LIKE ? OR "
            "lower(COALESCE(c.summary_en, '')) LIKE ? OR "
            "EXISTS (SELECT 1 FROM company_verticals cvq WHERE cvq.org_nr = c.org_nr AND lower(cvq.vertical) LIKE ?)"
            ")"
        )
        params.extend([like, like, like, like, like])

    if models:
        placeholders = ",".join("?" for _ in models)
        clauses.append(f"c.company_model IN ({placeholders})")
        params.extend(models)

    if min_en is not None and min_en > 0:
        clauses.append("rs.sampled_ads_count > 0 AND rs.english_ratio_pct >= ?")
        params.append(float(min_en))

    if active_only:
        clauses.append("rs.active_roles_count > 0")

    if source in ("platsbanken", "curated_flagship"):
        clauses.append("c.discovery_source = ?")
        params.append(source)

    if org_nrs:
        clean_orgs = [o.strip() for o in org_nrs if o and o.strip()]
        if clean_orgs:
            placeholders = ",".join("?" for _ in clean_orgs)
            clauses.append(f"c.org_nr IN ({placeholders})")
            params.extend(clean_orgs)
        else:
            clauses.append("1 = 0")

    if verticals:
        placeholders = ",".join("?" for _ in verticals)
        clauses.append(
            f"EXISTS (SELECT 1 FROM company_verticals cv WHERE cv.org_nr = c.org_nr AND cv.vertical IN ({placeholders}))"
        )
        params.extend(verticals)

    if seniorities:
        placeholders = ",".join("?" for _ in seniorities)
        clauses.append(
            f"EXISTS (SELECT 1 FROM company_seniorities cs WHERE cs.org_nr = c.org_nr AND cs.seniority IN ({placeholders}))"
        )
        params.extend(seniorities)

    for badge in trust_badges:
        if badge == "almega_kompetensforetagen":
            clauses.append("c.has_almega_kompetensforetagen = 1")
        elif badge == "innovationsforetagen":
            clauses.append("c.has_innovationsforetagen = 1")
        elif badge == "kollektivavtal":
            clauses.append("c.has_kollektivavtal = 1")

    return " AND ".join(clauses), params


def _extract_trust_badges(row: sqlite3.Row) -> list[str]:
    badges: list[str] = []
    if row["has_almega_kompetensforetagen"]:
        badges.append("almega_kompetensforetagen")
    if row["has_innovationsforetagen"]:
        badges.append("innovationsforetagen")
    if row["has_kollektivavtal"]:
        badges.append("kollektivavtal")
    return badges


def _load_company_facets_map(
    conn: sqlite3.Connection,
    org_nrs: Sequence[str],
) -> tuple[dict[str, list[str]], dict[str, list[str]]]:
    if not org_nrs:
        return {}, {}
    placeholders = ",".join("?" for _ in org_nrs)
    verts: dict[str, list[str]] = {o: [] for o in org_nrs}
    sens: dict[str, list[str]] = {o: [] for o in org_nrs}

    for r in conn.execute(
        f"SELECT org_nr, vertical FROM company_verticals WHERE org_nr IN ({placeholders}) ORDER BY vertical",
        list(org_nrs),
    ).fetchall():
        verts[r["org_nr"]].append(r["vertical"])

    for r in conn.execute(
        f"SELECT org_nr, seniority FROM company_seniorities WHERE org_nr IN ({placeholders}) ORDER BY seniority",
        list(org_nrs),
    ).fetchall():
        sens[r["org_nr"]].append(r["seniority"])

    return verts, sens


def _load_top_municipalities_map(
    conn: sqlite3.Connection,
    org_nrs: Sequence[str],
    limit_per_company: int = 2,
    region: str = "gothenburg",
) -> dict[str, list[str]]:
    if not org_nrs:
        return {}
    placeholders = ",".join("?" for _ in org_nrs)
    result: dict[str, list[str]] = {o: [] for o in org_nrs}
    region_clause = "" if region == "all" else "AND region_id = ?"
    params: list[Any] = [*org_nrs] if region == "all" else [*org_nrs, region]
    rows = conn.execute(
        f"""
        SELECT org_nr, municipality_name, COUNT(*) AS cnt
        FROM job_postings
        WHERE org_nr IN ({placeholders})
          {region_clause}
          AND municipality_name IS NOT NULL AND trim(municipality_name) != ''
        GROUP BY org_nr, municipality_name
        ORDER BY org_nr ASC, cnt DESC, municipality_name ASC
        """,
        params,
    ).fetchall()
    for r in rows:
        lst = result[r["org_nr"]]
        if len(lst) < limit_per_company:
            lst.append(r["municipality_name"])
    return result


def _load_active_regions_map(
    conn: sqlite3.Connection,
    org_nrs: Sequence[str],
) -> dict[str, list[str]]:
    if not org_nrs:
        return {}
    placeholders = ",".join("?" for _ in org_nrs)
    result: dict[str, list[str]] = {o: [] for o in org_nrs}
    rows = conn.execute(
        f"SELECT org_nr, region_id FROM company_regions WHERE org_nr IN ({placeholders}) ORDER BY region_id",
        list(org_nrs),
    ).fetchall()
    for r in rows:
        result[r["org_nr"]].append(r["region_id"])
    return result


def _row_to_card_item(
    row: sqlite3.Row,
    verticals: list[str],
    seniorities: list[str],
    top_municipalities: list[str] | None = None,
    active_regions: list[str] | None = None,
) -> dict[str, Any]:
    sampled = int(row["rs_sampled_ads_count"] if row["rs_sampled_ads_count"] is not None else 0)
    website_url = row["website_url"]
    careers_url = row["careers_url"]
    active_roles = int(row["rs_active_roles_count"] if row["rs_active_roles_count"] is not None else 0)
    return {
        "org_nr": row["org_nr"],
        "legal_name": row["legal_name"],
        "display_name": row["display_name"],
        "discovery_source": row["discovery_source"],
        "hiring_signal_mode": row["hiring_signal_mode"],
        "employer_type": row["employer_type"],
        "company_model": row["company_model"],
        "summary_en": row["summary_en"],
        "hq_municipality": row["hq_municipality"],
        "has_gothenburg_office": bool(row["has_gothenburg_office"]),
        "website_url": website_url,
        "careers_url": careers_url,
        "logo_url": row["logo_url"],
        "website_domain": _extract_website_domain(website_url, careers_url),
        "top_municipalities": top_municipalities or [],
        "active_regions": active_regions or [],
        "trust_badges": _extract_trust_badges(row),
        "verticals": verticals,
        "seniority_profiles": seniorities,
        "sampled_ads_count": sampled,
        "en_sample_size": sampled,
        "english_ads_count": int(row["rs_english_ads_count"] or 0),
        "swedish_ads_count": int(row["rs_swedish_ads_count"] or 0),
        "other_lang_ads_count": int(row["rs_other_lang_ads_count"] or 0),
        "english_ratio_pct": row["rs_english_ratio_pct"],
        "active_vgr_roles_count": active_roles,
        "active_gbg_roles_count": active_roles,
        "roles_posted_90d_count": int(row["rs_roles_posted_90d_count"] or 0),
        "hiring_trend_90d": row["rs_hiring_trend_90d"] or "inactive",
    }


def query_companies(
    conn: sqlite3.Connection,
    *,
    region: str = "gothenburg",
    mode: str = "consultancies",
    q: str | None = None,
    models: Sequence[str] = (),
    min_en: float | None = None,
    active_only: bool = False,
    source: str | None = None,
    org_nrs: Sequence[str] = (),
    verticals: Sequence[str] = (),
    seniorities: Sequence[str] = (),
    trust_badges: Sequence[str] = (),
    sort: str = "active_roles_desc",
    page: int = 1,
    page_size: int = 24,
    canonical_models: Sequence[str] = (),
    canonical_verticals: Sequence[str] = (),
    canonical_seniorities: Sequence[str] = (),
    canonical_trust_badges: Sequence[str] = (),
) -> dict[str, Any]:
    """Query eligible companies for a hub and employer mode with pagination, sorting, and disjunctive facets."""
    cte_sql, cte_params = _regional_stats_cte(region)
    where_sql, params = _build_where_clause(
        mode=mode,
        q=q,
        models=models,
        min_en=min_en,
        active_only=active_only,
        source=source,
        org_nrs=org_nrs,
        verticals=verticals,
        seniorities=seniorities,
        trust_badges=trust_badges,
    )

    total = int(
        conn.execute(
            f"""
            {cte_sql}
            SELECT COUNT(*)
            FROM companies c
            JOIN rs ON rs.org_nr = c.org_nr
            WHERE {where_sql}
            """,
            [*cte_params, *params],
        ).fetchone()[0]
    )
    total_pages = (total + page_size - 1) // page_size if total > 0 else 0

    if sort in ("english_ratio_desc", "english_desc"):
        order_sql = (
            "(rs.english_ratio_pct IS NULL) ASC, "
            "rs.english_ratio_pct DESC, "
            "rs.sampled_ads_count DESC, "
            "lower(c.display_name) ASC"
        )
    elif sort == "name_asc":
        order_sql = "lower(c.display_name) ASC"
    else:
        order_sql = (
            "rs.active_roles_count DESC, "
            "rs.roles_posted_90d_count DESC, "
            "(c.hiring_signal_mode = 'broker_portal') DESC, "
            "lower(c.display_name) ASC"
        )

    offset = (page - 1) * page_size
    rows = conn.execute(
        f"""
        {cte_sql}
        SELECT
            c.*,
            rs.sampled_ads_count AS rs_sampled_ads_count,
            rs.english_ads_count AS rs_english_ads_count,
            rs.swedish_ads_count AS rs_swedish_ads_count,
            rs.other_lang_ads_count AS rs_other_lang_ads_count,
            rs.english_ratio_pct AS rs_english_ratio_pct,
            rs.active_roles_count AS rs_active_roles_count,
            rs.roles_posted_90d_count AS rs_roles_posted_90d_count,
            rs.hiring_trend_90d AS rs_hiring_trend_90d
        FROM companies c
        JOIN rs ON rs.org_nr = c.org_nr
        WHERE {where_sql}
        ORDER BY {order_sql}
        LIMIT ? OFFSET ?
        """,
        [*cte_params, *params, page_size, offset],
    ).fetchall()

    org_nrs_page = [r["org_nr"] for r in rows]
    verts_map, sens_map = _load_company_facets_map(conn, org_nrs_page)
    munis_map = _load_top_municipalities_map(conn, org_nrs_page, limit_per_company=2, region=region)
    regions_map = _load_active_regions_map(conn, org_nrs_page)
    items = [
        _row_to_card_item(
            r,
            verts_map.get(r["org_nr"], []),
            sens_map.get(r["org_nr"], []),
            munis_map.get(r["org_nr"], []),
            regions_map.get(r["org_nr"], []),
        )
        for r in rows
    ]

    # Disjunctive (exclude-own-facet) counters scoped to selected region & mode
    # 1. Models facet (exclude `models`)
    w_m, p_m = _build_where_clause(
        mode=mode, q=q, models=(), min_en=min_en, active_only=active_only, source=source, org_nrs=org_nrs,
        verticals=verticals, seniorities=seniorities, trust_badges=trust_badges,
    )
    m_counts = {
        r["company_model"]: int(r["cnt"])
        for r in conn.execute(
            f"""
            {cte_sql}
            SELECT c.company_model, COUNT(*) AS cnt
            FROM companies c
            JOIN rs ON rs.org_nr = c.org_nr
            WHERE {w_m} AND c.company_model IS NOT NULL
            GROUP BY c.company_model
            """,
            [*cte_params, *p_m],
        ).fetchall()
    }

    # 2. Verticals facet (exclude `verticals`)
    w_v, p_v = _build_where_clause(
        mode=mode, q=q, models=models, min_en=min_en, active_only=active_only, source=source, org_nrs=org_nrs,
        verticals=(), seniorities=seniorities, trust_badges=trust_badges,
    )
    v_counts = {
        r["vertical"]: int(r["cnt"])
        for r in conn.execute(
            f"""
            {cte_sql}
            SELECT cv.vertical, COUNT(DISTINCT c.org_nr) AS cnt
            FROM companies c
            JOIN rs ON rs.org_nr = c.org_nr
            JOIN company_verticals cv ON cv.org_nr = c.org_nr
            WHERE {w_v}
            GROUP BY cv.vertical
            """,
            [*cte_params, *p_v],
        ).fetchall()
    }

    # 3. Seniorities facet (exclude `seniorities`)
    w_s, p_s = _build_where_clause(
        mode=mode, q=q, models=models, min_en=min_en, active_only=active_only, source=source, org_nrs=org_nrs,
        verticals=verticals, seniorities=(), trust_badges=trust_badges,
    )
    s_counts = {
        r["seniority"]: int(r["cnt"])
        for r in conn.execute(
            f"""
            {cte_sql}
            SELECT cs.seniority, COUNT(DISTINCT c.org_nr) AS cnt
            FROM companies c
            JOIN rs ON rs.org_nr = c.org_nr
            JOIN company_seniorities cs ON cs.org_nr = c.org_nr
            WHERE {w_s}
            GROUP BY cs.seniority
            """,
            [*cte_params, *p_s],
        ).fetchall()
    }

    # 4. Trust badges facet (exclude `trust_badges`)
    w_t, p_t = _build_where_clause(
        mode=mode, q=q, models=models, min_en=min_en, active_only=active_only, source=source, org_nrs=org_nrs,
        verticals=verticals, seniorities=seniorities, trust_badges=(),
    )
    t_row = conn.execute(
        f"""
        {cte_sql}
        SELECT
            COALESCE(SUM(CASE WHEN c.has_almega_kompetensforetagen = 1 THEN 1 ELSE 0 END), 0) AS kf,
            COALESCE(SUM(CASE WHEN c.has_innovationsforetagen = 1 THEN 1 ELSE 0 END), 0) AS inf,
            COALESCE(SUM(CASE WHEN c.has_kollektivavtal = 1 THEN 1 ELSE 0 END), 0) AS koll
        FROM companies c
        JOIN rs ON rs.org_nr = c.org_nr
        WHERE {w_t}
        """,
        [*cte_params, *p_t],
    ).fetchone()
    t_counts = {
        "almega_kompetensforetagen": int(t_row["kf"] or 0),
        "innovationsforetagen": int(t_row["inf"] or 0),
        "kollektivavtal": int(t_row["koll"] or 0),
    }

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": total_pages,
        "items": items,
        "facets": {
            "models": [{"value": m, "count": m_counts.get(m, 0)} for m in canonical_models],
            "verticals": [{"value": v, "count": v_counts.get(v, 0)} for v in canonical_verticals],
            "seniorities": [{"value": s, "count": s_counts.get(s, 0)} for s in canonical_seniorities],
            "trust_badges": [{"value": t, "count": t_counts.get(t, 0)} for t in canonical_trust_badges],
        },
    }


def get_company_detail(
    conn: sqlite3.Connection,
    org_nr: str,
    *,
    region: str = "gothenburg",
) -> dict[str, Any] | None:
    """Return full company profile, provenance, evidence quotes, and up to 15 postings in the selected hub."""
    clean_org = validate_org_nr(org_nr)
    cte_sql, cte_params = _regional_stats_cte(region)
    row = conn.execute(
        f"""
        {cte_sql}
        SELECT
            c.*,
            rs.sampled_ads_count AS rs_sampled_ads_count,
            rs.english_ads_count AS rs_english_ads_count,
            rs.swedish_ads_count AS rs_swedish_ads_count,
            rs.other_lang_ads_count AS rs_other_lang_ads_count,
            rs.english_ratio_pct AS rs_english_ratio_pct,
            rs.active_roles_count AS rs_active_roles_count,
            rs.roles_posted_90d_count AS rs_roles_posted_90d_count,
            rs.hiring_trend_90d AS rs_hiring_trend_90d
        FROM companies c
        LEFT JOIN rs ON rs.org_nr = c.org_nr
        WHERE c.org_nr = ? AND c.is_directory_eligible = 1
        """,
        [*cte_params, clean_org],
    ).fetchone()
    if row is None:
        return None

    verts_map, sens_map = _load_company_facets_map(conn, [clean_org])
    munis_map = _load_top_municipalities_map(conn, [clean_org], limit_per_company=2, region=region)
    regions_map = _load_active_regions_map(conn, [clean_org])
    base = _row_to_card_item(
        row,
        verts_map.get(clean_org, []),
        sens_map.get(clean_org, []),
        munis_map.get(clean_org, []),
        regions_map.get(clean_org, []),
    )

    enr = conn.execute("SELECT * FROM enrichments WHERE org_nr = ?", (clean_org,)).fetchone()
    raw_quotes = json.loads(enr["evidence_quotes_json"]) if enr else []
    tagged_quotes: list[dict[str, Any]] = []
    for q_item in raw_quotes:
        q_text = str(q_item.get("quote") or "").strip()
        if not q_text:
            continue
        q_lang, _, _ = detect_ad_language(None, q_text)
        tagged_quotes.append(
            {
                "quote": q_text,
                "source_url": q_item.get("source_url"),
                "language": q_lang,
            }
        )
    # Prefer English quotes first, preserving relative order within same language
    tagged_quotes.sort(key=lambda item: item["language"] != "en")
    evidence_quotes = tagged_quotes

    source_urls = json.loads(enr["source_urls_json"]) if enr else []
    has_website_evidence = any("arbetsformedlingen.se" not in u for u in source_urls)

    region_filter_sql = "" if region == "all" else "AND region_id = ?"
    region_filter_params: list[Any] = [clean_org] if region == "all" else [clean_org, region]

    municipality_breakdown = [
        {"label": r["label"], "count": int(r["cnt"])}
        for r in conn.execute(
            f"""
            SELECT municipality_name AS label, COUNT(*) AS cnt
            FROM job_postings
            WHERE org_nr = ? {region_filter_sql}
              AND municipality_name IS NOT NULL AND trim(municipality_name) != ''
            GROUP BY municipality_name
            ORDER BY cnt DESC, label ASC
            """,
            region_filter_params,
        ).fetchall()
    ]

    role_counts_en: dict[str, int] = {}
    for r in conn.execute(
        f"""
        SELECT occupation_label AS label, COUNT(*) AS cnt
        FROM job_postings
        WHERE org_nr = ? {region_filter_sql}
          AND occupation_label IS NOT NULL AND trim(occupation_label) != ''
        GROUP BY occupation_label
        """,
        region_filter_params,
    ).fetchall():
        en_label = translate_occupation_label(r["label"])
        role_counts_en[en_label] = role_counts_en.get(en_label, 0) + int(r["cnt"])

    top_role_areas = [
        {"label": label, "count": cnt}
        for label, cnt in sorted(role_counts_en.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
    ]

    postings = [
        {
            "ad_id": p["ad_id"],
            "headline": p["headline"],
            "detected_language": p["detected_language"],
            "municipality_name": p["municipality_name"],
            "occupation_label": (
                translate_occupation_label(p["occupation_label"])
                if p["occupation_label"]
                else None
            ),
            "published_at": p["published_at"],
            "application_deadline_at": p["application_deadline_at"],
            "application_url": _normalize_http_url(p["application_url"]),
            "source_url": p["source_url"],
            "is_active": bool(p["is_active"]),
        }
        for p in conn.execute(
            f"""
            SELECT ad_id, headline, detected_language, municipality_name,
                   occupation_label, published_at, application_deadline_at,
                   application_url, source_url, is_active
            FROM job_postings
            WHERE org_nr = ? {region_filter_sql}
              AND (
                  is_active = 0
                  OR application_deadline_at IS NULL
                  OR date(application_deadline_at) >= date('now')
              )
            ORDER BY (detected_language = 'en') DESC, is_active DESC, published_at DESC
            LIMIT 15
            """,
            region_filter_params,
        ).fetchall()
    ]

    return {
        **base,
        "sni_primary_code": row["sni_primary_code"],
        "sni_primary_label": row["sni_primary_label"],
        "almega_verified_at": row["almega_verified_at"],
        "trust_source_url": row["trust_source_url"],
        "model_rationale_en": enr["model_rationale_en"] if enr else None,
        "classification_confidence": float(enr["classification_confidence"]) if enr else 0.0,
        "evidence_quotes": evidence_quotes,
        "kollektivavtal_evidence": enr["kollektivavtal_evidence"] if enr else None,
        "has_website_evidence": has_website_evidence,
        "municipality_breakdown": municipality_breakdown,
        "top_role_areas": top_role_areas,
        "active_postings": postings,
    }
