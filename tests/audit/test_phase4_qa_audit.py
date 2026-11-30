"""Phase 4 QA Audit Suite: brand centralization, repo hygiene, stratified EN/SV audit, Almega integrity, and API p95."""

from __future__ import annotations

import json
import re
import subprocess
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import REPO_ROOT, get_runtime_settings
from app.core.cache import DiskCache
from app.core.org_nr import normalize_org_nr
from app.db.session import get_connection
from app.enrichment.language import detect_ad_language
from app.main import app


def test_zero_hardcoded_brand_strings_and_zero_mock_data() -> None:
    """Ensure brand name appears ONLY in config/appConfig.json and zero mock arrays exist in frontend."""
    scan_roots = [
        REPO_ROOT / "backend" / "app",
        REPO_ROOT / "frontend" / "src",
        REPO_ROOT / "frontend" / "index.html",
    ]
    hardcoded_hits: list[str] = []
    for root in scan_roots:
        files = [root] if root.is_file() else list(root.rglob("*"))
        for f in files:
            if not f.is_file() or f.suffix not in {".py", ".ts", ".tsx", ".html", ".css"}:
                continue
            text = f.read_text(encoding="utf-8", errors="ignore")
            if "KonsultApp" in text:
                hardcoded_hits.append(str(f.relative_to(REPO_ROOT)))
    assert hardcoded_hits == [], f"Hardcoded brand string found outside config/appConfig.json: {hardcoded_hits}"

    # Verify zero mock fallback arrays in frontend/src
    mock_hits: list[str] = []
    for f in (REPO_ROOT / "frontend" / "src").rglob("*"):
        if not f.is_file() or f.suffix not in {".ts", ".tsx"}:
            continue
        text = f.read_text(encoding="utf-8", errors="ignore")
        if re.search(r"\b(MOCK_COMPANIES|FALLBACK_COMPANIES|mockCompanies)\b", text):
            mock_hits.append(str(f.relative_to(REPO_ROOT)))
    assert mock_hits == [], f"Mock/fallback data arrays found in frontend/src: {mock_hits}"


