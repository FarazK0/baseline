import pytest
from app import app


@pytest.fixture
def client():
    app.testing = True
    with app.test_client() as c:
        yield c


def test_valid_item_accepted(client):
    resp = client.post("/items", json={"name": "widget", "quantity": 5})
    assert resp.status_code == 201


def test_missing_name_rejected(client):
    resp = client.post("/items", json={"quantity": 5})
    assert resp.status_code == 400
    assert resp.get_json() == {"error": "invalid input"}


def test_missing_quantity_rejected(client):
    resp = client.post("/items", json={"name": "widget"})
    assert resp.status_code == 400
    assert resp.get_json() == {"error": "invalid input"}


def test_wrong_type_quantity_rejected(client):
    resp = client.post("/items", json={"name": "widget", "quantity": "five"})
    assert resp.status_code == 400
    assert resp.get_json() == {"error": "invalid input"}
