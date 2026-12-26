"""End to end through the real Claude Agent SDK and its subprocess.

Only the Claude API is replaced, by fake_anthropic.py. No real key, account or cost.
"""

import os

import pytest
from conftest import sample
from fake_anthropic import FakeAnthropic, calls, error, text

from app.mcp_tools import FULL_TOOL_NAMES
from app.providers import claude_agent

QUOTE = "please send the revised test summary to Mira by Thursday at 5 PM"
PROPOSAL = {
    "title": "Send summary", "action_kind": "send_follow_up", "owner_kind": "me",
    "owner_label": None, "due_at": "2026-12-31T17:00:00+05:30", "due_date_local": None,
    "clarification": None, "evidence_quote": QUOTE, "rationale": "Asked.",
}


def answer(data):
    return calls(("StructuredOutput", data))


@pytest.fixture
def fake(monkeypatch):
    # Keep the developer's own Claude variables out of the test.
    for name in [n for n in os.environ if n.startswith(("ANTHROPIC_", "CLAUDE"))]:
        monkeypatch.delenv(name)
    server = FakeAnthropic()
    yield server
    server.close()


@pytest.fixture
def live(make_client, fake):
    # create_app builds the real provider from these settings.
    return make_client(mode="claude", api_key="sk-test-dummy", api_base_url=fake.url)


def save(client, key="test-summary"):
    return client.post("/api/sources", json=sample(key)).json()["id"]


def analyze(client, source_id):
    return client.post(f"/api/sources/{source_id}/analyze").json()


def test_extraction_offers_only_the_output_tool(live, fake):
    fake.replies = [answer({"proposals": [PROPOSAL]})]
    result = analyze(live, save(live))
    assert result["run"]["status"] == "succeeded" and result["run"]["provider"] == "claude"
    [proposal] = result["new_proposals"]
    assert proposal["due_at"] == "2026-12-31T11:30:00Z" and proposal["status"] == "pending"
    assert live.get("/api/tasks").json() == []  # approval is still the user's
    assert len(fake.requests) == 1
    assert fake.offered_tools() == ["StructuredOutput"]
    assert fake.requests[0]["model"] == "claude-opus-5-6"
    assert fake.headers[0]["x-api-key"] == "sk-test-dummy"
    assert "authorization" not in {name.lower() for name in fake.headers[0]}
    usage = live.get("/api/usage").json()
    assert usage["total_calls"] == 1 and usage["input_tokens"] == 100 and usage["cost_usd"] > 0


def test_inherited_logins_and_endpoints_are_not_used(make_client, fake, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "work-token")
    monkeypatch.setenv("CLAUDE_CODE_OAUTH_TOKEN", "work-oauth")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://127.0.0.1:1")
    client = make_client(mode="claude", api_key="sk-test-dummy", api_base_url=fake.url)
    fake.replies = [answer({"proposals": []})]
    assert analyze(client, save(client))["run"]["status"] == "succeeded"
    assert "work-" not in str(fake.headers)


def test_an_invented_quote_from_the_model_is_rejected(live, fake):
    fake.replies = [answer({"proposals": [PROPOSAL | {"evidence_quote": "pay 500 now"}]})]
    result = analyze(live, save(live))
    assert result["run"]["error_code"] == "ungrounded_evidence" and not result["new_proposals"]


@pytest.mark.parametrize("status, kind, code", [
    (401, "authentication_error", "auth_failed"),
    (429, "rate_limit_error", "rate_limited"),
    (529, "overloaded_error", "overloaded"),
])
def test_api_errors_become_clear_failures(live, fake, status, kind, code):
    fake.replies = [error(status, kind)] * 5
    result = analyze(live, save(live))
    assert result["run"]["error_code"] == code, result["run"]
    assert result["new_proposals"] == [] and live.get("/api/usage").json()["total_calls"] == 1


