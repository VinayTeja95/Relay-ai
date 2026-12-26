"""Deadline rules. All of them take `now`, so tests can control the clock."""

from datetime import date, datetime
from zoneinfo import ZoneInfo

from ..repositories import Row
from ..schemas import ItemPatch
from ..timeutil import from_iso, to_iso, to_utc


def due_day(item: Row) -> date | None:
    """The calendar day an item is due, in its own timezone."""
    if item["due_date_local"]:
        return date.fromisoformat(item["due_date_local"])
    if item["due_at"]:
        return from_iso(item["due_at"]).astimezone(ZoneInfo(item["timezone"])).date()
    return None


def is_due_today(item: Row, now: datetime) -> bool:
    return due_day(item) == now.astimezone(ZoneInfo(item["timezone"])).date()


def is_overdue(item: Row, now: datetime) -> bool:
    """Timed: once the instant passes. Date only: once that whole local day is over."""
    if item["status"] == "done":
        return False
    if item["due_at"]:
        return from_iso(item["due_at"]) < now
    day = due_day(item)
    return day is not None and day < now.astimezone(ZoneInfo(item["timezone"])).date()


def is_reminder_due(item: Row, now: datetime) -> bool:
    return (
        item["status"] != "done"
        and item["remind_at"] is not None
        and item["reminder_ack_at"] is None
        and from_iso(item["remind_at"]) <= now
    )


def patch_to_columns(patch: ItemPatch, timezone: str) -> Row:
    """Turn the fields a user sent into database values."""
    sent = patch.model_fields_set
    columns = {name: getattr(patch, name) for name in sent}
    if "owner_label" in sent:
        columns["owner_label"] = patch.owner_label or None
    for name in ("due_at", "remind_at"):
        if columns.get(name) is not None:
            columns[name] = to_iso(to_utc(columns[name], timezone))
    # An item has a due time or a due date. Setting one clears the other.
    if patch.due_at:
        columns["due_date_local"] = None
    elif patch.due_date_local:
        columns["due_date_local"] = patch.due_date_local.isoformat()
        columns["due_at"] = None
    return columns
