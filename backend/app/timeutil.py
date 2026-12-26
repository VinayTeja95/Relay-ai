"""Time rules in one place: store UTC, interpret and display in the saved timezone."""

from datetime import UTC, datetime
from zoneinfo import ZoneInfo


def to_utc(value: datetime, timezone: str) -> datetime:
    """A value without an offset is wall-clock time in `timezone`."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=ZoneInfo(timezone))
    return value.astimezone(UTC)


def to_iso(value: datetime) -> str:
    return value.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def from_iso(value: str) -> datetime:
    return datetime.fromisoformat(value)


def to_local_input(value: str | None, timezone: str) -> str | None:
    """Stored UTC string -> 'YYYY-MM-DDTHH:MM', the format <input type=datetime-local> uses."""
    if value is None:
        return None
    return from_iso(value).astimezone(ZoneInfo(timezone)).strftime("%Y-%m-%dT%H:%M")
