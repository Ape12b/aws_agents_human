from datetime import datetime, timezone

import pytest
from test_api import client_for


def test_demo_blocks_reads_and_writes_after_cutoff(tmp_path, monkeypatch):
    monkeypatch.setenv("DEMO_EXPIRES_AT", "2000-01-01T00:00:00Z")
    client = client_for(tmp_path)
    for method, path in [("GET", "/projects"), ("POST", "/projects/intake"),
                         ("DELETE", "/projects/example"), ("GET", "/materials")]:
        response = client.request(method, path)
        assert response.status_code == 410
        assert response.headers["cache-control"] == "no-store"
    assert client.get("/health").status_code == 200


def test_demo_existing_client_expires_at_boundary(tmp_path, monkeypatch):
    import app.main as main
    monkeypatch.setenv("DEMO_EXPIRES_AT", "2026-09-17T04:00:00Z")
    class Clock(datetime):
        current = datetime(2026, 9, 17, 3, 59, 59, tzinfo=timezone.utc)
        @classmethod
        def now(cls, tz=None):
            return cls.current
    monkeypatch.setattr(main, "datetime", Clock)
    client = client_for(tmp_path)
    assert client.get("/projects").status_code == 200
    Clock.current = datetime(2026, 9, 17, 4, 0, tzinfo=timezone.utc)
    assert client.get("/projects").status_code == 410


@pytest.mark.parametrize("value", ["invalid", "2026-09-17T04:00:00"])
def test_invalid_demo_cutoff_rejected(tmp_path, monkeypatch, value):
    monkeypatch.setenv("DEMO_EXPIRES_AT", value)
    with pytest.raises(ValueError):
        client_for(tmp_path)


def test_owner_deployment_without_cutoff_unchanged(tmp_path, monkeypatch):
    monkeypatch.delenv("DEMO_EXPIRES_AT", raising=False)
    assert client_for(tmp_path).get("/projects").status_code == 200
