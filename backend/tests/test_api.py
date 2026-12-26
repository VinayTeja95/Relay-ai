import pytest
from conftest import sample


def test_health(client):
    body = client.get("/api/health").json()
    assert body["status"] == "ok"
    assert body["provider"] == "mock" and body["provider_is_ai"] is False


def test_exact_replay_returns_the_same_source(client):
    first = client.post("/api/sources", json=sample("newsletter"))
    replay = sample("newsletter")
    replay["body"] = "\n" + replay["body"] + "\r\n"
    second = client.post("/api/sources", json=replay)
    assert (first.status_code, second.status_code) == (201, 200)
    assert first.json()["id"] == second.json()["id"]
    assert len(client.get("/api/sources").json()) == 1


def test_changed_text_is_a_new_source(client):
    client.post("/api/sources", json=sample("newsletter"))
    changed = sample("newsletter") | {"body": "FYI something else"}
    assert client.post("/api/sources", json=changed).status_code == 201


@pytest.mark.parametrize("change", [
    {"body": "   \n "}, {"body": "x" * 20_001}, {"title": " "}, {"kind": "fax"},
    {"source_timezone": "Mars/Base"}, {"source_occurred_at": "yesterday"}, {"unknown": 1},
])
def test_bad_source_is_rejected_and_not_saved(client, change):
    response = client.post("/api/sources", json=sample("newsletter") | change)
    assert response.status_code == 422
    assert response.json()["error"]["message"]
    assert client.get("/api/sources").json() == []


def test_local_time_is_stored_as_utc(client):
    saved = client.post("/api/sources", json=sample("test-summary")).json()
    assert saved["source_occurred_at"] == "2026-12-28T04:30:00Z"  # 10:00 IST


def test_missing_source_is_404(client):
    assert client.get("/api/sources/nope").status_code == 404
    assert client.post("/api/sources/nope/analyze").status_code == 404


def test_other_websites_cannot_change_data(client):
    data = sample("newsletter")
    foreign = client.post("/api/sources", json=data, headers={"origin": "https://evil.example"})
    form = client.post("/api/sources", content="a=b", headers={"content-type": "text/plain"})
    rebound = client.get("/api/sources", headers={"host": "evil.example"})
    assert [foreign.status_code, form.status_code, rebound.status_code] == [403, 415, 400]
    local = client.post("/api/sources", json=data, headers={"origin": "http://127.0.0.1:5173"})
    assert local.status_code == 201


def test_demo_load_is_idempotent_and_local_only(client, make_client):
    first = client.post("/api/demo/load").json()
    pending = client.get("/api/proposals?status=pending").json()
    second = client.post("/api/demo/load").json()
    assert [s["id"] for s in first] == [s["id"] for s in second]
    assert client.get("/api/proposals?status=pending").json() == pending
    assert make_client(local_mode=False).post("/api/demo/load").status_code == 403
