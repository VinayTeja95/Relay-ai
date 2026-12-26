"""Read-only questions, and what Claude calls have cost."""

from fastapi import APIRouter

from ..schemas import AssistantAnswer, AssistantRequest, Usage
from ..services import assistant, usage
from ..workspace import Ws

router = APIRouter(prefix="/api")


@router.post("/assistant")
def ask(data: AssistantRequest, ws: Ws) -> AssistantAnswer:
    return assistant.ask(ws, data.question)


@router.get("/usage")
def get_usage(ws: Ws) -> Usage:
    return usage.summary(ws)
