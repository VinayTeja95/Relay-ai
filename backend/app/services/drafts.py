"""Follow-up drafts. Relay can write and store them; it has no way to send them."""

import logging

from .. import repositories as repo
from ..db import transaction
from ..errors import Conflict, NotFound, ProviderFailed
from ..providers.base import DraftContext, ProviderError
from ..schemas import Draft, DraftPatch, DraftText
from ..workspace import Workspace
from .extraction_errors import ERROR_MESSAGES
from .tasks import require_task
from .usage import metered

logger = logging.getLogger(__name__)


def list_drafts(ws: Workspace, task_id: str) -> list[Draft]:
    rows = repo.fetch_all(
        ws.conn, "SELECT * FROM drafts WHERE task_id = ? ORDER BY rowid DESC", task_id)
    return [Draft(**row) for row in rows]


def require_draft(ws: Workspace, draft_id: str) -> Draft:
    row = repo.fetch_one(ws.conn, "SELECT * FROM drafts WHERE id = ?", draft_id)
    if row is None:
        raise NotFound("draft_not_found", "That draft no longer exists.")
    return Draft(**row)


def generate_draft(ws: Workspace, task_id: str) -> Draft:
    """Always adds a new draft, so earlier edits are never overwritten."""
    task = require_task(ws, task_id)
    if task["status"] == "done":
        raise Conflict("task_done", "Reopen this task before drafting a follow-up.")
    try:
        context = DraftContext(
            title=task["title"], action_kind=task["action_kind"], owner_kind=task["owner_kind"],
            owner_label=task["owner_label"], evidence_quote=task["evidence_quote"],
            source_title=task["source_title"],
        )
        result = metered(ws, "draft", ws.provider, lambda: ws.provider.draft(context))
        text = DraftText.model_validate(result.data)
    except Exception as error:
        logger.error("Draft by %s failed: %s", ws.provider.name, type(error).__name__)
        with transaction(ws.conn):
            repo.log(ws.conn, ws.now_iso, "task", task_id, "draft_failed")
        code = error.code if isinstance(error, ProviderError) else "draft_failed"
        message = ERROR_MESSAGES.get(code, "The draft could not be created. You can try again.")
        raise ProviderFailed(code, message) from error
    draft_id = repo.new_id()
    with transaction(ws.conn):
        require_task(ws, task_id)  # it may have been erased while the provider was working
        repo.insert(ws.conn, "drafts", {
            "id": draft_id, "task_id": task_id, "subject": text.subject, "body": text.body,
            "provider": ws.provider.name, "created_at": ws.now_iso, "updated_at": ws.now_iso,
        })
        repo.log(ws.conn, ws.now_iso, "task", task_id, "draft_created")
    return require_draft(ws, draft_id)


def edit_draft(ws: Workspace, draft_id: str, patch: DraftPatch) -> Draft:
    with transaction(ws.conn):
        draft = require_draft(ws, draft_id)
        repo.update(ws.conn, "drafts", draft_id, {
            "subject": patch.subject, "body": patch.body, "updated_at": ws.now_iso,
        })
        repo.log(ws.conn, ws.now_iso, "task", draft.task_id, "draft_edited")
    return require_draft(ws, draft_id)


def mark_copied(ws: Workspace, draft_id: str) -> Draft:
    with transaction(ws.conn):
        draft = require_draft(ws, draft_id)
        repo.log(ws.conn, ws.now_iso, "task", draft.task_id, "draft_copied")
    return draft
