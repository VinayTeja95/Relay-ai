"""Reminders, drafts and workspace settings."""

from fastapi import APIRouter

from .. import repositories as repo
from ..schemas import (
    Attention,
    ClockRequest,
    Draft,
    DraftPatch,
    ResetRequest,
    ResetResult,
    SettingsPatch,
    SnoozeRequest,
    Task,
    WorkspaceSettings,
)
from ..services import demo, drafts, reminders
from ..workspace import Ws

router = APIRouter(prefix="/api")


@router.get("/attention")
def attention(ws: Ws) -> Attention:
    return reminders.get_attention(ws)


@router.post("/tasks/{task_id}/snooze")
def snooze(task_id: str, data: SnoozeRequest, ws: Ws) -> Task:
    return reminders.snooze(ws, task_id, data)


@router.post("/tasks/{task_id}/acknowledge-reminder")
def acknowledge(task_id: str, ws: Ws) -> Task:
    return reminders.acknowledge(ws, task_id)


@router.post("/tasks/{task_id}/drafts", status_code=201)
def generate_draft(task_id: str, ws: Ws) -> Draft:
    return drafts.generate_draft(ws, task_id)


@router.patch("/drafts/{draft_id}")
def edit_draft(draft_id: str, patch: DraftPatch, ws: Ws) -> Draft:
    return drafts.edit_draft(ws, draft_id, patch)


@router.post("/drafts/{draft_id}/mark-copied")
def mark_copied(draft_id: str, ws: Ws) -> Draft:
    return drafts.mark_copied(ws, draft_id)


@router.get("/settings")
def get_settings(ws: Ws) -> WorkspaceSettings:
    saved = repo.fetch_one(ws.conn, "SELECT value FROM preferences WHERE key = 'timezone'")
    return WorkspaceSettings(
        timezone=saved["value"] if saved else None,
        now=ws.now_iso,
        demo_clock=ws.demo_clock,
        local_mode=ws.settings.local_mode,
        provider=ws.provider.name,
        provider_is_ai=ws.provider.is_ai,
    )


@router.patch("/settings")
def edit_settings(patch: SettingsPatch, ws: Ws) -> WorkspaceSettings:
    ws.conn.execute(
        "INSERT INTO preferences (key, value) VALUES ('timezone', ?) "
        "ON CONFLICT (key) DO UPDATE SET value = excluded.value", (patch.timezone,))
    return get_settings(ws)


@router.post("/demo/clock")
def move_clock(data: ClockRequest, ws: Ws) -> ClockRequest:
    demo.move_demo_clock(ws, data.advance_minutes)
    return data


@router.post("/local/reset")
def reset(data: ResetRequest, ws: Ws) -> ResetResult:
    demo.erase_everything(ws)
    return ResetResult(erased=True)
