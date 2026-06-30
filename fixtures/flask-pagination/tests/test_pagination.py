import pytest
from app import app


@pytest.fixture
def client():
    app.testing = True
    with app.test_client() as c:
        yield c


def test_no_params_returns_first_page(client):
    resp = client.get("/items")
    data = resp.get_json()
    assert resp.status_code == 200
    assert len(data["items"]) <= 10


def test_limit_restricts_result_count(client):
    resp = client.get("/items?limit=3")
    data = resp.get_json()
    assert len(data["items"]) == 3


def test_offset_skips_items(client):
    resp = client.get("/items?limit=3&offset=5")
    data = resp.get_json()
    assert data["items"][0]["id"] == 6


def test_response_includes_metadata(client):
    resp = client.get("/items?limit=3&offset=2")
    data = resp.get_json()
    assert data["total"] == 10
    assert data["limit"] == 3
    assert data["offset"] == 2


def test_offset_beyond_end_returns_empty(client):
    resp = client.get("/items?limit=5&offset=20")
    data = resp.get_json()
    assert data["items"] == []
    assert data["total"] == 10


def test_limit_larger_than_collection(client):
    resp = client.get("/items?limit=100")
    data = resp.get_json()
    assert len(data["items"]) == 10
    assert data["total"] == 10
