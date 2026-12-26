"""Source -> validated proposals. Nothing here creates a task."""

import hashlib
import logging
import sqlite3
from zoneinfo import ZoneInfo

from pydantic import ValidationError

from .. import repositories as repo
from ..db import transaction
from ..errors import Conflict
from ..providers.base import Provider, ProviderError, SourceText
from ..schemas import SCHEMA_VERSION, AnalysisResponse, ExtractedProposal, ExtractionResult
from ..timeutil import from_iso, to_iso
from ..workspace import Workspace
from .sources import present_proposal, present_run, require_source
from .usage import metered

logger = logging.getLogger(__name__)


def proposal_fingerprint(source_id: str, proposal: ExtractedProposal) -> str:
    """Recognises the same suggestion when a source is analyzed again. Not semantic matching."""
    quote = " ".join(proposal.evidence_quote.split()).casefold()
    parts = [source_id, quote, proposal.action_kind, proposal.owner_kind]
    return hashlib.sha256("\x1f".join(parts).encode()).hexdigest()


def start_run(ws: Workspace, source_id: str, provider: Provider) -> str:
    run_id = repo.new_id()
    try:
        with transaction(ws.conn):
            repo.insert(ws.conn, "analysis_runs", {
                "id": run_id, "source_id": source_id, "provider": provider.name,
                "schema_version": SCHEMA_VERSION, "status": "running", "created_at": ws.now_iso,
            })
    except sqlite3.IntegrityError as error:  # the one_active_run index
        raise Conflict("analysis_running", "This message is already being analyzed.") from error
    return run_id


def analyze_source(
    ws: Workspace, source_id: str, provider: Provider | None = None
) -> AnalysisResponse:
    provider = provider or ws.provider
    source = require_source(ws, source_id)
    run_id = start_run(ws, source_id, provider)

    # The provider may be slow, so no transaction is open while it works.
    error_code: str | None = None
    grounded: list[ExtractedProposal] = []
    rejected = 0
    tokens: repo.Row = {}
    try:
        text = SourceText(
            kind=source["kind"],
            title=source["title"],
            body=source["body"],
            occurred_at=from_iso(source["source_occurred_at"]).astimezone(
                ZoneInfo(source["source_timezone"])
            ),
        )
        result = metered(ws, "extract", provider, lambda: provider.extract(text))
        tokens = {"input_tokens": result.input_tokens, "output_tokens": result.output_tokens}
        extracted = ExtractionResult.model_validate(result.data).proposals
        # The trust rule: a quote must appear word for word in the original message.
        grounded = [item for item in extracted if item.evidence_quote in source["body"]]
        rejected = len(extracted) - len(grounded)
        if rejected and not grounded:
            error_code = "ungrounded_evidence"
    except ProviderError as error:
        error_code = error.code
    except TimeoutError:
        error_code = "timeout"
    except ValidationError:
        error_code = "malformed_output"
    except Exception as error:  # whatever went wrong, the run must not stay "running"
        logger.error("Provider %s failed: %s", provider.name, type(error).__name__)
        error_code = "provider_error"

    return finish_run(ws, source_id, run_id, grounded, rejected, error_code, tokens)


def finish_run(
    ws: Workspace, source_id: str, run_id: str, grounded: list[ExtractedProposal],
    rejected: int, error_code: str | None, tokens: repo.Row,
) -> AnalysisResponse:
    added = 0
    with transaction(ws.conn):
        if repo.fetch_one(ws.conn, "SELECT id FROM analysis_runs WHERE id = ?", run_id) is None:
            raise Conflict("workspace_reset", "Relay's data was erased during the analysis.")
        for item in grounded:
            added += insert_if_new(ws, source_id, run_id, item)
        repo.update(ws.conn, "analysis_runs", run_id, {
            "status": "failed" if error_code else "succeeded",
            "error_code": error_code,
            "rejected_count": rejected,
            "completed_at": ws.now_iso,
            **tokens,
        })
        if error_code:
            repo.log(ws.conn, ws.now_iso, "source", source_id, "analysis_failed", code=error_code)
        else:
            repo.log(ws.conn, ws.now_iso, "source", source_id, "analysis_finished",
                     new=added, rejected=rejected)
    run = repo.fetch_one(ws.conn, "SELECT * FROM analysis_runs WHERE id = ?", run_id)
    return AnalysisResponse(
        run=present_run(run),
        new_proposals=[present_proposal(r) for r in repo.list_proposals(ws.conn, run_id=run_id)],
        duplicate_count=len(grounded) - added,
    )


def insert_if_new(ws: Workspace, source_id: str, run_id: str, item: ExtractedProposal) -> int:
    fingerprint = proposal_fingerprint(source_id, item)
    known = repo.fetch_one(
        ws.conn, "SELECT id FROM proposals WHERE source_id = ? AND fingerprint = ?",
        source_id, fingerprint,
    )
    if known:  # keep the user's earlier edits and decisions
        return 0
    repo.insert(ws.conn, "proposals", {
        "id": repo.new_id(),
        "run_id": run_id,
        "source_id": source_id,
        "fingerprint": fingerprint,
        "title": item.title,
        "action_kind": item.action_kind,
        "owner_kind": item.owner_kind,
        "owner_label": item.owner_label or None,
        "due_at": to_iso(item.due_at) if item.due_at else None,
        "due_date_local": item.due_date_local.isoformat() if item.due_date_local else None,
        "clarification": item.clarification,
        "evidence_quote": item.evidence_quote,
        "rationale": item.rationale,
        "created_at": ws.now_iso,
    })
    return 1
