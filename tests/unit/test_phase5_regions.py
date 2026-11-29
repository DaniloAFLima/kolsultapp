"""Phase 5 multi-region configuration, SQLite deduplication, and API `?region=` tests."""

from __future__ import annotations

import hashlib
from pathlib import Path

from fastapi.testclient import TestClient

from app.config import get_runtime_settings, load_regions_config, resolve_region
from app.db.repository import (
    get_company_detail,
    get_meta_stats,
    query_companies,
    upsert_company,
    upsert_company_region,
    upsert_enrichment,
    upsert_job_postings,
)
from app.db.session import db_session, init_db
from app.main import app


def test_regions_config_loads_all_four_swedish_hubs() -> None:
    cfg = load_regions_config()
    assert cfg.defaultRegionId == "gothenburg"
    assert cfg.allOption.id == "all"
    assert cfg.allOption.displayName == "All 4 Hubs"

    region_map = cfg.region_map()
    assert list(region_map.keys()) == [
        "gothenburg",
        "stockholm",
        "malmo_skane",
        "linkoping_ostergotland",
    ]
    assert region_map["gothenburg"].county.code == "14"
    assert [m.code for m in region_map["gothenburg"].municipalities] == [
        "1480",
        "1481",
        "1402",
        "1401",
        "1482",
        "1384",
    ]
    assert region_map["stockholm"].county.code == "01"
    assert region_map["malmo_skane"].county.code == "12"
    assert region_map["linkoping_ostergotland"].county.code == "05"

    assert resolve_region(None, cfg)[0] == "gothenburg"
    assert resolve_region("all", cfg) == ("all", None)


def _seed_enrichment_and_company(conn, org_nr: str, name: str, model: str = "Konsultbolag") -> None:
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
            "company_model": model,
            "summary_en": f"{name} engineering consultancy.",
            "has_gothenburg_office": True,
        },
    )
    upsert_enrichment(
        conn,
        org_nr,
        is_consulting_or_staffing=True,
        company_model=model,
        classification_confidence=0.95,
        summary_en=f"{name} engineering consultancy.",
        model_rationale_en="Verified consultancy.",
        evidence_quotes=[{"quote": "Client delivery specialists.", "source_url": "https://example.se"}],
        verticals=["IT/Data/AI"],
        seniority_profiles=["Mid-level"],
        extracted_careers_url="https://example.se/careers",
        kollektivavtal_signal=True,
        kollektivavtal_evidence="Kollektivavtal",
        source_urls=["https://example.se"],
        input_content_sha256=hashlib.sha256(org_nr.encode()).hexdigest(),
        prompt_version="v2",
        schema_version="v1",
        llm_model="test-model",
    )


