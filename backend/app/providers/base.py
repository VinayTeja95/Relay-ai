"""The boundary between Relay and whatever suggests actions (mock rules or Claude).

A provider only returns data. It has no database access and cannot act on anything.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from ..mcp_tools import ReadOnlyTools


@dataclass(frozen=True)
class SourceText:
    kind: str
    title: str
    body: str
    occurred_at: datetime  # timezone-aware, in the source's own timezone


@dataclass(frozen=True)
class DraftContext:
    """Everything a draft may be based on: the approved task and its one quote."""

    title: str
    action_kind: str
    owner_kind: str
    owner_label: str | None
    evidence_quote: str
    source_title: str


@dataclass(frozen=True)
class ProviderResult:
    data: Any  # untrusted until the service has validated it
    input_tokens: int | None = None
    output_tokens: int | None = None
    cost_usd: float | None = None
    tool_calls: tuple[str, ...] = ()


class ProviderError(Exception):
    """An expected failure. `code` must be a key of ERROR_MESSAGES in services/extraction.py."""

    def __init__(self, code: str, usage: ProviderResult | None = None):
        super().__init__(code)
        self.code = code
        self.usage = usage  # a failed call can still have cost money


class Provider(Protocol):
    name: str
    is_ai: bool

    def extract(self, source: SourceText) -> ProviderResult: ...

    def draft(self, context: DraftContext) -> ProviderResult: ...

    def ask(self, question: str, tools: "ReadOnlyTools") -> ProviderResult:
        """Answer a question using only the read-only tools. `data` is the answer text."""
