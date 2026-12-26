"""Reviewing proposals and managing the tasks they become."""

from datetime import datetime

from .. import repositories as repo
from ..db import transaction
from ..errors import Conflict, NotFound
from ..schemas import Proposal, ProposalPatch, Task, TaskPatch, TaskView
from ..timeutil import to_local_input
from ..workspace import Workspace
from .deadlines import (
    due_day,
    is_due_today,
    is_overdue,
    is_reminder_due,
    patch_to_columns,
)
from .sources import present_proposal


def present_task(row: repo.Row, now: datetime) -> Task:
    return Task(
        **row,
        due_at_local=to_local_input(row["due_at"], row["timezone"]),
        remind_at_local=to_local_input(row["remind_at"], row["timezone"]),
        is_overdue=is_overdue(row, now),
        is_due_today=is_due_today(row, now),
        is_reminder_due=is_reminder_due(row, now),
    )


# ---- proposals ----


def require_proposal(ws: Workspace, proposal_id: str) -> repo.Row:
    row = repo.get_proposal(ws.conn, proposal_id)
    if row is None:
        raise NotFound("proposal_not_found", "That suggestion no longer exists.")
    return row


def edit_proposal(ws: Workspace, proposal_id: str, patch: ProposalPatch) -> Proposal:
    with transaction(ws.conn):
        row = require_proposal(ws, proposal_id)
        if row["status"] != "pending":
            raise Conflict("not_pending", f"This suggestion was already {row['status']}.")
        repo.update(ws.conn, "proposals", proposal_id, patch_to_columns(patch, row["timezone"]))
        repo.log(ws.conn, ws.now_iso, "proposal", proposal_id, "proposal_edited",
                 fields=sorted(patch.model_fields_set))
    return present_proposal(require_proposal(ws, proposal_id))


def dismiss_proposal(ws: Workspace, proposal_id: str) -> Proposal:
    with transaction(ws.conn):
        row = require_proposal(ws, proposal_id)
        if row["status"] == "approved":
            raise Conflict("already_approved", "This suggestion is already a task.")
        if row["status"] == "pending":
            repo.update(ws.conn, "proposals", proposal_id, {"status": "dismissed"})
            repo.log(ws.conn, ws.now_iso, "proposal", proposal_id, "proposal_dismissed")
    return present_proposal(require_proposal(ws, proposal_id))


def approve_proposal(ws: Workspace, proposal_id: str, confirm_incomplete: bool) -> Task:
    """Create the task, or return the one that already exists.

    The check and all three writes share one IMMEDIATE transaction. A second request
    waits for the first to commit, then finds the proposal approved.
    """
    with transaction(ws.conn):
        proposal = require_proposal(ws, proposal_id)
        if proposal["status"] == "dismissed":
            raise Conflict("dismissed", "This suggestion was dismissed, so it can't be approved.")
        if proposal["status"] == "pending":
            check_complete(proposal, confirm_incomplete)
            create_task(ws, proposal)
    return present_task(repo.get_task_for_proposal(ws.conn, proposal_id), ws.now)


def check_complete(proposal: repo.Row, confirmed: bool) -> None:
    missing = []
    if proposal["owner_kind"] == "unknown":
        missing.append("a clear owner")
    if due_day(proposal) is None:
        missing.append("a due date")
    if missing and not confirmed:
        raise Conflict("needs_confirmation", f"This doesn't have {' or '.join(missing)}.")


def create_task(ws: Workspace, proposal: repo.Row) -> None:
    waiting = proposal["owner_kind"] == "other" or proposal["action_kind"] == "wait_for_response"
    task_id = repo.new_id()
    copied = ["title", "action_kind", "owner_kind", "owner_label", "due_at", "due_date_local",
              "timezone", "remind_at"]
    repo.insert(ws.conn, "tasks", {
        "id": task_id,
        "proposal_id": proposal["id"],
        **{name: proposal[name] for name in copied},
        "status": "waiting" if waiting else "open",
        "created_at": ws.now_iso,
        "updated_at": ws.now_iso,
    })
    repo.update(ws.conn, "proposals", proposal["id"], {"status": "approved"})
    repo.log(ws.conn, ws.now_iso, "task", task_id, "task_created", proposal_id=proposal["id"])


# ---- tasks ----


def require_task(ws: Workspace, task_id: str) -> repo.Row:
    row = repo.get_task(ws.conn, task_id)
    if row is None:
        raise NotFound("task_not_found", "That task no longer exists.")
    return row


def in_view(task: Task, view: TaskView) -> bool:
    if view == "completed":
        return task.status == "done"
    if task.status == "done":
        return False
    if view == "today":
        return task.is_due_today
    if view == "overdue":
        return task.is_overdue
    if view == "waiting":
        return task.status == "waiting"
    if view == "upcoming":
        has_deadline = bool(task.due_at or task.due_date_local)
        return has_deadline and not task.is_due_today and not task.is_overdue
    return True  # "active": everything not done, including undated tasks


def list_tasks(ws: Workspace, view: TaskView, search: str = "") -> list[Task]:
    tasks = [present_task(row, ws.now) for row in repo.list_tasks(ws.conn)]
    needle = search.strip().casefold()
    matches = [t for t in tasks if in_view(t, view) and needle in t.title.casefold()]
    if view == "completed":
        return sorted(matches, key=lambda t: t.completed_at or "", reverse=True)
    # Soonest first. A date-only task sorts after the timed ones that day; undated go last.
    return sorted(matches, key=lambda t: t.due_at_local or f"{t.due_date_local or '9999'}~")


def edit_task(ws: Workspace, task_id: str, patch: TaskPatch) -> Task:
    with transaction(ws.conn):
        row = require_task(ws, task_id)
        columns = patch_to_columns(patch, row["timezone"])
        status = columns.get("status", row["status"])
        if status == "done" and columns.get("remind_at"):
            raise Conflict("task_done", "Reopen this task before setting a reminder.")
        if "remind_at" in columns:
            columns["reminder_ack_at"] = None
        if status != row["status"]:
            columns["completed_at"] = ws.now_iso if status == "done" else None
        if columns:
            repo.update(ws.conn, "tasks", task_id, {**columns, "updated_at": ws.now_iso})
        if status != row["status"]:
            action = {"done": "task_completed", "waiting": "task_waiting"}.get(
                status, "task_reopened")
            repo.log(ws.conn, ws.now_iso, "task", task_id, action)
        edited = sorted(patch.model_fields_set - {"status"})
        if edited:
            repo.log(ws.conn, ws.now_iso, "task", task_id, "task_edited", fields=edited)
    return present_task(require_task(ws, task_id), ws.now)
