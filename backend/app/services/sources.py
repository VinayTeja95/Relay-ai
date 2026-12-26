"""Saving and reading source messages."""

import hashlib

from .. import repositories as repo
from ..db import transaction
from ..errors import NotFound
from ..schemas import AnalysisRun, Proposal, Source, SourceCreate, SourceDetail
from ..timeutil import to_iso, to_local_input, to_utc
from ..workspace import Workspace
from .extraction_errors import ERROR_MESSAGES


def source_fingerprint(kind: str, occurred_at: str, body: str) -> str:
    """Same kind + time + text = same source. Only line endings and outer space are ignored."""
    normalized = body.replace("\r\n", "\n").replace("\r", "\n").strip()
    return hashlib.sha256("\x1f".join([kind, occurred_at, normalized]).encode()).hexdigest()


def present_run(row: repo.Row) -> AnalysisRun:
    code = row["error_code"]
    message = ERROR_MESSAGES.get(code, "The analysis failed.") if code else None
    return AnalysisRun(**row, error_message=message)


def present_proposal(row: repo.Row) -> Proposal:
    return Proposal(
        **row,
        due_at_local=to_local_input(row["due_at"], row["timezone"]),
        remind_at_local=to_local_input(row["remind_at"], row["timezone"]),
    )


def present_source(ws: Workspace, row: repo.Row) -> Source:
    run = repo.latest_run(ws.conn, row["id"])
    return Source(**row, latest_run=present_run(run) if run else None)


def create_source(ws: Workspace, data: SourceCreate) -> tuple[Source, bool]:
    """Returns the source and whether it is new. An exact replay returns the first one."""
    occurred_at = to_iso(to_utc(data.source_occurred_at, data.source_timezone))
    fingerprint = source_fingerprint(data.kind, occurred_at, data.body)
    with transaction(ws.conn):
        existing = repo.get_source_by_fingerprint(ws.conn, fingerprint)
        if existing is None:
            source_id = repo.new_id()
            repo.insert(ws.conn, "sources", {
                "id": source_id,
                "kind": data.kind,
                "title": data.title,
                "body": data.body,
                "source_occurred_at": occurred_at,
                "source_timezone": data.source_timezone,
                "content_fingerprint": fingerprint,
                "created_at": ws.now_iso,
            })
            repo.log(ws.conn, ws.now_iso, "source", source_id, "source_saved", kind=data.kind)
    row = existing or repo.get_source(ws.conn, source_id)
    return present_source(ws, row), existing is None


def require_source(ws: Workspace, source_id: str) -> repo.Row:
    row = repo.get_source(ws.conn, source_id)
    if row is None:
        raise NotFound("source_not_found", "That message no longer exists.")
    return row


def get_source_detail(ws: Workspace, source_id: str) -> SourceDetail:
    source = present_source(ws, require_source(ws, source_id))
    proposals = repo.list_proposals(ws.conn, source_id=source_id)
    return SourceDetail(
        **source.model_dump(), proposals=[present_proposal(row) for row in proposals]
    )