def test_sqlite_multi_region_deduplication_and_aggregation(tmp_path: Path) -> None:
    db_path = tmp_path / "phase5_multi_region.db"
    init_db(db_path)

    national_org = "5564207453"  # Alten Sverige AB (present in GBG + STHLM)
    gbg_only_org = "5567679849"  # Gothenburg-only test row
    sthlm_only_org = "5565878708"  # Stockholm-only test row

    with db_session(db_path) as conn:
        _seed_enrichment_and_company(conn, national_org, "Alten Sverige AB", "Konsultbolag")
        _seed_enrichment_and_company(conn, gbg_only_org, "Gothenburg Firm AB", "Konsultbolag")
        _seed_enrichment_and_company(conn, sthlm_only_org, "Stockholm Broker AB", "Konsultmäklare")

        # National firm in GBG: 2 active, 4 sampled (2 EN / 2 SV -> 50.0%)
        upsert_company_region(
            conn,
            {
                "org_nr": national_org,
                "region_id": "gothenburg",
                "sampled_ads_count": 4,
                "english_ads_count": 2,
                "swedish_ads_count": 2,
                "other_lang_ads_count": 0,
                "english_ratio_pct": 50.0,
                "active_roles_count": 2,
                "roles_posted_30d_count": 3,
                "roles_posted_90d_count": 4,
                "hiring_trend_90d": "steady",
            },
        )
        # National firm in STHLM: 5 active, 10 sampled (8 EN / 2 SV -> 80.0%)
        upsert_company_region(
            conn,
            {
                "org_nr": national_org,
                "region_id": "stockholm",
                "sampled_ads_count": 10,
                "english_ads_count": 8,
                "swedish_ads_count": 2,
                "other_lang_ads_count": 0,
                "english_ratio_pct": 80.0,
                "active_roles_count": 5,
                "roles_posted_30d_count": 8,
                "roles_posted_90d_count": 10,
                "hiring_trend_90d": "surging",
            },
        )
        upsert_company_region(
            conn,
            {
                "org_nr": gbg_only_org,
                "region_id": "gothenburg",
                "sampled_ads_count": 2,
                "english_ads_count": 0,
                "swedish_ads_count": 2,
                "other_lang_ads_count": 0,
                "english_ratio_pct": 0.0,
                "active_roles_count": 1,
                "roles_posted_30d_count": 2,
                "roles_posted_90d_count": 2,
                "hiring_trend_90d": "cooling",
            },
        )
        upsert_company_region(
            conn,
            {
                "org_nr": sthlm_only_org,
                "region_id": "stockholm",
                "sampled_ads_count": 2,
                "english_ads_count": 2,
                "swedish_ads_count": 0,
                "other_lang_ads_count": 0,
                "english_ratio_pct": 100.0,
                "active_roles_count": 3,
                "roles_posted_30d_count": 2,
                "roles_posted_90d_count": 2,
                "hiring_trend_90d": "steady",
            },
        )
        upsert_job_postings(
            conn,
            [
                {
                    "ad_id": "ad-gbg-1",
                    "org_nr": national_org,
                    "region_id": "gothenburg",
                    "headline": "Embedded Engineer GBG",
                    "detected_language": "en",
                    "county_code": "14",
                    "municipality_code": "1480",
                    "municipality_name": "Göteborg",
                    "occupation_label": "Mjukvaruutvecklare",
                    "source_url": "https://arbetsformedlingen.se/platsbanken/annonser/1",
                    "published_at": "2026-11-25T10:00:00Z",
                    "is_active": True,
                },
                {
                    "ad_id": "ad-sthlm-1",
                    "org_nr": national_org,
                    "region_id": "stockholm",
                    "headline": "Cloud Architect Stockholm",
                    "detected_language": "en",
                    "county_code": "01",
                    "municipality_code": "0180",
                    "municipality_name": "Stockholm",
                    "occupation_label": "Mjukvaruutvecklare",
                    "source_url": "https://arbetsformedlingen.se/platsbanken/annonser/2",
                    "published_at": "2026-11-26T10:00:00Z",
                    "is_active": True,
                },
            ],
        )

        # Single-region meta stats
        gbg_meta = get_meta_stats(conn, region="gothenburg")
        assert gbg_meta["totalEligibleCompanies"] == 2
        assert gbg_meta["totalActiveVgrRoles"] == 3
        assert gbg_meta["englishFriendly50PlusCompanies"] == 1

        sthlm_meta = get_meta_stats(conn, region="stockholm")
        assert sthlm_meta["totalEligibleCompanies"] == 2
        assert sthlm_meta["totalActiveVgrRoles"] == 8
        assert sthlm_meta["englishFriendly50PlusCompanies"] == 2

        # "all" deduplicates national_org (3 total companies, 11 total active roles)
        all_meta = get_meta_stats(conn, region="all")
        assert all_meta["totalEligibleCompanies"] == 3
        assert all_meta["totalActiveVgrRoles"] == 11
        assert all_meta["englishFriendly50PlusCompanies"] == 2

        # "all" company query returns national_org ONCE with aggregated stats
        all_list = query_companies(
            conn,
            region="all",
            canonical_models=["Konsultbolag", "Bemanning", "Konsultmäklare", "Hybrid"],
            canonical_verticals=["IT/Data/AI"],
            canonical_seniorities=["Mid-level"],
            canonical_trust_badges=["almega_kompetensforetagen", "innovationsforetagen", "kollektivavtal"],
        )
        assert all_list["total"] == 3
        by_org = {i["org_nr"]: i for i in all_list["items"]}
        assert by_org[national_org]["active_gbg_roles_count"] == 7
        assert by_org[national_org]["roles_posted_90d_count"] == 14
        assert by_org[national_org]["english_ratio_pct"] == 71.4  # 10 / 14
        assert by_org[national_org]["active_regions"] == ["gothenburg", "stockholm"]

        # Region-scoped drawer postings
        detail_sthlm = get_company_detail(conn, national_org, region="stockholm")
        assert detail_sthlm is not None
        assert [p["ad_id"] for p in detail_sthlm["active_postings"]] == ["ad-sthlm-1"]
        assert detail_sthlm["municipality_breakdown"] == [{"label": "Stockholm", "count": 1}]

        detail_all = get_company_detail(conn, national_org, region="all")
        assert detail_all is not None
        assert {p["ad_id"] for p in detail_all["active_postings"]} == {"ad-gbg-1", "ad-sthlm-1"}


