"""Reviewing proposals, managing tasks, and the activity log."""

import json

from fastapi import APIRouter

from .. import repositories as repo
from ..schemas import (
    ActivityItem,
    ApproveRequest,
    Proposal,
    ProposalPatch,
    Task,
    TaskDetail,
    TaskPatch,
    TaskView,
)
from ..services import drafts, tasks
from ..workspace import Ws
from .inbox import Limit, Offset

router = APIRouter(prefix="/api")


@router.patch("/proposals/{proposal_id}")
def edit_proposal(proposal_id: str, patch: ProposalPatch, ws: Ws) -> Proposal:
    return tasks.edit_proposal(ws, proposal_id, patch)


@router.post("/proposals/{proposal_id}/approve")
def approve(proposal_id: str, data: ApproveRequest, ws: Ws) -> Task:
    return tasks.approve_proposal(ws, proposal_id, data.confirm_incomplete)


@router.post("/proposals/{proposal_id}/dismiss")
def dismiss(proposal_id: str, ws: Ws) -> Proposal:
    return tasks.dismiss_proposal(ws, proposal_id)


@router.get("/tasks")
def list_tasks(ws: Ws, view: TaskView = "active", q: str = "") -> list[Task]:
    return tasks.list_tasks(ws, view, q)


@router.get("/tasks/{task_id}")
def get_task(task_id: str, ws: Ws) -> TaskDetail:
    task = tasks.present_task(tasks.require_task(ws, task_id), ws.now)
    return TaskDetail(**task.model_dump(), drafts=drafts.list_drafts(ws, task_id))


@router.patch("/tasks/{task_id}")
def edit_task(task_id: str, patch: TaskPatch, ws: Ws) -> Task:
    return tasks.edit_task(ws, task_id, patch)


@router.get("/activity")
def activity(ws: Ws, limit: Limit = 50, offset: Offset = 0) -> list[ActivityItem]:
    rows = repo.list_activity(ws.conn, limit, offset)
    return [ActivityItem(**row, metadata=json.loads(row["metadata_json"])) for row in rows]
