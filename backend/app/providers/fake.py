"""Offline mock provider: looks up hand-written answers. It is not an AI model."""

from datetime import date, datetime, time, timedelta
from typing import TYPE_CHECKING, Any

from .base import DraftContext, ProviderError, ProviderResult, SourceText
from .fixtures import FIXTURES

if TYPE_CHECKING:
    from ..mcp_tools import ReadOnlyTools


def normalize(text: str) -> str:
    return " ".join(text.split())


def resolve_deadline(due: tuple | None, received: datetime) -> dict[str, Any]:
    """Turn a fixture's relative deadline into due_at (timed) or due_date_local (date only)."""
    if due is None:
        return {}
    rule, value, clock = due
    if rule == "days":
        day = received.date() + timedelta(days=value)
    elif rule == "weekday":
        days_ahead = (value - received.weekday()) % 7 or 7
        day = received.date() + timedelta(days=days_ahead)
    else:
        month, day_of_month = value
        day = date(received.year, month, day_of_month)
        if day < received.date():  # "2 January" in a late-December message means next year
            day = date(received.year + 1, month, day_of_month)
    if clock is None:
        return {"due_date_local": day.isoformat()}
    return {"due_at": datetime.combine(day, time.fromisoformat(clock), received.tzinfo).isoformat()}


def readable(due: str) -> str:
    """"2026-12-28T18:00" -> "Mon 28 Dec, 18:00"; a date has no time."""
    moment = datetime.fromisoformat(due)
    day = f"{moment:%a} {moment.day} {moment:%b}"
    return f"{day}, {moment:%H:%M}" if "T" in due else day


def due_phrase(due: str | None) -> str:
    return f"due {readable(due)}" if due else "no due date"


class FakeProvider:
    name = "mock"
    is_ai = False

    def extract(self, source: SourceText) -> ProviderResult:
        body = normalize(source.body)
        for fixture in FIXTURES:
            if normalize(fixture["body"]) == body:
                break
        else:
            raise ProviderError("demo_no_match")
        proposals = []
        for item in fixture["actions"]:
            fields = {key: value for key, value in item.items() if key != "due"}
            proposals.append(fields | resolve_deadline(item.get("due"), source.occurred_at))
        return ProviderResult({"proposals": proposals})

    def draft(self, context: DraftContext) -> ProviderResult:
        """A template. It never claims work is finished and never guesses a recipient."""
        if context.owner_kind == "other":
            greeting = f"Hi {context.owner_label}," if context.owner_label else "Hi there,"
            request = "Could you share an update when you have a moment?"
        elif context.owner_kind == "unknown" or context.action_kind == "clarify":
            greeting = "Hi there,"
            request = "Could you confirm who is handling this, and by when?"
        else:
            greeting = "Hi there,"
            request = "[Add your update here before sending.]"
        body = (
            f"{greeting}\n\n"
            f"I'm following up on \"{context.source_title}\", where this came up:\n\n"
            f"> {context.evidence_quote}\n\n"
            f"{request}\n\n"
            "Thanks"
        )
        return ProviderResult({"subject": f"Follow-up: {context.title}"[:200], "body": body})

    def ask(self, question: str, tools: "ReadOnlyTools") -> ProviderResult:
        """Ignores the question: always summarises what is overdue and what is still open."""
        overdue = tools.list_overdue_tasks()["tasks"]
        pending = tools.list_pending_tasks()["tasks"]
        late = {task["id"] for task in overdue}
        lines = [f"Overdue ({len(overdue)}):"]
        lines += [f"- {t['title']} (was due {readable(t['due'])})" for t in overdue] or ["- Nothing"]
        rest = [t for t in pending if t["id"] not in late]
        lines += ["", f"Still open ({len(rest)}):"]
        lines += [f"- {t['title']} ({due_phrase(t['due'])})" for t in rest] or ["- Nothing"]
        return ProviderResult(
            "\n".join(lines), tool_calls=("list_overdue_tasks", "list_pending_tasks")
        )
