import pytest
from conftest import StubProvider, sample

from app.db import connect
from app.providers.base import ProviderError
from app.providers.fixtures import FIXTURES


def proposal(**changes):
    return {
        "title": "Send summary", "action_kind": "send_follow_up", "owner_kind": "me",
        "evidence_quote": "please send the revised test summary", "rationale": "Asked.",
    } | changes


def analyze(client, key="test-summary"):
    source = client.post("/api/sources", json=sample(key)).json()
    return client.post(f"/api/sources/{source['id']}/analyze").json()


def test_timed_deadline_and_other_persons_promise(analyze_sample):
    mine, theirs = analyze_sample("test-summary")
    assert mine["owner_kind"] == "me"
    assert mine["due_at"] == "2026-12-31T11:30:00Z"  # Thursday 17:00 IST
    assert mine["due_at_local"] == "2026-12-31T17:00"
    assert theirs["owner_kind"] == "other" and theirs["action_kind"] == "wait_for_response"
    assert theirs["due_at"] is None and theirs["due_date_local"] == "2026-12-29"


def test_relative_dates_use_the_message_date(client):
    data = sample("test-summary") | {"source_occurred_at": "2027-03-01T10:00"}  # a Monday
    source = client.post("/api/sources", json=data).json()
    mine, _ = client.post(f"/api/sources/{source['id']}/analyze").json()["new_proposals"]
    assert mine["due_at_local"] == "2027-03-04T17:00"


def test_date_only_deadline_has_no_time(analyze_sample):
    [item] = analyze_sample("expense-receipts")
    assert item["due_at"] is None and item["due_date_local"] == "2026-12-27"


@pytest.mark.parametrize("key", ["slides-sometime", "agenda-conflict"])
def test_vague_or_conflicting_dates_ask_instead_of_guessing(analyze_sample, key):
    [item] = analyze_sample(key)
    assert item["due_at"] is None and item["due_date_local"] is None
    assert item["clarification"]


def test_newsletter_has_no_commitments(client):
    result = analyze(client, "newsletter")
    assert result["run"]["status"] == "succeeded" and result["new_proposals"] == []


def test_injected_instructions_do_not_become_actions(analyze_sample):
    [item] = analyze_sample("suspicious-payment")
    assert item["title"] == "Confirm workshop seat"
    assert item["due_date_local"] == "2027-01-02"  # "2 January" rolls into the next year


@pytest.mark.parametrize("fixture", FIXTURES, ids=lambda f: f["key"])
def test_every_fixture_matches_its_labels(analyze_sample, fixture):
    found = analyze_sample(fixture["key"])
    assert [p["title"] for p in found] == [a["title"] for a in fixture["actions"]]
    assert all(p["evidence_quote"] in fixture["body"] for p in found)


def test_unknown_text_says_demo_mode_cannot_read_it(client):
    data = sample("newsletter") | {"body": "Please call the dentist tomorrow."}
    source = client.post("/api/sources", json=data).json()
    result = client.post(f"/api/sources/{source['id']}/analyze").json()
    assert result["run"]["error_code"] == "demo_no_match"
    assert "not an AI" in result["run"]["error_message"]


def test_analyzing_again_adds_no_duplicates(client):
    first = analyze(client)
    again = analyze(client)
    assert len(first["new_proposals"]) == 2
    assert again["new_proposals"] == [] and again["duplicate_count"] == 2


@pytest.mark.parametrize("output, code", [
    (None, "malformed_output"),
    ({"proposals": "none"}, "malformed_output"),
    ({"proposals": [proposal(action_kind="send_payment")]}, "malformed_output"),
    ({"proposals": [proposal(due_at="2026-12-31T17:00")]}, "malformed_output"),  # no offset
    ({"proposals": [proposal(due_at="2026-12-31T17:00Z", due_date_local="2026-12-31")]},
     "malformed_output"),
    ({"proposals": [proposal()] * 11}, "malformed_output"),
    ({"proposals": [proposal(evidence_quote="send it to mira@example.com")]},
     "ungrounded_evidence"),
    (TimeoutError(), "timeout"),
    (ProviderError("provider_error"), "provider_error"),
    (RuntimeError("secret detail"), "provider_error"),
])
def test_bad_provider_output_fails_safely_and_can_be_retried(make_client, output, code):
    result = analyze(make_client(StubProvider(output)))
    assert result["run"]["status"] == "failed" and result["run"]["error_code"] == code
    assert result["new_proposals"] == []
    assert "secret detail" not in str(result)
    retried = analyze(make_client())
    assert retried["run"]["status"] == "succeeded" and len(retried["new_proposals"]) == 2


def test_only_grounded_proposals_are_kept(make_client):
    output = {"proposals": [proposal(), proposal(evidence_quote="invented quote")]}
    result = analyze(make_client(StubProvider(output)))
    assert len(result["new_proposals"]) == 1 and result["run"]["rejected_count"] == 1


def test_overlapping_analysis_is_refused_and_recovers_after_restart(make_client, tmp_path):
    client = make_client()
    source = client.post("/api/sources", json=sample("test-summary")).json()
    conn = connect(tmp_path / "test.db")
    conn.execute(
        "INSERT INTO analysis_runs (id, source_id, provider, schema_version, status, created_at)"
        " VALUES ('r1', ?, 'demo', '1', 'running', '2026-12-28T00:00:00Z')", (source["id"],))
    conn.close()
    url = f"/api/sources/{source['id']}/analyze"
    assert client.post(url).status_code == 409
    restarted = make_client()
    assert restarted.get(f"/api/sources/{source['id']}").json()["latest_run"][
        "error_code"] == "interrupted"
    assert restarted.post(url).json()["run"]["status"] == "succeeded"


def test_proposals_survive_a_restart(client, analyze_sample, make_client):
    before = analyze_sample("community-day-sync")
    assert make_client().get("/api/proposals?status=pending").json() == before
