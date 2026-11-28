"""FastAPI v1 contract tests against the populated Phase 2 SQLite dataset."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import get_app_config, get_runtime_settings
from app.main import app


@pytest.fixture(scope="module")
def api_client():
    db_path = get_runtime_settings().sqlite_db_path
    if not db_path.exists():
        pytest.skip(f"SQLite dataset not present at {db_path}")
    with TestClient(app) as client:
        yield client


def test_meta_endpoint_matches_app_config_and_stats(api_client: TestClient) -> None:
    cfg = get_app_config()
    resp = api_client.get("/api/v1/meta")
    assert resp.status_code == 200
    data = resp.json()

    assert data["brand"]["name"] == cfg.brand.name
    assert data["scope"]["regionDisplayName"] == "Greater Gothenburg"
    assert data["datasetStats"]["totalEligibleCompanies"] == 91
    assert data["datasetStats"]["activelyHiringCompanies"] > 0
    assert data["datasetStats"]["totalActiveVgrRoles"] > 0
    assert data["datasetStats"]["englishFriendly50PlusCompanies"] >= 15


def test_companies_list_curated_brokers_and_aleido_cgi_verticals(api_client: TestClient) -> None:
    # 1. Default listing
    resp = api_client.get("/api/v1/companies?page_size=24")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 91
    assert len(body["items"]) == 24

    # 2. Konsultmäklare filter returns all 4 verified brokers
    brokers = api_client.get("/api/v1/companies?model=Konsultm%C3%A4klare&page_size=50").json()
    assert brokers["total"] == 4
    broker_orgs = {item["org_nr"] for item in brokers["items"]}
    assert {"5565878708", "5562221068", "5567632228"} <= broker_orgs
    # Disjunctive models facet still counts other models when Konsultmäklare is selected
    model_facet_map = {f["value"]: f["count"] for f in brokers["facets"]["models"]}
    assert model_facet_map["Konsultbolag"] == 50
    assert model_facet_map["Bemanning"] == 23

    # 3. IT/Data/AI vertical includes both Aleido Sweden AB and CGI Sverige AB
    it_resp = api_client.get("/api/v1/companies?vertical=IT%2FData%2FAI&page_size=100").json()
    it_orgs = {item["org_nr"] for item in it_resp["items"]}
    assert "5562410638" in it_orgs  # Aleido Sweden AB
    assert "5563372191" in it_orgs  # CGI Sverige AB

    # 4. min_en=50 excludes zero-sample curated firms (honest ratio filter)
    en_resp = api_client.get("/api/v1/companies?min_en=50&page_size=100").json()
    assert en_resp["total"] > 0
    for item in en_resp["items"]:
        assert item["en_sample_size"] > 0
        assert item["english_ratio_pct"] is not None
        assert item["english_ratio_pct"] >= 50.0

    # 5. Sort by english_ratio_desc puts NULL ratios last
    sorted_en = api_client.get("/api/v1/companies?sort=english_ratio_desc&page_size=100").json()
    seen_null = False
    for item in sorted_en["items"]:
        if item["english_ratio_pct"] is None:
            seen_null = True
        else:
            assert not seen_null, "Non-null english_ratio_pct appeared after NULL ratio"


    # 6. Curated flagship source filter + domain/logo fields
    curated = api_client.get("/api/v1/companies?source=curated_flagship&page_size=50").json()
    assert curated["total"] == 12
    for item in curated["items"]:
        assert item["discovery_source"] == "curated_flagship"
        assert item["website_domain"] is not None

    # 7. Shortlist org_nr list filter
    shortlisted = api_client.get(
        "/api/v1/companies?org_nr=5567679849&org_nr=5565878708"
    ).json()
    assert shortlisted["total"] == 2
    assert {i["org_nr"] for i in shortlisted["items"]} == {"5567679849", "5565878708"}


def test_company_detail_validation_and_provenance(api_client: TestClient) -> None:
    # Valid curated broker (Ework Group AB)
    resp = api_client.get("/api/v1/companies/5565878708")
    assert resp.status_code == 200
    detail = resp.json()
    assert detail["org_nr"] == "5565878708"
    assert detail["discovery_source"] == "curated_flagship"
    assert detail["hiring_signal_mode"] == "broker_portal"
    assert detail["careers_url"] == "https://www.eworkgroup.com/sv/hitta-uppdrag"
    assert detail["website_domain"] == "eworkgroup.com"
    assert detail["has_website_evidence"] is True
    assert detail["english_ratio_pct"] is None
    assert detail["en_sample_size"] == 0

    # Valid Platsbanken-tracked consultancy (Alten Sverige Aktiebolag)
    alten = api_client.get("/api/v1/companies/5564207453").json()
    assert alten["hiring_signal_mode"] == "platsbanken_tracked"
    assert len(alten["active_postings"]) > 0
    assert len(alten["municipality_breakdown"]) > 0
    assert len(alten["top_role_areas"]) > 0
    assert alten["has_website_evidence"] is True
    # Role areas must be translated into English (no raw Swedish Mjukvaruutvecklare)
    role_labels = [r["label"] for r in alten["top_role_areas"]]
    assert "Mjukvaruutvecklare" not in role_labels
    assert any("Software" in lbl or "Engineer" in lbl or "Developer" in lbl for lbl in role_labels)
    # Postings must place EN ads before SV ads
    langs = [p["detected_language"] for p in alten["active_postings"]]
    seen_sv = False
    for lg in langs:
        if lg == "sv":
            seen_sv = True
        elif lg == "en":
            assert not seen_sv, "EN posting appeared after SV posting"
    # Evidence quotes include deterministic language tag
    for eq in alten["evidence_quotes"]:
        assert eq["language"] in ("en", "sv", "other")

    # Invalid org_nr format -> 422
    assert api_client.get("/api/v1/companies/556420-7453").status_code == 422
    assert api_client.get("/api/v1/companies/abc").status_code == 422

    # Unknown valid-format org_nr -> 404
    assert api_client.get("/api/v1/companies/5560000001").status_code == 404