def test_repo_hygiene_no_tracked_secrets_dbs_or_caches() -> None:
    """Confirm git ls-files tracks zero .env, .db, .venv, data/cache, or node_modules artifacts."""
    proc = subprocess.run(
        ["git", "ls-files"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    tracked = proc.stdout.splitlines()
    forbidden_hits = [
        p
        for p in tracked
        if (
            p == ".env"
            or p.startswith(".env.") and p != ".env.example"
            or p.endswith((".db", ".sqlite", ".sqlite3", ".db-wal", ".db-shm"))
            or p.startswith((".venv/", "data/cache/", "data/local/", "data/raw/", "frontend/node_modules/"))
        )
    ]
    assert forbidden_hits == [], f"Forbidden sensitive/generated files tracked in git: {forbidden_hits}"


def test_stratified_en_sv_language_audit_16_postings() -> None:
    """Verify deterministic language detection across 8 EN and 8 SV postings from distinct firms."""
    rt = get_runtime_settings()
    if not rt.sqlite_db_path.exists():
        pytest.skip("SQLite DB not present")

    conn = get_connection(rt.sqlite_db_path)
    try:
        en_rows = conn.execute(
            """
            SELECT jp.ad_id, jp.org_nr, c.display_name, jp.headline, jp.description_snippet, jp.detected_language
            FROM job_postings jp
            JOIN companies c ON c.org_nr = jp.org_nr
            WHERE c.is_directory_eligible = 1
              AND jp.detected_language = 'en'
              AND length(COALESCE(jp.description_snippet, '')) >= 80
            GROUP BY jp.org_nr
            ORDER BY jp.published_at DESC
            LIMIT 8
            """
        ).fetchall()

        sv_rows = conn.execute(
            """
            SELECT jp.ad_id, jp.org_nr, c.display_name, jp.headline, jp.description_snippet, jp.detected_language
            FROM job_postings jp
            JOIN companies c ON c.org_nr = jp.org_nr
            WHERE c.is_directory_eligible = 1
              AND jp.detected_language = 'sv'
              AND length(COALESCE(jp.description_snippet, '')) >= 80
            GROUP BY jp.org_nr
            ORDER BY jp.published_at DESC
            LIMIT 8
            """
        ).fetchall()
    finally:
        conn.close()

    assert len(en_rows) == 8 and len(sv_rows) == 8
    for row in [*en_rows, *sv_rows]:
        recomputed, conf, _ = detect_ad_language(row["headline"], row["description_snippet"])
        # Re-running on snippet vs full text should agree on clear EN/SV postings
        assert recomputed == row["detected_language"], (
            f"Mismatch on ad {row['ad_id']} ({row['display_name']}): stored={row['detected_language']}, "
            f"recomputed={recomputed} ({conf}), headline={row['headline']!r}"
        )


def test_almega_badges_and_false_positive_integrity() -> None:
    """Every Almega/IF badge in SQLite must match an exact org_nr in cached Almega registries."""
    rt = get_runtime_settings()
    if not rt.sqlite_db_path.exists():
        pytest.skip("SQLite DB not present")

    rc = DiskCache(rt.data_cache_dir, "registries")
    kf_auth = {
        normalize_org_nr(r.get("orgnr"))
        for r in (rc.get("almega_kf_authorized") or [])
        if normalize_org_nr(r.get("orgnr"))
    }
    if_members = {
        normalize_org_nr(r.get("orgnr"))
        for r in (rc.get("almega_if_members") or [])
        if normalize_org_nr(r.get("orgnr"))
    }

    conn = get_connection(rt.sqlite_db_path)
    try:
        rows = conn.execute(
            """
            SELECT org_nr, display_name, employer_type, has_almega_kompetensforetagen, has_innovationsforetagen
            FROM companies
            WHERE is_directory_eligible = 1
            """
        ).fetchall()
    finally:
        conn.close()

    assert len(rows) >= 91
    for r in rows:
        if r["has_almega_kompetensforetagen"]:
            assert r["org_nr"] in kf_auth, f"Unverified KF-Auth badge on {r['org_nr']} ({r['display_name']})"
        if r["has_innovationsforetagen"]:
            assert r["org_nr"] in if_members, f"Unverified IF badge on {r['org_nr']} ({r['display_name']})"

        # Public-sector guard applies across both Consultancies & Staffing and Direct Employers
        assert not re.search(
            r"\b(kommun|västra götalandsregionen|universitet|sjukhus)\b",
            r["display_name"],
            re.IGNORECASE,
        ), f"Public-sector entity leaked: {r['display_name']}"

        # Private OEM direct-employer guard applies strictly to Consultancies & Staffing mode
        if r["employer_type"] == "consultancy":
            assert not re.search(
                r"\b(volvo cars|polestar|ericsson|skf|axis communications|siemens energy)\b",
                r["display_name"],
                re.IGNORECASE,
            ), f"Potential direct employer leaked into consultancy mode: {r['display_name']}"


def test_api_multi_facet_combinations_and_p95_latency() -> None:
    """Verify multi-facet queries, empty state, and p95 < 50ms latency."""
    rt = get_runtime_settings()
    if not rt.sqlite_db_path.exists():
        pytest.skip("SQLite DB not present")

    queries = [
        "/api/v1/meta",
        "/api/v1/companies",
        "/api/v1/companies?model=Konsultbolag&min_en=50",
        "/api/v1/companies?model=Konsultbolag&model=Hybrid&vertical=IT%2FData%2FAI&vertical=Automotive%2FMobility",
        "/api/v1/companies?seniority=Senior%2FInterim&trust=innovationsforetagen",
        "/api/v1/companies?q=Embedded&sort=english_ratio_desc",
        "/api/v1/companies?source=curated_flagship&sort=name_asc",
        "/api/v1/companies?active=true&page=2&page_size=24",
        "/api/v1/companies?q=zzzznonexistentfirm",
        "/api/v1/companies/5564207453",
    ]

    latencies_ms: list[float] = []
    with TestClient(app) as client:
        # Warmup
        client.get("/api/v1/meta")
        for _ in range(2):
            for url in queries:
                t0 = time.perf_counter()
                resp = client.get(url)
                dt_ms = (time.perf_counter() - t0) * 1000.0
                latencies_ms.append(dt_ms)
                assert resp.status_code == 200, f"Failed {url}: {resp.status_code}"

        # Assert zero-match query returns total=0 cleanly
        empty_resp = client.get("/api/v1/companies?q=zzzznonexistentfirm").json()
        assert empty_resp["total"] == 0
        assert empty_resp["items"] == []

        # Assert AND across trust badges + OR within model
        combo = client.get(
            "/api/v1/companies?model=Konsultbolag&model=Hybrid&trust=innovationsforetagen&trust=kollektivavtal&page_size=50"
        ).json()
        for item in combo["items"]:
            assert item["company_model"] in ("Konsultbolag", "Hybrid")
            assert "innovationsforetagen" in item["trust_badges"]
            assert "kollektivavtal" in item["trust_badges"]

    latencies_ms.sort()
    p95 = latencies_ms[int(0.95 * (len(latencies_ms) - 1))]
    assert p95 < 50.0, f"API p95 latency exceeded 50ms budget: {p95:.2f}ms (all={latencies_ms})"
