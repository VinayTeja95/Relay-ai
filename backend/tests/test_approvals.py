from concurrent.futures import ThreadPoolExecutor

import pytest


def titles(client, view, q=""):
    return [t["title"] for t in client.get("/api/tasks", params={"view": view, "q": q}).json()]


def events(client, action):
    return [e for e in client.get("/api/activity").json() if e["action"] == action]


def test_no_tasks_before_approval(client, analyze_sample):
    analyze_sample("test-summary")
    assert titles(client, "active") == []


def test_double_approval_returns_the_same_task(client, analyze_sample):
    url = f"/api/proposals/{analyze_sample('test-summary')[0]['id']}/approve"
    first, second = client.post(url, json={}), client.post(url, json={})
    assert first.status_code == second.status_code == 200
    assert first.json()["id"] == second.json()["id"]
    assert len(events(client, "task_created")) == 1


def test_concurrent_approval_creates_one_task(client, analyze_sample):
    url = f"/api/proposals/{analyze_sample('test-summary')[0]['id']}/approve"
    with ThreadPoolExecutor(8) as pool:
        responses = list(pool.map(lambda _: client.post(url, json={}), range(16)))
    assert {r.status_code for r in responses} == {200}
    assert len({r.json()["id"] for r in responses}) == 1
    assert len(titles(client, "active")) == 1
    assert len(events(client, "task_created")) == 1


def test_missing_and_dismissed_proposals(client, analyze_sample):
    assert client.post("/api/proposals/nope/approve", json={}).status_code == 404
    url = f"/api/proposals/{analyze_sample('test-summary')[0]['id']}"
    assert client.post(f"{url}/dismiss").json()["status"] == "dismissed"
    assert client.post(f"{url}/dismiss").status_code == 200
    assert client.post(f"{url}/approve", json={}).status_code == 409
    assert client.patch(url, json={"title": "x"}).status_code == 409
    assert titles(client, "active") == []


@pytest.mark.parametrize("key, missing", [
    ("slides-sometime", "a due date"), ("agenda-conflict", "a clear owner or a due date"),
])
def test_incomplete_proposals_need_explicit_confirmation(client, analyze_sample, key, missing):
    url = f"/api/proposals/{analyze_sample(key)[0]['id']}/approve"
    refused = client.post(url, json={})
    assert refused.status_code == 409
    assert refused.json()["error"]["code"] == "needs_confirmation"
    assert missing in refused.json()["error"]["message"]
    task = client.post(url, json={"confirm_incomplete": True}).json()
    assert task["due_at"] is None and task["due_date_local"] is None


def test_edits_carry_into_the_task(client, analyze_sample):
    url = f"/api/proposals/{analyze_sample('test-summary')[1]['id']}"
    edited = client.patch(url, json={
        "title": "  Ask Leela about scope ", "owner_label": "Leela",
        "due_at": "2026-12-30T09:15", "remind_at": "2026-12-30T08:00",
    }).json()
    assert edited["due_at"] == "2026-12-30T03:45:00Z" and edited["due_date_local"] is None
    task = client.post(f"{url}/approve", json={}).json()
    assert task["title"] == "Ask Leela about scope" and task["owner_label"] == "Leela"
    assert task["status"] == "waiting"  # someone else owns it
    assert task["remind_at"] == "2026-12-30T02:30:00Z"
    assert task["evidence_quote"] == "I'll confirm the revised scope tomorrow."


def test_reanalysis_keeps_edits_and_decisions(client, analyze_sample):
    mine, theirs = analyze_sample("test-summary")
    client.patch(f"/api/proposals/{mine['id']}", json={"title": "My wording"})
    client.post(f"/api/proposals/{theirs['id']}/dismiss")
    assert analyze_sample("test-summary") == []
    pending = client.get("/api/proposals?status=pending").json()
    assert [p["title"] for p in pending] == ["My wording"]


def test_complete_persists_and_reopens(client, approve, make_client):
    url = f"/api/tasks/{approve('test-summary')['id']}"
    assert client.patch(url, json={"status": "done"}).json()["completed_at"]
    restarted = make_client()
    assert restarted.get(url).json()["status"] == "done"
    assert titles(restarted, "active") == [] and len(titles(restarted, "completed")) == 1
    reopened = restarted.patch(url, json={"status": "open"}).json()
    assert reopened["status"] == "open" and reopened["completed_at"] is None


@pytest.mark.parametrize("patch, status", [
    ({"status": "archived"}, 422), ({"status": None}, 422), ({"title": "  "}, 422),
    ({"title": None}, 422), ({"completed_at": "2026-01-01"}, 422),
    ({"due_at": "2026-12-30T10:00", "due_date_local": "2026-12-30"}, 422),
    ({"status": "done", "remind_at": "2026-12-30T10:00"}, 409),
])
def test_invalid_task_edits_change_nothing(client, approve, patch, status):
    url = f"/api/tasks/{approve('test-summary')['id']}"
    before = client.get(url).json()
    assert client.patch(url, json=patch).status_code == status
    assert client.get(url).json() == before


def test_due_can_switch_kind_and_be_cleared(client, approve):
    url = f"/api/tasks/{approve('test-summary')['id']}"
    dated = client.patch(url, json={"due_date_local": "2027-01-05"}).json()
    assert (dated["due_at"], dated["due_date_local"]) == (None, "2027-01-05")
    cleared = client.patch(url, json={"due_at": None, "due_date_local": None}).json()
    assert (cleared["due_at"], cleared["due_date_local"]) == (None, None)


def test_filters_and_search(client, approve):
    approve("expense-receipts")  # due 27 December: overdue
    approve("slides-sometime")  # undated
    schedule = approve("community-day-sync", 0)  # due today at 18:00
    approve("test-summary")  # Thursday
    [quote] = [p for p in client.get("/api/proposals?status=pending").json()
               if p["owner_label"] == "Priya"]
    client.post(f"/api/proposals/{quote['id']}/approve", json={})
    assert titles(client, "overdue") == ["Submit travel receipts to the robotics club"]
    assert titles(client, "today") == [schedule["title"]]
    assert titles(client, "waiting") == ["Get the venue quote from Priya"]
    assert titles(client, "upcoming") == [
        "Get the venue quote from Priya", "Send revised test summary to Mira"]
    assert len(titles(client, "active")) == 5
    assert titles(client, "active")[-1] == "Look over Arjun's presentation slides"
    assert titles(client, "active", "REVISED") == ["Send revised test summary to Mira"]
    assert titles(client, "active", "%") == []


def test_activity_never_contains_message_text(client, approve):
    task = approve("test-summary")
    client.patch(f"/api/tasks/{task['id']}", json={"title": "Private words", "status": "done"})
    log = client.get("/api/activity").json()
    assert [e["action"] for e in log] == [
        "task_edited", "task_completed", "task_created", "analysis_finished", "source_saved"]
    assert "Private words" not in str([e["metadata"] for e in log])
    assert client.get("/api/activity?limit=1&offset=4").json() == log[4:]
