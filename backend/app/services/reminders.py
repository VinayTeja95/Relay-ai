"""What needs attention now. Reminders are worked out on read; nothing runs in the background."""

from .. import repositories as repo
from ..db import transaction
from ..errors import Conflict, Invalid
from ..schemas import Attention, SnoozeRequest, Task
from ..timeutil import from_iso, to_iso, to_utc
from ..workspace import Workspace
from .sources import present_proposal
from .tasks import list_tasks, present_task, require_task


def get_attention(ws: Workspace) -> Attention:
    groups: dict[str, list[Task]] = {"reminders": [], "overdue": [], "today": [], "waiting": []}
    for task in list_tasks(ws, "active"):
        if task.is_reminder_due:
            groups["reminders"].append(task)
        elif task.is_overdue:
            groups["overdue"].append(task)
        elif task.is_due_today:
            groups["today"].append(task)
        elif task.status == "waiting":
            groups["waiting"].append(task)
    pending = repo.list_proposals(ws.conn, status="pending")
    return Attention(**groups, to_review=[present_proposal(row) for row in pending])


def snooze(ws: Workspace, task_id: str, data: SnoozeRequest) -> Task:
    """Replace the reminder time and make the reminder active again."""
    with transaction(ws.conn):
        row = require_task(ws, task_id)
        if row["status"] == "done":
            raise Conflict("task_done", "This task is done, so it has no reminders.")
        remind_at = to_utc(data.remind_at, row["timezone"])
        if remind_at <= ws.now:
            raise Invalid("not_in_future", "Choose a reminder time in the future.")
        repo.update(ws.conn, "tasks", task_id, {
            "remind_at": to_iso(remind_at), "reminder_ack_at": None, "updated_at": ws.now_iso,
        })
        repo.log(ws.conn, ws.now_iso, "task", task_id, "reminder_snoozed")
    return present_task(require_task(ws, task_id), ws.now)


def acknowledge(ws: Workspace, task_id: str) -> Task:
    """Safe to repeat: only the first call changes anything."""
    with transaction(ws.conn):
        row = require_task(ws, task_id)
        if row["remind_at"] is None or from_iso(row["remind_at"]) > ws.now:
            raise Conflict("no_due_reminder", "This task has no reminder to mark as seen.")
        if row["reminder_ack_at"] is None:
            repo.update(ws.conn, "tasks", task_id, {
                "reminder_ack_at": ws.now_iso, "updated_at": ws.now_iso,
            })
            repo.log(ws.conn, ws.now_iso, "task", task_id, "reminder_acknowledged")
    return present_task(require_task(ws, task_id), ws.now)
