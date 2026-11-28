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
