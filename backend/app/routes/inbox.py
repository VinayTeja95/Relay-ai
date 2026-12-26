"""Sources, proposals and sample data. Handlers stay thin; rules live in services."""

from typing import Annotated, Literal

from fastapi import APIRouter, Query, Response

from .. import repositories as repo
from ..schemas import AnalysisResponse, DemoSample, Proposal, Source, SourceCreate, SourceDetail
from ..services import demo, extraction, sources
from ..workspace import Ws

router = APIRouter(prefix="/api")

Limit = Annotated[int, Query(ge=1, le=100)]
Offset = Annotated[int, Query(ge=0)]


@router.post("/sources", status_code=201)
def create_source(data: SourceCreate, ws: Ws, response: Response) -> Source:
    source, created = sources.create_source(ws, data)
    if not created:
        response.status_code = 200
    return source


@router.get("/sources")
def list_sources(ws: Ws, limit: Limit = 50, offset: Offset = 0) -> list[Source]:
    return [sources.present_source(ws, r) for r in repo.list_sources(ws.conn, limit, offset)]


@router.get("/sources/{source_id}")
def get_source(source_id: str, ws: Ws) -> SourceDetail:
    return sources.get_source_detail(ws, source_id)


@router.post("/sources/{source_id}/analyze")
def analyze(source_id: str, ws: Ws) -> AnalysisResponse:
    return extraction.analyze_source(ws, source_id)


@router.get("/proposals")
def list_proposals(
    ws: Ws, status: Literal["pending", "approved", "dismissed"] | None = None
) -> list[Proposal]:
    return [sources.present_proposal(r) for r in repo.list_proposals(ws.conn, status=status)]


@router.get("/demo/samples")
def demo_samples() -> list[DemoSample]:
    return demo.list_samples()


@router.post("/demo/load")
def load_demo(ws: Ws) -> list[Source]:
    return demo.load_demo(ws)
