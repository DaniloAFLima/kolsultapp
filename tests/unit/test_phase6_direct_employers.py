"""Phase 6 unit & API tests: English labels, strict public-sector exclusion, and `?mode=` switching."""

from __future__ import annotations

import hashlib
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import get_runtime_settings, load_app_config
from app.db.repository import (
    deactivate_stale_postings,
    get_company_detail,
    get_meta_stats,
    query_companies,
    upsert_company,
    upsert_company_region,
    upsert_enrichment,
    upsert_job_postings,
)
from app.db.session import db_session, init_db
from app.etl.eligibility import (
    evaluate_direct_employer_candidate,
    is_public_sector_employer,
)
from app.etl.jobtech import extract_valid_application_url
from app.main import app


def test_app_config_uses_english_firm_type_labels() -> None:
    cfg = load_app_config()
    by_id = {m.id: m for m in cfg.taxonomy.companyModels}
    assert by_id["Konsultbolag"].labelEn == "Consulting Firm"
    assert by_id["Bemanning"].labelEn == "Staffing & Recruiting"
    assert by_id["Konsultmäklare"].labelEn == "Consultant Broker"
    assert by_id["Hybrid"].labelEn == "Consulting & Staffing"
    for m in cfg.taxonomy.companyModels:
        assert m.shortLabel == m.labelEn


def test_public_sector_strict_exclusion_and_private_direct_employer_scoring() -> None:
    # 1. Public-sector org_nr prefixes (202, 212, 222, 232, 252, 262)
    assert is_public_sector_employer("2021004789", "Skatteverket")[0] is True
    assert is_public_sector_employer("2120001355", "Göteborgs Stad")[0] is True
    assert is_public_sector_employer("2321000131", "Västra Götalandsregionen")[0] is True

    # 2. Public-sector names even without 202/212/232 prefix (e.g. municipally owned ABs / universities)
    for name in (
        "Chalmers tekniska högskola AB",
        "Göteborg Energi AB",
        "Västtrafik AB",
        "Karolinska Universitetssjukhuset",
        "Linköpings universitet",
        "Trafikverket",
        "Svenska kyrkan Malmö pastorat",
    ):
        is_pub, _ = is_public_sector_employer("5561234567", name)
        assert is_pub is True, f"Expected public sector exclusion for {name!r}"

    tech_ads = [
        {
            "headline": "Senior Embedded Software Engineer",
            "occupation_field": {"label": "Data/IT"},
            "description": {"text": "Join our internal automotive R&D platform engineering team."},
        },
        {
            "headline": "Backend Python Developer",
            "occupation_field": {"label": "Data/IT"},
            "description": {"text": "Build scalable cloud services for our core vehicle telemetry product."},
        },
        {
            "headline": "System Architect",
            "occupation_field": {"label": "Yrken med teknisk inriktning"},
            "description": {"text": "Work in our Gothenburg engineering HQ."},
        },
    ]

    # Public sector rejected by direct employer evaluator
    pub_eval = evaluate_direct_employer_candidate(
        "5560000001", "Göteborg Energi AB", tech_ads, live_ads_count=5
    )
    assert pub_eval.is_candidate is False

    # Consultancy/staffing rejected by direct employer evaluator
    bem_eval = evaluate_direct_employer_candidate(
        "5593750358", "Scania Bemanning AB", tech_ads, live_ads_count=5
    )
    assert bem_eval.is_candidate is False

    # Private OEM with 0 live ads rejected at default min_live_ads=1
    zero_eval = evaluate_direct_employer_candidate(
        "5562536143", "Axis Communications Aktiebolag", tech_ads, live_ads_count=0
    )
    assert zero_eval.is_candidate is False

    # Private OEM with 1 live ad accepted at default min_live_ads=1
    one_eval = evaluate_direct_employer_candidate(
        "5562536143", "Axis Communications Aktiebolag", tech_ads, live_ads_count=1
    )
    assert one_eval.is_candidate is True

    # Private OEM below explicit min_live_ads=3 rejected
    low_eval = evaluate_direct_employer_candidate(
        "5562536143", "Axis Communications Aktiebolag", tech_ads, live_ads_count=2, min_live_ads=3
    )
    assert low_eval.is_candidate is False

    # Private high-signal OEM accepted with positive persona score
    ok_eval = evaluate_direct_employer_candidate(
        "5562536143", "Axis Communications Aktiebolag", tech_ads, live_ads_count=10
    )
    assert ok_eval.is_candidate is True
    assert ok_eval.persona_score > 0

    # Municipal/state entities, recruiting/consulting firms, and non-target sectors rejected from Direct Employers
    for blocked_name in (
        "Tillväxt Botkyrka AB",
        "Vattenfall AB",
        "Samhall Aktiebolag",
        "Nexer Recruit AB",
        "Jobway AB",
        "Castra Group AB",
        "Allakando AB",
        "AcadeMedia Support AB",
        "Capio Sverige AB",
        "Nordic Netmedia & sales AB",
        "Intensogruppen AB",
    ):
        blocked_eval = evaluate_direct_employer_candidate(
            "5561234567", blocked_name, tech_ads, live_ads_count=10
        )
        assert blocked_eval.is_candidate is False, f"Expected direct exclusion for {blocked_name!r}"

    # Ensure 'RaySearch Laboratories' is NOT falsely caught by 'professional search'
    ray_eval = evaluate_direct_employer_candidate(
        "5563226157", "RaySearch Laboratories AB (publ)", tech_ads, live_ads_count=10
    )
    assert ray_eval.is_candidate is True


