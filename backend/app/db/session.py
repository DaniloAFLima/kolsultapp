"""SQLite session and schema initialization with WAL mode and FK enforcement."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.config import get_runtime_settings

SCHEMA_SQL_PATH = Path(__file__).resolve().parent / "schema.sql"


def get_connection(db_path: Path | None = None) -> sqlite3.Connection:
    """Open a SQLite connection configured for WAL mode, foreign keys, and dict-like rows."""
    target = db_path or get_runtime_settings().sqlite_db_path
    target.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(target), timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    return conn


def init_db(db_path: Path | None = None) -> Path:
    """Apply `schema.sql` idempotently (plus safe additive column migrations) and return the DB path."""
    target = db_path or get_runtime_settings().sqlite_db_path
    schema_sql = SCHEMA_SQL_PATH.read_text(encoding="utf-8")
    conn = get_connection(target)
    try:
        conn.executescript(schema_sql)
        # Safe additive migrations for existing local SQLite databases
        existing_cols = {
            row[1] for row in conn.execute("PRAGMA table_info(companies);").fetchall()
        }
        if "discovery_source" not in existing_cols:
            conn.execute(
                "ALTER TABLE companies ADD COLUMN discovery_source TEXT NOT NULL DEFAULT 'platsbanken' "
                "CHECK (discovery_source IN ('platsbanken', 'curated_flagship'));"
            )
        if "hiring_signal_mode" not in existing_cols:
            conn.execute(
                "ALTER TABLE companies ADD COLUMN hiring_signal_mode TEXT NOT NULL DEFAULT 'platsbanken_tracked' "
                "CHECK (hiring_signal_mode IN ('platsbanken_tracked', 'career_site_only', 'broker_portal'));"
            )
        if "logo_url" not in existing_cols:
            conn.execute("ALTER TABLE companies ADD COLUMN logo_url TEXT;")
        if "employer_type" not in existing_cols:
            conn.execute(
                "ALTER TABLE companies ADD COLUMN employer_type TEXT NOT NULL DEFAULT 'consultancy' "
                "CHECK (employer_type IN ('consultancy', 'direct_employer'));"
            )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_companies_dir_employer_type "
            "ON companies (is_directory_eligible, employer_type, active_vgr_roles_count DESC);"
        )

        posting_cols = {
            row[1] for row in conn.execute("PRAGMA table_info(job_postings);").fetchall()
        }
        if "region_id" not in posting_cols:
            conn.execute(
                "ALTER TABLE job_postings ADD COLUMN region_id TEXT NOT NULL DEFAULT 'gothenburg';"
            )
        if "application_url" not in posting_cols:
            conn.execute("ALTER TABLE job_postings ADD COLUMN application_url TEXT;")
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_job_postings_region_org "
            "ON job_postings (region_id, org_nr, is_active, published_at DESC);"
        )

        cr_count = conn.execute("SELECT COUNT(*) FROM company_regions").fetchone()[0]
        if cr_count == 0:
            conn.execute(
                """
                INSERT OR IGNORE INTO company_regions (
                    org_nr, region_id, is_curated_in_region,
                    sampled_ads_count, english_ads_count, swedish_ads_count,
                    other_lang_ads_count, english_ratio_pct,
                    active_roles_count, roles_posted_30d_count, roles_posted_90d_count,
                    hiring_trend_90d, updated_at
                )
                SELECT
                    org_nr,
                    'gothenburg',
                    CASE WHEN discovery_source = 'curated_flagship' THEN 1 ELSE 0 END,
                    sampled_ads_count,
                    english_ads_count,
                    swedish_ads_count,
                    other_lang_ads_count,
                    english_ratio_pct,
                    active_vgr_roles_count,
                    roles_posted_30d_count,
                    roles_posted_90d_count,
                    hiring_trend_90d,
                    updated_at
                FROM companies
                WHERE is_directory_eligible = 1
                """
            )

        conn.execute("PRAGMA journal_mode = WAL;")
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.commit()
    finally:
        conn.close()
    return target


@contextmanager
def db_session(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    """Transactional context manager over a SQLite connection."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
