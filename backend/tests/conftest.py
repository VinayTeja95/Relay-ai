from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.providers.base import ProviderResult
from app.providers.fixtures import FIXTURES


class TestClock:
    """A clock that only moves when a test moves it."""

    __test__ = False

    def __init__(self):
        self.now = datetime(2026, 12, 28, 6, 30, tzinfo=UTC)  # Monday 12:00 in Kolkata

    def __call__(self):
        return self.now

    def advance(self, **delta):
        self.now += timedelta(**delta)


class StubProvider:
    """Returns (or raises) whatever a test asks for."""

    name = "stub"
    is_ai = False

    def __init__(self, result):
        self.result = result

    def extract(self, source, tools=None):
        if isinstance(self.result, Exception):
            raise self.result
        return ProviderResult(self.result)

    draft = extract
    ask = extract


@pytest.fixture
def clock():
    return TestClock()


@pytest.fixture
def make_client(tmp_path, clock):
    """Calling it twice in one test simulates restarting the app on the same database."""

    def make(provider=None, mode="mock", **settings):
        config = Settings(db_path=tmp_path / "test.db", provider=mode, **settings)
        app = create_app(config, provider=provider, clock=clock)
        client = TestClient(app, base_url="http://127.0.0.1")
        client.headers["content-type"] = "application/json"
        return client

    return make


@pytest.fixture
def client(make_client):
    return make_client()


@pytest.fixture
def approve(client, analyze_sample):
    """Analyze a sample and approve one of its proposals; returns the task."""

    def run(key, index=0):
        proposal = analyze_sample(key)[index]
        url = f"/api/proposals/{proposal['id']}/approve"
        return client.post(url, json={"confirm_incomplete": True}).json()

    return run


def sample(key):
    item = next(f for f in FIXTURES if f["key"] == key)
    return {
        "kind": item["kind"], "title": item["title"], "body": item["body"],
        "source_occurred_at": item["received"], "source_timezone": "Asia/Kolkata",
    }


@pytest.fixture
def analyze_sample(client):
    """Save and analyze a sample; returns its proposals."""

    def run(key):
        source = client.post("/api/sources", json=sample(key)).json()
        return client.post(f"/api/sources/{source['id']}/analyze").json()["new_proposals"]

    return run