def test_sqlite_mode_isolation_between_consultancies_and_direct_employers(tmp_path: Path) -> None:
    db_path = tmp_path / "phase6_modes.db"
    init_db(db_path)

    consult_org = "5564207453"
    direct_org = "5562536143"

    with db_session(db_path) as conn:
        for org_nr, name, emp_type, model in (
            (consult_org, "Alten Sverige Aktiebolag", "consultancy", "Konsultbolag"),
            (direct_org, "Axis Communications Aktiebolag", "direct_employer", None),
        ):
            upsert_company(
                conn,
                {
                    "org_nr": org_nr,
                    "legal_name": name,
                    "display_name": name,
                    "is_directory_eligible": True,
                    "eligibility_status": "eligible",
                    "discovery_source": "platsbanken",
                    "hiring_signal_mode": "platsbanken_tracked",
                    "employer_type": emp_type,
                    "company_model": model,
                    "summary_en": f"{name} summary.",
                },
            )
            upsert_enrichment(
                conn,
                org_nr,
                is_consulting_or_staffing=(emp_type == "consultancy"),
                company_model=model,
                classification_confidence=0.9 if model else 0.0,
                summary_en=f"{name} summary.",
                model_rationale_en="Verified.",
                evidence_quotes=[{"quote": "Hiring engineers.", "source_url": "https://example.se"}]
                if model
                else [],
                verticals=["IT/Data/AI"],
                seniority_profiles=["Mid-level"],
                extracted_careers_url="https://example.se/careers",
                kollektivavtal_signal=None,
                kollektivavtal_evidence=None,
                source_urls=["https://example.se"],
                input_content_sha256=hashlib.sha256(org_nr.encode()).hexdigest(),
                prompt_version="v2",
                schema_version="v1",
                llm_model="test",
            )
            upsert_company_region(
                conn,
                {
                    "org_nr": org_nr,
                    "region_id": "malmo_skane",
                    "sampled_ads_count": 4,
                    "english_ads_count": 3,
                    "swedish_ads_count": 1,
                    "other_lang_ads_count": 0,
                    "english_ratio_pct": 75.0,
                    "active_roles_count": 5,
                    "roles_posted_30d_count": 5,
                    "roles_posted_90d_count": 6,
                    "hiring_trend_90d": "steady",
                },
            )

        c_meta = get_meta_stats(conn, region="malmo_skane", mode="consultancies")
        assert c_meta["totalEligibleCompanies"] == 1
        assert c_meta["consultancyCount"] == 1
        assert c_meta["directEmployerCount"] == 1

        d_meta = get_meta_stats(conn, region="malmo_skane", mode="direct")
        assert d_meta["totalEligibleCompanies"] == 1
        assert d_meta["consultancyCount"] == 1
        assert d_meta["directEmployerCount"] == 1

        c_list = query_companies(
            conn,
            region="malmo_skane",
            mode="consultancies",
            canonical_models=["Konsultbolag", "Bemanning", "Konsultmäklare", "Hybrid"],
            canonical_verticals=["IT/Data/AI"],
            canonical_seniorities=["Mid-level"],
            canonical_trust_badges=["almega_kompetensforetagen", "innovationsforetagen", "kollektivavtal"],
        )
        assert [i["org_nr"] for i in c_list["items"]] == [consult_org]

        d_list = query_companies(
            conn,
            region="malmo_skane",
            mode="direct",
            canonical_models=["Konsultbolag", "Bemanning", "Konsultmäklare", "Hybrid"],
            canonical_verticals=["IT/Data/AI"],
            canonical_seniorities=["Mid-level"],
            canonical_trust_badges=["almega_kompetensforetagen", "innovationsforetagen", "kollektivavtal"],
        )
        assert [i["org_nr"] for i in d_list["items"]] == [direct_org]
        assert d_list["items"][0]["employer_type"] == "direct_employer"


def test_api_v1_mode_query_parameter() -> None:
    db_path = get_runtime_settings().sqlite_db_path
    if not db_path.exists():
        import pytest
        pytest.skip("SQLite dataset not present")

    with TestClient(app) as client:
        c_meta = client.get("/api/v1/meta?region=gothenburg&mode=consultancies").json()
        assert c_meta["datasetStats"]["consultancyCount"] == 91
        assert c_meta["datasetStats"]["directEmployerCount"] >= 0

        d_resp = client.get("/api/v1/companies?region=gothenburg&mode=direct")
        assert d_resp.status_code == 200
        for item in d_resp.json()["items"]:
            assert item["employer_type"] == "direct_employer"

        assert client.get("/api/v1/companies?mode=unknown").status_code == 422


