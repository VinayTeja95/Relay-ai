"""Sample data, the demo clock, and erasing the local workspace."""

import math
from dataclasses import replace
from datetime import datetime, timedelta

from .. import repositories as repo
from ..db import transaction
from ..errors import Forbidden
from ..providers.fake import FakeProvider
from ..providers.fixtures import DEMO_START_LOCAL, DEMO_TIMEZONE, FIXTURES, PASTE_SAMPLE_KEY
from ..schemas import DemoSample, Source, SourceCreate
from ..timeutil import to_utc
from ..workspace import CLOCK_OFFSET_KEY, Workspace
from .extraction import analyze_source
from .sources import create_source


def require_local(ws: Workspace) -> None:
    if not ws.settings.local_mode:
        raise Forbidden("local_only", "This is only available in a local workspace.")


def list_samples() -> list[DemoSample]:
    return [
        DemoSample(
            key=item["key"], kind=item["kind"], title=item["title"], body=item["body"],
            source_occurred_at_local=item["received"], source_timezone=DEMO_TIMEZONE,
        )
        for item in FIXTURES
    ]


def set_demo_clock(ws: Workspace, target: datetime | None) -> None:
    """Shift Relay's idea of "now" to `target` (it keeps ticking), or return to real time."""
    with transaction(ws.conn):
        ws.conn.execute("DELETE FROM preferences WHERE key = ?", (CLOCK_OFFSET_KEY,))
        if target is not None:
            # Round up: landing just before the target would leave a reminder not quite due.
            offset = math.ceil((target - ws.real_now).total_seconds())
            repo.insert(ws.conn, "preferences", {"key": CLOCK_OFFSET_KEY, "value": str(offset)})


def load_demo(ws: Workspace) -> list[Source]:
    """Safe to run twice: existing samples and any decisions about them are kept."""
    require_local(ws)
    if not ws.demo_clock:
        start = to_utc(datetime.fromisoformat(DEMO_START_LOCAL), DEMO_TIMEZONE)
        set_demo_clock(ws, start)
        ws = replace(ws, now=start, demo_clock=True)  # the rest of this request uses it too
    loaded = []
    for item in FIXTURES:
        if item["key"] == PASTE_SAMPLE_KEY:
            continue
        source, _ = create_source(ws, SourceCreate(
            kind=item["kind"], title=item["title"], body=item["body"],
            source_occurred_at=item["received"], source_timezone=DEMO_TIMEZONE,
        ))
        if source.latest_run is None:
            # Always the offline provider, so loading samples can never cost money.
            analyze_source(ws, source.id, provider=FakeProvider())
        loaded.append(source)
    return loaded


def move_demo_clock(ws: Workspace, advance_minutes: int | None) -> None:
    require_local(ws)
    target = None if advance_minutes is None else ws.now + timedelta(minutes=advance_minutes)
    set_demo_clock(ws, target)


def erase_everything(ws: Workspace) -> None:
    """Deletes every row Relay has stored. The database file and its schema stay."""
    require_local(ws)
    with transaction(ws.conn):
        # Children first, because foreign keys are enforced.
        for table in ("drafts", "tasks", "proposals", "analysis_runs", "sources", "activity",
                      "preferences"):
            ws.conn.execute(f"DELETE FROM {table}")
    ws.conn.execute("VACUUM")  # rewrites the file, so deleted text does not linger in it
