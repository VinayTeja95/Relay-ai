import pytest


def groups(client):
    """{group: [titles]} for the non-empty task groups."""
    data = client.get("/api/attention").json()
    data.pop("to_review")
    return {name: [t["title"] for t in tasks] for name, tasks in data.items() if tasks}


@pytest.fixture
def task_url(client, approve):
    """An undated task, so only its reminder can put it in the attention view."""
    return f"/api/tasks/{approve('slides-sometime')['id']}"


SLIDES = {"reminders": ["Look over Arjun's presentation slides"]}


def test_reminder_appears_snoozes_and_returns(client, clock, task_url):
    client.patch(task_url, json={"remind_at": "2026-12-28T13:00"})  # one hour ahead, local
    clock.advance(minutes=59)
    assert groups(client) == {}
    clock.advance(minutes=1)
    assert groups(client) == SLIDES
    snoozed = client.post(f"{task_url}/snooze", json={"remind_at": "2026-12-28T15:00"})
    assert snoozed.status_code == 200 and groups(client) == {}
    clock.advance(hours=2)
    assert groups(client) == SLIDES


def test_acknowledge_is_idempotent_and_snooze_reactivates(client, clock, task_url):
    ack = f"{task_url}/acknowledge-reminder"
    assert client.post(ack).status_code == 409  # no reminder yet
    client.patch(task_url, json={"remind_at": "2026-12-28T13:00"})
    assert client.post(ack).status_code == 409  # not due yet
    clock.advance(hours=1)
    first = client.post(ack).json()
    clock.advance(minutes=5)
    assert client.post(ack).json() == first
    assert groups(client) == {}
    client.post(f"{task_url}/snooze", json={"remind_at": "2026-12-28T14:00"})
    clock.advance(hours=1)
    assert groups(client) == SLIDES


def test_completion_suppresses_reminders_after_restart_too(client, clock, task_url, make_client):
    client.patch(task_url, json={"remind_at": "2026-12-28T13:00"})
    clock.advance(hours=1)
    client.patch(task_url, json={"status": "done"})
    assert groups(client) == groups(make_client()) == {}
    later = {"remind_at": "2026-12-29T13:00"}
    assert client.post(f"{task_url}/snooze", json=later).status_code == 409


@pytest.mark.parametrize("when", ["2026-12-28T12:00", "2026-12-28T06:30:00Z", "2020-01-01T00:00"])
def test_snooze_must_be_in_the_future(client, task_url, when):
    assert client.post(f"{task_url}/snooze", json={"remind_at": when}).status_code == 422


def test_timed_deadline_becomes_overdue_at_that_instant(client, clock, approve):
    approve("community-day-sync")  # today 18:00 local
    clock.advance(hours=6)
    assert list(groups(client)) == ["today"]
    clock.advance(seconds=1)
    assert list(groups(client)) == ["overdue"]


def test_date_only_deadline_lasts_the_whole_local_day(client, clock, approve):
    task = approve("test-summary")
    client.patch(f"/api/tasks/{task['id']}", json={"due_date_local": "2026-12-28"})
    clock.advance(hours=11, minutes=59)  # 23:59 in Kolkata
    assert list(groups(client)) == ["today"]
    clock.advance(minutes=1)  # midnight in Kolkata, still the 28th in UTC
    assert list(groups(client)) == ["overdue"]


def test_waiting_and_review_groups(client, approve):
    approve("test-summary", 1)
    assert list(groups(client)) == ["waiting"]
    assert len(client.get("/api/attention").json()["to_review"]) == 1


def test_demo_clock_moves_and_resets(client, make_client):
    client.post("/api/demo/load")
    assert client.get("/api/settings").json()["now"] == "2026-12-28T06:30:00Z"
    client.post("/api/demo/clock", json={"advance_minutes": 60})
    client.post("/api/demo/clock", json={"advance_minutes": 60})
    settings = make_client().get("/api/settings").json()  # survives a restart
    assert settings["now"] == "2026-12-28T08:30:00Z" and settings["demo_clock"] is True
    client.post("/api/demo/clock", json={"advance_minutes": None})
    assert client.get("/api/settings").json()["demo_clock"] is False
    remote = make_client(local_mode=False)
    assert remote.post("/api/demo/clock", json={"advance_minutes": 60}).status_code == 403


def test_demo_clock_never_lands_before_its_target(client, clock):
    clock.advance(seconds=0.6)  # a real clock is almost never on a whole second
    client.post("/api/demo/load")
    assert client.get("/api/settings").json()["now"] == "2026-12-28T06:30:00Z"


def test_loading_samples_is_logged_at_demo_time(client, clock):
    clock.advance(days=-2)
    client.post("/api/demo/load")
    log = client.get("/api/activity").json()
    assert {e["created_at"] for e in log} == {"2026-12-28T06:30:00Z"}


def test_timezone_preference(client):
    assert client.get("/api/settings").json()["timezone"] is None
    client.patch("/api/settings", json={"timezone": "UTC"})
    client.patch("/api/settings", json={"timezone": "Asia/Kolkata"})
    assert client.get("/api/settings").json()["timezone"] == "Asia/Kolkata"
    assert client.patch("/api/settings", json={"timezone": "Nope"}).status_code == 422


def test_erase_needs_confirmation_and_removes_everything(client, approve, make_client, tmp_path):
    client.post("/api/demo/load")
    task = approve("test-summary")
    client.post(f"/api/tasks/{task['id']}/drafts")
    for body in ({}, {"confirm": "yes"}):
        assert client.post("/api/local/reset", json=body).status_code == 422
    confirm = {"confirm": "ERASE"}
    assert make_client(local_mode=False).post("/api/local/reset", json=confirm).status_code == 403
    assert client.get("/api/sources").json()
    assert client.post("/api/local/reset", json=confirm).json() == {"erased": True}
    for path in ("sources", "proposals", "tasks", "activity"):
        assert client.get(f"/api/{path}").json() == []
    assert b"revised test summary" not in (tmp_path / "test.db").read_bytes()
    assert client.post("/api/demo/load").status_code == 200
