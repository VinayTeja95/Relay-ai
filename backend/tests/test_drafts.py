import re

import pytest
from conftest import StubProvider


def test_draft_is_neutral_when_the_recipient_is_unknown(client, approve):
    task = approve("test-summary", 1)  # someone unnamed promised this
    draft = client.post(f"/api/tasks/{task['id']}/drafts")
    assert draft.status_code == 201
    body = draft.json()["body"]
    assert body.startswith("Hi there,") and task["evidence_quote"] in body
    assert not re.search(r"\S+@\S+", body)
    assert not re.search(r"attached|completed|finished|I have sent", body, re.IGNORECASE)


def test_draft_uses_a_known_name(client, approve):
    task = approve("community-day-sync", 1)
    assert client.post(f"/api/tasks/{task['id']}/drafts").json()["body"].startswith("Hi Priya,")


def test_edits_persist_and_a_new_draft_does_not_replace_them(client, approve, make_client):
    task_url = f"/api/tasks/{approve('test-summary')['id']}"
    draft = client.post(f"{task_url}/drafts").json()
    text = {"subject": "Mine", "body": "My words"}
    client.patch(f"/api/drafts/{draft['id']}", json=text)
    client.post(f"{task_url}/drafts")
    newest, oldest = make_client().get(task_url).json()["drafts"]
    assert newest["id"] != draft["id"]
    assert (oldest["subject"], oldest["body"]) == ("Mine", "My words")


def test_copy_is_logged_only_when_reported(client, approve):
    draft = client.post(f"/api/tasks/{approve('test-summary')['id']}/drafts").json()

    def copies():
        return [e for e in client.get("/api/activity").json() if e["action"] == "draft_copied"]

    assert copies() == []
    client.post(f"/api/drafts/{draft['id']}/mark-copied")
    assert len(copies()) == 1


def test_missing_items_and_done_tasks(client, approve):
    assert client.post("/api/tasks/nope/drafts").status_code == 404
    assert client.patch("/api/drafts/nope", json={"subject": "", "body": ""}).status_code == 404
    url = f"/api/tasks/{approve('test-summary')['id']}"
    client.patch(url, json={"status": "done"})
    assert client.post(f"{url}/drafts").status_code == 409


@pytest.mark.parametrize("output", [
    {"subject": "Hi"}, {"subject": "Hi", "body": "x", "to": "mira@example.com"},
    TimeoutError(), RuntimeError("secret detail"),
])
def test_failed_draft_saves_nothing(client, approve, make_client, output):
    url = f"/api/tasks/{approve('test-summary')['id']}"
    broken = make_client(StubProvider(output))
    response = broken.post(f"{url}/drafts")
    assert response.status_code == 502 and "secret" not in response.text
    assert broken.get(url).json()["drafts"] == []
    assert client.post(f"{url}/drafts").status_code == 201
