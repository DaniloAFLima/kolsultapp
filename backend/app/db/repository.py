"""Parameterized SQLite/ANSI SQL repository for companies, job postings, and enrichments."""

from __future__ import annotations

import datetime as dt
import json
import sqlite3
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from app.core.org_nr import validate_org_nr


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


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
        "company_model": data.get("company_model"),
        "summary_en": data.get("summary_en"),
        "sni_primary_code": data.get("sni_primary_code"),
        "sni_primary_label": data.get("sni_primary_label"),
        "hq_municipality": data.get("hq_municipality"),
        "has_gothenburg_office": int(bool(data.get("has_gothenburg_office", True))),
        "website_url": data.get("website_url"),
        "careers_url": data.get("careers_url"),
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
            company_model, summary_en,
            sni_primary_code, sni_primary_label, hq_municipality,
            has_gothenburg_office, website_url, careers_url,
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
            :company_model, :summary_en,
            :sni_primary_code, :sni_primary_label, :hq_municipality,
            :has_gothenburg_office, :website_url, :careers_url,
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
            company_model = excluded.company_model,
            summary_en = COALESCE(excluded.summary_en, companies.summary_en),
            sni_primary_code = COALESCE(excluded.sni_primary_code, companies.sni_primary_code),
            sni_primary_label = COALESCE(excluded.sni_primary_label, companies.sni_primary_label),
            hq_municipality = COALESCE(excluded.hq_municipality, companies.hq_municipality),
            has_gothenburg_office = excluded.has_gothenburg_office,
            website_url = COALESCE(excluded.website_url, companies.website_url),
            careers_url = COALESCE(excluded.careers_url, companies.careers_url),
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
            ad_id, org_nr, headline, description_snippet,
            detected_language, language_confidence,
            county_code, municipality_code, municipality_name,
            occupation_label, number_of_vacancies,
            application_url, source_url,
            published_at, application_deadline_at, removed_at,
            is_active, ingested_at
        ) VALUES (
            :ad_id, :org_nr, :headline, :description_snippet,
            :detected_language, :language_confidence,
            :county_code, :municipality_code, :municipality_name,
            :occupation_label, :number_of_vacancies,
            :application_url, :source_url,
            :published_at, :application_deadline_at, :removed_at,
            :is_active, :ingested_at
        )
        ON CONFLICT(ad_id) DO UPDATE SET
            org_nr = excluded.org_nr,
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
        "SELECT COUNT(*) FROM job_postings WHERE is_active = 1"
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
