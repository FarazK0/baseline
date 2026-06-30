import pytest
from app import app


@pytest.fixture
def client():
    app.testing = True
    with app.test_client() as c:
        yield c


def test_cors_header_on_data(client):
    resp = client.get("/data")
    assert resp.headers.get("Access-Control-Allow-Origin") == "*"


def test_cors_header_on_health(client):
    resp = client.get("/health")
    assert resp.headers.get("Access-Control-Allow-Origin") == "*"


def test_cors_header_on_items(client):
    resp = client.get("/items")
    assert resp.headers.get("Access-Control-Allow-Origin") == "*"


def test_preflight_returns_success(client):
    resp = client.options(
        "/data",
        headers={
            "Origin": "http://example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert resp.status_code in (200, 204)


def test_preflight_includes_cors_header(client):
    resp = client.options(
        "/data",
        headers={
            "Origin": "http://example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert resp.headers.get("Access-Control-Allow-Origin") == "*"
