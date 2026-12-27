"""SQLite database schema and connection helpers for SpendSaathi."""

from __future__ import annotations

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

SCHEMA_SQL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS creators (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_id TEXT UNIQUE NOT NULL,
    name TEXT NOT NULL,
    handle TEXT NOT NULL,
    niche TEXT NOT NULL,
    language TEXT NOT NULL,
    city_region TEXT NOT NULL,
    subscribers INTEGER NOT NULL,
    estimated_fee_inr INTEGER NOT NULL,
    fee_label TEXT NOT NULL DEFAULT 'estimate',
    is_rising INTEGER NOT NULL DEFAULT 0,
    data_source TEXT NOT NULL DEFAULT 'Demo data',
    audience_fit_tags TEXT NOT NULL,
    sponsor_saturation_ratio REAL NOT NULL DEFAULT 0.0,
    volatility_note TEXT NOT NULL DEFAULT '',
    fetched_at TEXT NOT NULL,
    terms_compliant INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS videos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    video_id TEXT UNIQUE NOT NULL,
    creator_id INTEGER NOT NULL REFERENCES creators(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    published_at TEXT NOT NULL,
    duration_sec INTEGER NOT NULL,
    topic_category TEXT NOT NULL,
    is_sponsored INTEGER NOT NULL DEFAULT 0,
    is_short INTEGER NOT NULL DEFAULT 0,
    views INTEGER NOT NULL,
    likes INTEGER NOT NULL,
    comments INTEGER NOT NULL,
    data_source TEXT NOT NULL DEFAULT 'Demo data'
);

CREATE INDEX IF NOT EXISTS idx_videos_creator_published
    ON videos(creator_id, published_at);

CREATE TABLE IF NOT EXISTS model_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT UNIQUE NOT NULL,
    trained_at TEXT NOT NULL,
    cutoff_date TEXT NOT NULL,
    train_rows INTEGER NOT NULL,
    test_rows INTEGER NOT NULL,
    baseline_name TEXT NOT NULL,
    metrics_json TEXT NOT NULL,
    feature_importances_json TEXT NOT NULL,
    artifact_path TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS creator_predictions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    creator_id INTEGER NOT NULL REFERENCES creators(id) ON DELETE CASCADE,
    predicted_low_views INTEGER NOT NULL,
    predicted_likely_views INTEGER NOT NULL,
    predicted_high_views INTEGER NOT NULL,
    predicted_engagement_rate REAL NOT NULL,
    baseline_median_10_views INTEGER NOT NULL,
    cpv_likely_inr REAL NOT NULL,
    risk_score REAL NOT NULL,
    risk_flags_json TEXT NOT NULL,
    why_factors_json TEXT NOT NULL,
    UNIQUE(run_id, creator_id)
);

CREATE TABLE IF NOT EXISTS plans (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id TEXT UNIQUE NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    goal_text TEXT NOT NULL,
    parsed_goal_json TEXT NOT NULL,
    budget_inr INTEGER NOT NULL,
    reserve_inr INTEGER NOT NULL,
    allocated_spend_inr INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'draft',
    plan_payload_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS plan_revisions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id TEXT NOT NULL REFERENCES plans(plan_id) ON DELETE CASCADE,
    revision_no INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    instruction TEXT NOT NULL,
    diff_json TEXT NOT NULL,
    plan_payload_json TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS plan_messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    plan_id TEXT NOT NULL REFERENCES plans(plan_id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    diff_json TEXT,
    created_at TEXT NOT NULL
);
"""


def get_connection(db_path: Path) -> sqlite3.Connection:
    """Open a SQLite connection with Row factory and foreign keys enabled."""
    db_path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_path), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


@contextmanager
def db_session(db_path: Path) -> Iterator[sqlite3.Connection]:
    """Transactional SQLite connection context manager."""
    conn = get_connection(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Path) -> None:
    """Create all SpendSaathi tables if they do not exist."""
    with db_session(db_path) as conn:
        conn.executescript(SCHEMA_SQL)