def test_extract_valid_application_url_validation() -> None:
    assert (
        extract_valid_application_url(
            {"application_details": {"url": "  https://careers.saabgroup.com/job/123  "}}
        )
        == "https://careers.saabgroup.com/job/123"
    )
    assert (
        extract_valid_application_url({"application_details": {"url": "http://jobs.example.se/apply"}})
        == "http://jobs.example.se/apply"
    )
    assert extract_valid_application_url({"application_details": {"url": "www.jappa.jobs"}}) is None
    assert extract_valid_application_url({"application_details": {"url": "mailto:jobs@example.se"}}) is None
    assert extract_valid_application_url({"application_details": {"url": "   "}}) is None
    assert extract_valid_application_url({}) is None


def test_posting_freshness_guard_and_deactivate_stale_postings(tmp_path: Path) -> None:
    import datetime as dt

    db_path = tmp_path / "freshness.db"
    init_db(db_path)

    org_nr = "5564207453"
    today = dt.datetime.now(dt.timezone.utc).date()
    yesterday = (today - dt.timedelta(days=1)).isoformat()
    next_week = (today + dt.timedelta(days=7)).isoformat()

    with db_session(db_path) as conn:
        upsert_company(
            conn,
            {
                "org_nr": org_nr,
                "legal_name": "Alten Sverige Aktiebolag",
                "display_name": "Alten Sverige Aktiebolag",
                "is_directory_eligible": True,
                "eligibility_status": "eligible",
                "employer_type": "consultancy",
                "company_model": "Konsultbolag",
                "summary_en": "Engineering consultancy.",
            },
        )
        upsert_company_region(
            conn,
            {
                "org_nr": org_nr,
                "region_id": "gothenburg",
                "sampled_ads_count": 3,
                "english_ads_count": 3,
                "swedish_ads_count": 0,
                "other_lang_ads_count": 0,
                "english_ratio_pct": 100.0,
                "active_roles_count": 2,
                "roles_posted_30d_count": 3,
                "roles_posted_90d_count": 3,
                "hiring_trend_90d": "steady",
            },
        )
        upsert_job_postings(
            conn,
            [
                {
                    "ad_id": "fresh-live-future",
                    "org_nr": org_nr,
                    "region_id": "gothenburg",
                    "headline": "Fresh Future Deadline Engineer",
                    "detected_language": "en",
                    "county_code": "14",
                    "application_url": "https://careers.alten.se/jobs/1",
                    "source_url": "https://arbetsformedlingen.se/platsbanken/annonser/1",
                    "published_at": f"{today.isoformat()}T10:00:00Z",
                    "application_deadline_at": f"{next_week}T23:59:59Z",
                    "is_active": True,
                },
                {
                    "ad_id": "fresh-live-open",
                    "org_nr": org_nr,
                    "region_id": "gothenburg",
                    "headline": "Fresh Open Deadline Engineer",
                    "detected_language": "en",
                    "county_code": "14",
                    "application_url": None,
                    "source_url": "https://arbetsformedlingen.se/platsbanken/annonser/2",
                    "published_at": f"{today.isoformat()}T09:00:00Z",
                    "application_deadline_at": None,
                    "is_active": True,
                },
                {
                    "ad_id": "expired-but-flagged-active",
                    "org_nr": org_nr,
                    "region_id": "gothenburg",
                    "headline": "Expired Deadline Role",
                    "detected_language": "en",
                    "county_code": "14",
                    "application_url": "www.invalid-no-scheme.se",
                    "source_url": "https://arbetsformedlingen.se/platsbanken/annonser/3",
                    "published_at": f"{today.isoformat()}T08:00:00Z",
                    "application_deadline_at": f"{yesterday}T23:59:59Z",
                    "is_active": True,
                },
            ],
        )

        # Freshness guard hides expired is_active=1 posting even before deactivate_stale_postings runs
        detail_before = get_company_detail(conn, org_nr, region="gothenburg")
        assert detail_before is not None
        returned_ids = [p["ad_id"] for p in detail_before["active_postings"]]
        assert set(returned_ids) == {"fresh-live-future", "fresh-live-open"}

        # Missing from live feed -> marked inactive when mark_missing_inactive=True
        changed = deactivate_stale_postings(
            conn,
            "gothenburg",
            ["fresh-live-future"],
            employer_type="consultancy",
            mark_missing_inactive=True,
        )
        assert changed == 2
        row_open = conn.execute(
            "SELECT is_active FROM job_postings WHERE ad_id = 'fresh-live-open'"
        ).fetchone()
        row_future = conn.execute(
            "SELECT is_active FROM job_postings WHERE ad_id = 'fresh-live-future'"
        ).fetchone()
        assert int(row_open["is_active"]) == 0
        assert int(row_future["is_active"]) == 1
