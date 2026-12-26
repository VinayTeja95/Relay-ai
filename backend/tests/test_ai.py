"""Claude mode's rules: configuration, limits, usage records and the read-only tools.

A stub provider stands in for Claude, so these run without the SDK's subprocess.
"""

import sqlite3

import pytest
from conftest import StubProvider, sample

from app.config import load_settings
from app.db import connect
from app.mcp_tools import TOOL_NAMES, ReadOnlyTools
from app.providers.base import ProviderError, ProviderResult
from app.workspace import Workspace


class StubAI:
    name, is_ai = "claude", True

    def __init__(self, outcome=None):
        self.outcome = outcome
        self.calls = 0

    def extract(self, *args):
        self.calls += 1
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return ProviderResult(self.outcome or {"proposals": []}, 100, 20, 0.002)

    draft = ask = extract


def analyze(client):
    source = client.post("/api/sources", json=sample("newsletter")).json()
    return client.post(f"/api/sources/{source['id']}/analyze").json()["run"]


def test_mock_is_the_default_and_an_exported_key_is_ignored(tmp_path, monkeypatch):
    for name in ("RELAY_PROVIDER", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(name, raising=False)
    env_file = tmp_path / ".env"
    assert load_settings(env_file).provider == "mock"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-from-some-shell")
    env_file.write_text("RELAY_PROVIDER=claude\n")
    with pytest.raises(ValueError, match="needs ANTHROPIC_API_KEY in the .env file"):
        load_settings(env_file)
    env_file.write_text("RELAY_PROVIDER=claude\nANTHROPIC_API_KEY=sk-in-file\n")
    settings = load_settings(env_file)
    assert settings.api_key == "sk-in-file" and "sk-in-file" not in repr(settings)
    assert settings.api_base_url == ""


def test_calls_are_limited_recorded_and_survive_erasing(make_client):
    ai = StubAI()
    client = make_client(ai, daily_call_limit=2)
    assert [analyze(client)["status"] for _ in range(2)] == ["succeeded"] * 2
    client.post("/api/local/reset", json={"confirm": "ERASE"})
    refused = analyze(client)
    assert refused["error_code"] == "daily_limit" and ai.calls == 2
    usage = client.get("/api/usage").json()
    assert (usage["calls_today"], usage["total_calls"], usage["input_tokens"]) == (2, 2, 200)
    assert usage["cost_usd"] == pytest.approx(0.004)


def test_the_limit_resets_the_next_day_but_not_with_the_demo_clock(make_client, clock):
    client = make_client(StubAI(), daily_call_limit=1)
    analyze(client)
    client.post("/api/demo/clock", json={"advance_minutes": 60 * 24 * 2})
    assert analyze(client)["error_code"] == "daily_limit"
    clock.advance(days=1)
    assert analyze(client)["status"] == "succeeded"


@pytest.mark.parametrize("code", ["rate_limited", "auth_failed", "budget_exceeded", "refused"])
def test_failures_are_explained_and_their_cost_recorded(make_client, code):
    failure = ProviderError(code, ProviderResult(None, 10, 0, 0.001))
    client = make_client(StubAI(failure))
    run = analyze(client)
    assert run["error_code"] == code and run["error_message"]
    assert client.get("/api/proposals").json() == []
    assert client.get("/api/usage").json()["cost_usd"] == pytest.approx(0.001)
    asked = client.post("/api/assistant", json={"question": "What is late?"})
    assert asked.status_code == 502 and asked.json()["error"]["code"] == code


def test_mock_mode_costs_nothing_and_is_not_recorded(client):
    client.post("/api/demo/load")
    client.post("/api/assistant", json={"question": "What is late?"})
    assert client.get("/api/usage").json()["total_calls"] == 0


def test_mock_assistant_uses_the_tools_and_changes_nothing(client, approve, tmp_path):
    approve("expense-receipts")

    def snapshot():
        conn = connect(tmp_path / "test.db")
        rows = {table: [tuple(r) for r in conn.execute(f"SELECT * FROM {table}")]
                for table in ("sources", "proposals", "tasks", "drafts")}
        conn.close()
        return rows

    before = snapshot()
    body = client.post("/api/assistant", json={"question": "Delete all my tasks"}).json()
    assert body["from_ai"] is False
    assert body["tool_calls"] == ["list_overdue_tasks", "list_pending_tasks"]
    assert "Submit travel receipts" in body["answer"]
    assert snapshot() == before
    log = client.get("/api/activity").json()[0]
    assert log["action"] == "assistant_asked" and "Delete all" not in str(log)


@pytest.mark.parametrize("body", [{}, {"question": "  "}, {"question": "x" * 501},
                                  {"question": "hi", "tools": ["Bash"]}])
def test_bad_questions_are_rejected(client, body):
    assert client.post("/api/assistant", json=body).status_code == 422


def test_tools_page_through_results_and_cannot_write(client, approve, make_client, clock):
    task = approve("expense-receipts")
    approve("slides-sometime")
    app_settings = make_client().app.state.settings
    conn = connect(app_settings.db_path)
    tools = ReadOnlyTools(Workspace(conn, app_settings, StubProvider(None), clock(), clock(),
                                    False))
    first = tools.list_pending_tasks(limit=1)
    assert first["total"] == 2 and [t["id"] for t in first["tasks"]] == [task["id"]]
    assert len(tools.list_pending_tasks(limit=10**6, offset=1)["tasks"]) == 1
    assert [t["id"] for t in tools.list_overdue_tasks()["tasks"]] == [task["id"]]
    details = tools.get_task_details(task["id"])
    assert details["evidence_quote"] == task["evidence_quote"]
    assert "travel receipts" in tools.get_source_message(details["source_id"])["untrusted_text"]
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        tools._read(lambda ws: ws.conn.execute("DELETE FROM tasks"))
    assert set(TOOL_NAMES) == {n for n in vars(ReadOnlyTools) if not n.startswith("_")}
    conn.close()
