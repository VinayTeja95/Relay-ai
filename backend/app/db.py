"""SQLite connections, transactions and schema migrations."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

# Each entry runs once, in order. Never edit an entry that has shipped: append a new one.
MIGRATIONS = [
    # 1 - sources, analysis and proposals (Milestone 1)
    """
    CREATE TABLE sources (
        id TEXT PRIMARY KEY,
        kind TEXT NOT NULL CHECK (kind IN ('email', 'message', 'meeting')),
        title TEXT NOT NULL,
        body TEXT NOT NULL,
        source_occurred_at TEXT NOT NULL,
        source_timezone TEXT NOT NULL,
        content_fingerprint TEXT NOT NULL UNIQUE,
        created_at TEXT NOT NULL
    );
    CREATE TABLE analysis_runs (
        id TEXT PRIMARY KEY,
        source_id TEXT NOT NULL REFERENCES sources(id),
        provider TEXT NOT NULL,
        schema_version TEXT NOT NULL,
        status TEXT NOT NULL CHECK (status IN ('running', 'succeeded', 'failed')),
        error_code TEXT,
        rejected_count INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        completed_at TEXT,
        input_tokens INTEGER,
        output_tokens INTEGER
    );
    -- The database itself guarantees one active run per source.
    CREATE UNIQUE INDEX one_active_run ON analysis_runs(source_id) WHERE status = 'running';
    CREATE TABLE proposals (
        id TEXT PRIMARY KEY,
        run_id TEXT NOT NULL REFERENCES analysis_runs(id),
        source_id TEXT NOT NULL REFERENCES sources(id),
        fingerprint TEXT NOT NULL,
        title TEXT NOT NULL,
        action_kind TEXT NOT NULL,
        owner_kind TEXT NOT NULL CHECK (owner_kind IN ('me', 'other', 'unknown')),
        owner_label TEXT,
        due_at TEXT,
        due_date_local TEXT,
        remind_at TEXT,
        clarification TEXT,
        evidence_quote TEXT NOT NULL,
        rationale TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending'
            CHECK (status IN ('pending', 'approved', 'dismissed')),
        created_at TEXT NOT NULL,
        UNIQUE (source_id, fingerprint),
        CHECK (due_at IS NULL OR due_date_local IS NULL)
    );
    CREATE TABLE activity (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        entity_type TEXT NOT NULL,
        entity_id TEXT,
        action TEXT NOT NULL,
        created_at TEXT NOT NULL,
        metadata_json TEXT NOT NULL DEFAULT '{}'
    );
    CREATE TABLE preferences (key TEXT PRIMARY KEY, value TEXT NOT NULL);
    """,
    # 2 - tasks (Milestone 2)
    """
    CREATE TABLE tasks (
        id TEXT PRIMARY KEY,
        -- UNIQUE is the final safeguard: one proposal can never become two tasks.
        proposal_id TEXT NOT NULL UNIQUE REFERENCES proposals(id),
        title TEXT NOT NULL,
        action_kind TEXT NOT NULL,
        owner_kind TEXT NOT NULL CHECK (owner_kind IN ('me', 'other', 'unknown')),
        owner_label TEXT,
        status TEXT NOT NULL CHECK (status IN ('open', 'waiting', 'done')),
        due_at TEXT,
        due_date_local TEXT,
        timezone TEXT NOT NULL,
        remind_at TEXT,
        reminder_ack_at TEXT,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        completed_at TEXT,
        CHECK (due_at IS NULL OR due_date_local IS NULL),
        CHECK ((status = 'done') = (completed_at IS NOT NULL))
    );
    """,
    # 3 - drafts (Milestone 3)
    """
    CREATE TABLE drafts (
        id TEXT PRIMARY KEY,
        task_id TEXT NOT NULL REFERENCES tasks(id),
        subject TEXT NOT NULL,
        body TEXT NOT NULL,
        provider TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    );
    CREATE INDEX drafts_by_task ON drafts(task_id);
    """,
    # 4 - one row per paid model call. Holds no message text, so "erase everything" keeps it
    # and the daily limit cannot be reset by erasing.
    """
    CREATE TABLE ai_calls (
        id TEXT PRIMARY KEY,
        kind TEXT NOT NULL CHECK (kind IN ('extract', 'draft', 'ask')),
        model TEXT NOT NULL,
        status TEXT NOT NULL,
        created_at TEXT NOT NULL,
        input_tokens INTEGER,
        output_tokens INTEGER,
        cost_usd REAL
    );
    """,
]


def connect(path: Path) -> sqlite3.Connection:
    # isolation_level=None: no hidden transactions, we open them explicitly below.
    # check_same_thread=False: FastAPI may open and use a request's connection on
    # different worker threads, but never on two at the same time.
    conn = sqlite3.connect(path, timeout=10, isolation_level=None, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[None]:
    """All or nothing. IMMEDIATE takes the write lock up front, so a check followed
    by a write cannot interleave with another request doing the same."""
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield
    except BaseException:
        conn.execute("ROLLBACK")
        raise
    conn.execute("COMMIT")


def initialize(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = connect(path)
    try:
        version = conn.execute("PRAGMA user_version").fetchone()[0]
        for number, script in enumerate(MIGRATIONS[version:], start=version + 1):
            conn.executescript(f"BEGIN; {script} PRAGMA user_version = {number}; COMMIT;")
        # A run still marked "running" at startup was cut off by a crash or restart.
        conn.execute(
            "UPDATE analysis_runs SET status = 'failed', error_code = 'interrupted' "
            "WHERE status = 'running'"
        )
    finally:
        conn.close()
