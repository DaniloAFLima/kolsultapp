"""Phase 2 QA SQLite dataset audit verifying all Gate 2 Definition of Done invariants."""

from __future__ import annotations

import re

import pytest

from app.config import get_runtime_settings
from app.core.org_nr import luhn_check
from app.db.session import get_connection
from app.etl.eligibility import PUBLIC_SECTOR_PREFIXES

ORG_NR_RE = re.compile(r"^[0-9]{10}$")


@pytest.fixture(scope="module")
def db_conn():
    db_path = get_runtime_settings().sqlite_db_path
    if not db_path.exists():
        pytest.skip(f"SQLite dataset not yet populated at {db_path}")
    conn = get_connection(db_path)
    yield conn
    conn.close()


def test_sqlite_pragmas_wal_and_fk(db_conn) -> None:
    journal = db_conn.execute("PRAGMA journal_mode;").fetchone()[0]
    fk = db_conn.execute("PRAGMA foreign_keys;").fetchone()[0]
    assert str(journal).lower() == "wal"
    assert int(fk) == 1


def test_eligible_company_batch_size_30_to_110(db_conn) -> None:
    eligible_count = db_conn.execute(
        "SELECT COUNT(*) FROM companies WHERE is_directory_eligible = 1 AND employer_type = 'consultancy'"
    ).fetchone()[0]
    gbg_count = db_conn.execute(
        """
        SELECT COUNT(*)
        FROM companies c
        JOIN company_regions cr ON cr.org_nr = c.org_nr
        WHERE c.is_directory_eligible = 1
          AND c.employer_type = 'consultancy'
          AND cr.region_id = 'gothenburg'
        """
    ).fetchone()[0]
    assert 30 <= gbg_count <= 110, f"Expected 30-110 Gothenburg eligible firms, got {gbg_count}"
    assert eligible_count >= gbg_count >= 90, f"Unexpected multi-hub count: {eligible_count}"


def test_100_percent_canonical_10_digit_luhn_org_nr(db_conn) -> None:
    for table in ("companies", "job_postings", "enrichments", "company_verticals", "company_seniorities"):
        rows = db_conn.execute(f"SELECT DISTINCT org_nr FROM {table}").fetchall()
        for (org_nr,) in rows:
            assert ORG_NR_RE.fullmatch(org_nr), f"Non-10-digit org_nr in {table}: {org_nr!r}"
            assert int(org_nr[2]) >= 2, f"Non-legal-entity org_nr in {table}: {org_nr!r}"
            assert luhn_check(org_nr), f"Failed Luhn check in {table}: {org_nr!r}"


def test_zero_public_sector_or_solo_abs_in_eligible(db_conn) -> None:
    rows = db_conn.execute(
        """
        SELECT org_nr, legal_name, active_gbg_roles_count, roles_posted_90d_count,
               discovery_source, hiring_signal_mode
        FROM companies
        WHERE is_directory_eligible = 1
        """
    ).fetchall()
    for row in rows:
        assert not row["org_nr"].startswith(PUBLIC_SECTOR_PREFIXES), (
            f"Public sector leaked into eligible directory: {row['org_nr']} ({row['legal_name']})"
        )
        if row["discovery_source"] == "platsbanken":
            assert max(row["active_gbg_roles_count"], row["roles_posted_90d_count"]) >= 1, (
                f"Zero-ad solo AB leaked into eligible directory: {row['org_nr']} ({row['legal_name']})"
            )
        else:
            assert row["hiring_signal_mode"] in ("platsbanken_tracked", "career_site_only", "broker_portal")


def test_language_rollup_and_almega_trust_integrity(db_conn) -> None:
    rows = db_conn.execute(
        """
        SELECT org_nr, sampled_ads_count, english_ads_count, swedish_ads_count,
               other_lang_ads_count, english_ratio_pct
        FROM companies
        WHERE is_directory_eligible = 1
        """
    ).fetchall()
    for row in rows:
        total = row["english_ads_count"] + row["swedish_ads_count"] + row["other_lang_ads_count"]
        assert total == row["sampled_ads_count"]
        if row["sampled_ads_count"] == 0:
            assert row["english_ratio_pct"] is None
        else:
            assert row["english_ratio_pct"] is not None
            assert 0.0 <= row["english_ratio_pct"] <= 100.0

    trust_count = db_conn.execute(
        """
        SELECT COUNT(*) FROM companies
        WHERE is_directory_eligible = 1
          AND (has_almega_kompetensforetagen = 1 OR has_innovationsforetagen = 1)
        """
    ).fetchone()[0]
    assert trust_count >= 10, f"Expected >= 10 Almega/Innovationsföretagen verified firms, got {trust_count}"


def test_enrichment_provenance_completeness(db_conn) -> None:
    missing_enrichment = db_conn.execute(
        """
        SELECT COUNT(*)
        FROM companies c
        LEFT JOIN enrichments e ON c.org_nr = e.org_nr
        WHERE c.is_directory_eligible = 1 AND e.org_nr IS NULL
        """
    ).fetchone()[0]
    assert missing_enrichment == 0

    bad_sha = db_conn.execute(
        "SELECT COUNT(*) FROM enrichments WHERE length(input_content_sha256) != 64"
    ).fetchone()[0]
    assert bad_sha == 0
