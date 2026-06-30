import os

import pytest
from app import app


@pytest.fixture(autouse=True)
def set_api_keys():
    os.environ["API_KEYS"] = "key-abc,key-xyz"
    yield
    del os.environ["API_KEYS"]


@pytest.fixture
def client():
    app.testing = True
    with app.test_client() as c:
        yield c


def test_health_exempt_from_auth(client):
    resp = client.get("/health")
    assert resp.status_code == 200


def test_data_blocked_without_key(client):
    resp = client.get("/data")
    assert resp.status_code == 401


def test_data_allowed_with_valid_key(client):
    resp = client.get("/data", headers={"X-API-Key": "key-abc"})
    assert resp.status_code == 200


def test_data_blocked_with_invalid_key(client):
    resp = client.get("/data", headers={"X-API-Key": "bad-key"})
    assert resp.status_code == 401


def test_admin_blocked_without_key(client):
    resp = client.get("/admin")
    assert resp.status_code == 401


def test_admin_allowed_with_valid_key(client):
    resp = client.get("/admin", headers={"X-API-Key": "key-xyz"})
    assert resp.status_code == 200
