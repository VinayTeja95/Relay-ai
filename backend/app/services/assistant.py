"""Questions about the user's own tasks, answered from read-only tools."""

from .. import repositories as repo
from ..db import transaction
from ..errors import ProviderFailed
from ..mcp_tools import ReadOnlyTools
from ..providers.base import ProviderError
from ..schemas import AssistantAnswer
from ..workspace import Workspace
from .extraction_errors import ERROR_MESSAGES
from .usage import metered


def ask(ws: Workspace, question: str) -> AssistantAnswer:
    try:
        result = metered(
            ws, "ask", ws.provider, lambda: ws.provider.ask(question, ReadOnlyTools(ws)))
    except ProviderError as error:
        message = ERROR_MESSAGES.get(error.code, "The question could not be answered.")
        raise ProviderFailed(error.code, message) from error
    with transaction(ws.conn):
        # The question itself is not logged: activity never holds free text.
        repo.log(ws.conn, ws.now_iso, "assistant", None, "assistant_asked",
                 tools=list(result.tool_calls))
    return AssistantAnswer(
        answer=str(result.data)[:4000], tool_calls=list(result.tool_calls),
        from_ai=ws.provider.is_ai,
    )
