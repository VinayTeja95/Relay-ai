"""SQL lives here. Every value is passed as a parameter, never formatted into a query."""

import json
import sqlite3
from typing import Any
from uuid import uuid4

Row = dict[str, Any]


def new_id() -> str:
    return str(uuid4())


def fetch_one(conn: sqlite3.Connection, sql: str, *params: Any) -> Row | None:
    row = conn.execute(sql, params).fetchone()
    return dict(row) if row else None


def fetch_all(conn: sqlite3.Connection, sql: str, *params: Any) -> list[Row]:
    return [dict(row) for row in conn.execute(sql, params)]


def insert(conn: sqlite3.Connection, table: str, values: Row) -> None:
    """`table` and the column names always come from our own code, not from user input."""
    columns = ", ".join(values)
    marks = ", ".join("?" for _ in values)
    conn.execute(f"INSERT INTO {table} ({columns}) VALUES ({marks})", tuple(values.values()))


def update(conn: sqlite3.Connection, table: str, row_id: str, values: Row) -> None:
    if not values:
        return
    assignments = ", ".join(f"{column} = ?" for column in values)
    conn.execute(f"UPDATE {table} SET {assignments} WHERE id = ?", (*values.values(), row_id))


def log(
    conn: sqlite3.Connection, now: str, entity_type: str, entity_id: str | None, action: str,
    **metadata: Any,
) -> None:
    """Audit event. Metadata holds ids, codes and field names - never message text."""
    insert(conn, "activity", {
        "entity_type": entity_type, "entity_id": entity_id, "action": action,
        "created_at": now, "metadata_json": json.dumps(metadata),
    })


# ---- sources ----

SOURCE_SELECT = """
    SELECT s.*, (SELECT COUNT(*) FROM proposals p
                 WHERE p.source_id = s.id AND p.status = 'pending') AS pending_count
    FROM sources s
"""


def get_source(conn: sqlite3.Connection, source_id: str) -> Row | None:
    return fetch_one(conn, SOURCE_SELECT + " WHERE s.id = ?", source_id)


def get_source_by_fingerprint(conn: sqlite3.Connection, fingerprint: str) -> Row | None:
    return fetch_one(conn, SOURCE_SELECT + " WHERE s.content_fingerprint = ?", fingerprint)


def list_sources(conn: sqlite3.Connection, limit: int, offset: int) -> list[Row]:
    return fetch_all(
        conn, SOURCE_SELECT + " ORDER BY s.source_occurred_at DESC, s.id LIMIT ? OFFSET ?",
        limit, offset,
    )


def latest_run(conn: sqlite3.Connection, source_id: str) -> Row | None:
    return fetch_one(
        conn, "SELECT * FROM analysis_runs WHERE source_id = ? ORDER BY rowid DESC LIMIT 1",
        source_id,
    )


# ---- proposals ----

PROPOSAL_SELECT = """
    SELECT p.*, s.title AS source_title, s.kind AS source_kind,
           s.source_occurred_at, s.source_timezone AS timezone
    FROM proposals p JOIN sources s ON s.id = p.source_id
"""


def get_proposal(conn: sqlite3.Connection, proposal_id: str) -> Row | None:
    return fetch_one(conn, PROPOSAL_SELECT + " WHERE p.id = ?", proposal_id)


def list_proposals(
    conn: sqlite3.Connection, *, status: str | None = None, source_id: str | None = None,
    run_id: str | None = None,
) -> list[Row]:
    return fetch_all(
        conn,
        PROPOSAL_SELECT + """
        WHERE (?1 IS NULL OR p.status = ?1) AND (?2 IS NULL OR p.source_id = ?2)
          AND (?3 IS NULL OR p.run_id = ?3)
        ORDER BY s.source_occurred_at DESC, p.rowid""",
        status, source_id, run_id,
    )


# ---- tasks ----

TASK_SELECT = """
    SELECT t.*, p.source_id, p.evidence_quote, s.title AS source_title
    FROM tasks t JOIN proposals p ON p.id = t.proposal_id JOIN sources s ON s.id = p.source_id
"""


def get_task(conn: sqlite3.Connection, task_id: str) -> Row | None:
    return fetch_one(conn, TASK_SELECT + " WHERE t.id = ?", task_id)


def get_task_for_proposal(conn: sqlite3.Connection, proposal_id: str) -> Row | None:
    return fetch_one(conn, TASK_SELECT + " WHERE t.proposal_id = ?", proposal_id)


def list_tasks(conn: sqlite3.Connection) -> list[Row]:
    return fetch_all(conn, TASK_SELECT + " ORDER BY t.rowid")


# ---- activity ----


def list_activity(conn: sqlite3.Connection, limit: int, offset: int) -> list[Row]:
    return fetch_all(
        conn,
        """
        SELECT a.*, COALESCE(s.title, p.title, t.title) AS title,
               a.action = 'analysis_failed' AND 'failed' = (
                   SELECT r.status FROM analysis_runs r
                   WHERE r.source_id = a.entity_id ORDER BY r.rowid DESC LIMIT 1
               ) AS can_retry
        FROM activity a
        LEFT JOIN sources s ON a.entity_type = 'source' AND s.id = a.entity_id
        LEFT JOIN proposals p ON a.entity_type = 'proposal' AND p.id = a.entity_id
        LEFT JOIN tasks t ON a.entity_type = 'task' AND t.id = a.entity_id
        ORDER BY a.id DESC LIMIT ? OFFSET ?""",
        limit, offset,
    )
