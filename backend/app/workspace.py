"""What a service needs to handle one request, and how FastAPI builds it."""

import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Annotated

from fastapi import Depends, Request

from .config import Settings
from .db import connect
from .providers.base import Provider
from .repositories import fetch_one
from .timeutil import to_iso

CLOCK_OFFSET_KEY = "demo_clock_offset_seconds"


@dataclass(frozen=True)
class Workspace:
    conn: sqlite3.Connection
    settings: Settings
    provider: Provider
    real_now: datetime
    now: datetime  # real time, shifted when the demo clock is on
    demo_clock: bool

    @property
    def now_iso(self) -> str:
        return to_iso(self.now)


def get_workspace(request: Request) -> Iterator[Workspace]:
    state = request.app.state
    conn = connect(state.settings.db_path)
    try:
        saved = fetch_one(conn, "SELECT value FROM preferences WHERE key = ?", CLOCK_OFFSET_KEY)
        real_now = state.clock()
        yield Workspace(
            conn=conn,
            settings=state.settings,
            provider=state.provider,
            real_now=real_now,
            now=real_now + timedelta(seconds=int(saved["value"]) if saved else 0),
            demo_clock=saved is not None,
        )
    finally:
        conn.close()


Ws = Annotated[Workspace, Depends(get_workspace)]
