"""Counts, limits and records every paid model call."""

from collections.abc import Callable

from .. import repositories as repo
from ..db import transaction
from ..providers.base import Provider, ProviderError, ProviderResult
from ..schemas import Usage
from ..timeutil import to_iso
from ..workspace import Workspace


def start_of_today(ws: Workspace) -> str:
    """UTC midnight by the real clock, so the demo clock cannot reset the limit."""
    return to_iso(ws.real_now.replace(hour=0, minute=0, second=0, microsecond=0))


def calls_today(ws: Workspace) -> int:
    return repo.fetch_one(
        ws.conn, "SELECT COUNT(*) AS n FROM ai_calls WHERE created_at >= ?", start_of_today(ws)
    )["n"]


def metered(
    ws: Workspace, kind: str, provider: Provider, call: Callable[[], ProviderResult]
) -> ProviderResult:
    """Run a provider call. For a real model, reserve a slot first and record what it used."""
    if not provider.is_ai:
        return call()
    call_id = repo.new_id()
    with transaction(ws.conn):  # check and reserve together, so requests cannot race past it
        if calls_today(ws) >= ws.settings.daily_call_limit:
            raise ProviderError("daily_limit")
        repo.insert(ws.conn, "ai_calls", {
            "id": call_id, "kind": kind, "model": ws.settings.model, "status": "started",
            "created_at": to_iso(ws.real_now),
        })
    status, usage = "provider_error", None
    try:
        usage = call()
        status = "ok"
        return usage
    except ProviderError as error:
        status, usage = error.code, error.usage
        raise
    finally:
        repo.update(ws.conn, "ai_calls", call_id, {"status": status} | ({
            "input_tokens": usage.input_tokens, "output_tokens": usage.output_tokens,
            "cost_usd": usage.cost_usd,
        } if usage else {}))


def summary(ws: Workspace) -> Usage:
    totals = repo.fetch_one(ws.conn, """
        SELECT COUNT(*) AS total_calls, COALESCE(SUM(input_tokens), 0) AS input_tokens,
               COALESCE(SUM(output_tokens), 0) AS output_tokens,
               COALESCE(SUM(cost_usd), 0) AS cost_usd
        FROM ai_calls""")
    return Usage(
        model=ws.settings.model if ws.provider.is_ai else None,
        calls_today=calls_today(ws),
        daily_limit=ws.settings.daily_call_limit,
        **totals,
    )
