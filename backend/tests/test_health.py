import pytest
from fastapi.testclient import TestClient

from app import database
from app.main import app


@pytest.mark.parametrize("up,code,state", [(True, 200, "up"), (False, 503, "down")])
def test_health(monkeypatch, up, code, state):
    monkeypatch.setattr(database, "database_is_up", lambda: up)
    response = TestClient(app).get("/api/v1/health")
    assert response.status_code == code
    assert response.json()["database"] == state