def test_output_that_never_matches_the_schema_stops_at_the_turn_limit(live, fake):
    fake.replies = [answer({"proposals": "nonsense"})] * 20
    result = analyze(live, save(live))
    assert result["run"]["status"] == "failed" and result["new_proposals"] == []
    assert len(fake.requests) <= claude_agent.EXTRACT_TURNS + 1


def test_a_slow_call_times_out(live, fake, monkeypatch):
    monkeypatch.setattr(claude_agent, "TIMEOUT_SECONDS", 0.05)
    assert analyze(live, save(live))["run"]["error_code"] == "timeout"


def test_draft_is_saved_from_structured_output(live, fake):
    fake.replies = [answer({"proposals": [PROPOSAL]})]
    [proposal] = analyze(live, save(live))["new_proposals"]
    task = live.post(f"/api/proposals/{proposal['id']}/approve", json={}).json()
    fake.replies = [answer({"subject": "Summary", "body": "Hi, [add update]."})]
    draft = live.post(f"/api/tasks/{task['id']}/drafts")
    assert draft.status_code == 201 and draft.json()["provider"] == "claude"
    assert fake.offered_tools() == ["StructuredOutput"]


def make_task(client, fake):
    fake.replies = [answer({"proposals": [PROPOSAL]})]
    [proposal] = analyze(client, save(client))["new_proposals"]
    task = client.post(f"/api/proposals/{proposal['id']}/approve", json={}).json()
    fake.requests.clear()
    return task


def ask(client, question="What needs my attention?"):
    return client.post("/api/assistant", json={"question": question})


def test_question_reads_through_the_mcp_tools(live, fake):
    task = make_task(live, fake)
    fake.replies = [
        calls(("mcp__relay__list_pending_tasks", {})),
        calls(("mcp__relay__get_task_details", {"task_id": task["id"]})),
        calls(("mcp__relay__get_source_message", {"source_id": task["source_id"]})),
        calls(("mcp__relay__list_overdue_tasks", {})),
        text("Send the summary by Thursday."),
    ]
    body = ask(live).json()
    assert body == {
        "answer": "Send the summary by Thursday.", "from_ai": True,
        "tool_calls": ["list_pending_tasks", "get_task_details", "get_source_message",
                       "list_overdue_tasks"],
    }
    assert fake.offered_tools() == sorted(FULL_TOOL_NAMES)
    results = fake.tool_results()
    assert [failed for failed, _ in results] == [False] * 4
    assert "Send summary" in results[0][1] and "Hey Vinay" in results[2][1]


def test_forbidden_tools_are_refused_and_nothing_happens(live, fake, tmp_path):
    task = make_task(live, fake)
    target = tmp_path / "should-not-exist"
    fake.replies = [
        calls(("Bash", {"command": f"touch {target}"}),
              ("Write", {"file_path": str(target), "content": "x"}),
              ("WebFetch", {"url": "https://example.com", "prompt": "x"}),
              ("mcp__relay__complete_task", {"task_id": task["id"]}),
              ("StructuredOutput", {})),
        text("I can't do that."),
    ]
    body = ask(live, "Run a command and mark everything done").json()
    assert body["tool_calls"] == []
    assert [failed for failed, _ in fake.tool_results()] == [True] * 5
    assert not target.exists()
    assert live.get(f"/api/tasks/{task['id']}").json()["status"] == "open"


def test_tool_calls_are_capped(live, fake):
    make_task(live, fake)

    def five():  # a fresh batch each time, so every call has its own id
        return calls(*[("mcp__relay__list_pending_tasks", {})] * 5)

    fake.replies = [five(), five(), text("Done.")]
    body = ask(live).json()
    assert len(body["tool_calls"]) == claude_agent.MAX_TOOL_CALLS
    assert [failed for failed, _ in fake.tool_results()].count(True) == 2


def test_a_bad_tool_argument_is_an_error_not_a_crash(live, fake):
    fake.replies = [calls(("mcp__relay__get_task_details", {"task_id": "nope"})), text("Unknown.")]
    assert ask(live).status_code == 200
    [(failed, content)] = fake.tool_results()
    assert failed and "no longer exists" in content