def test_api_v1_region_query_parameter() -> None:
    db_path = get_runtime_settings().sqlite_db_path
    if not db_path.exists():
        import pytest
        pytest.skip("SQLite dataset not present")

    with TestClient(app) as client:
        default_meta = client.get("/api/v1/meta").json()
        assert default_meta["scope"]["regionId"] == "gothenburg"
        assert default_meta["scope"]["regionDisplayName"] == "Greater Gothenburg"
        assert [r["id"] for r in default_meta["scope"]["availableRegions"]] == [
            "gothenburg",
            "stockholm",
            "malmo_skane",
            "linkoping_ostergotland",
            "all",
        ]

        sthlm_meta = client.get("/api/v1/meta?region=stockholm").json()
        assert sthlm_meta["scope"]["regionId"] == "stockholm"
        assert sthlm_meta["scope"]["regionDisplayName"] == "Stockholm"
        assert sthlm_meta["scope"]["linkedInLabel"] == "Stockholm"
        assert sthlm_meta["datasetStats"]["totalEligibleCompanies"] > 0
        assert sthlm_meta["datasetStats"]["totalActiveVgrRoles"] > 0

        skane_meta = client.get("/api/v1/meta?region=malmo_skane").json()
        assert skane_meta["datasetStats"]["totalEligibleCompanies"] > 0
        assert skane_meta["datasetStats"]["totalActiveVgrRoles"] > 0

        ost_meta = client.get("/api/v1/meta?region=linkoping_ostergotland").json()
        assert ost_meta["datasetStats"]["totalEligibleCompanies"] > 0
        assert ost_meta["datasetStats"]["totalActiveVgrRoles"] > 0

        all_meta = client.get("/api/v1/meta?region=all").json()
        assert all_meta["scope"]["regionId"] == "all"
        assert all_meta["scope"]["regionDisplayName"] == "All 4 Hubs"
        assert all_meta["datasetStats"]["totalEligibleCompanies"] > default_meta["datasetStats"]["totalEligibleCompanies"]

        # Verify zero duplicate org_nrs across /api/v1/companies?region=all
        page1 = client.get("/api/v1/companies?region=all&page=1&page_size=100").json()
        page2 = client.get("/api/v1/companies?region=all&page=2&page_size=100").json()
        all_orgs = [item["org_nr"] for item in [*page1["items"], *page2["items"]]]
        assert len(all_orgs) == len(set(all_orgs)) == all_meta["datasetStats"]["totalEligibleCompanies"]

        assert client.get("/api/v1/companies?region=invalid_hub").status_code == 422
