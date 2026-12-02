"""API tests. They run against a real PostgreSQL (a service container in CI, compose locally)."""

from dataclasses import replace

import pytest
from fastapi.testclient import TestClient
from psycopg_pool import PoolTimeout

from app import db, main
from app.main import app


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        db.ensure_schema()
        with db._pool.connection() as conn:
            conn.execute("TRUNCATE orders RESTART IDENTITY")
        yield c


def test_healthz_does_not_need_the_database(client):
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"
    assert "X-Served-By" in r.headers


def test_readyz_when_database_is_up(client):
    r = client.get("/readyz")
    assert r.status_code == 200
    assert r.json()["status"] == "ready"


def test_order_page_is_served(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "LunchLine" in r.text
    assert "X-Served-By" in r.headers


def test_menu_lists_items_and_slots(client):
    body = client.get("/api/menu").json()
    assert "borscht" in body["items"]
    assert "12:30" in body["pickup_slots"]


def test_place_and_fetch_order(client):
    r = client.post("/api/orders", json={"student_id": "s2024017", "item": "borscht", "pickup_slot": "12:30"})
    assert r.status_code == 201
    order = r.json()
    assert order["status"] == "placed"
    assert r.headers["Location"] == f"/api/orders/{order['id']}"

    fetched = client.get(f"/api/orders/{order['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["item"] == "borscht"


def test_item_must_be_on_the_menu(client):
    r = client.post("/api/orders", json={"student_id": "s2024017", "item": "pizza", "pickup_slot": "12:30"})
    assert r.status_code == 422


def test_pickup_slot_must_exist(client):
    r = client.post("/api/orders", json={"student_id": "s2024017", "item": "borscht", "pickup_slot": "03:00"})
    assert r.status_code == 422


def test_unknown_order_is_404(client):
    assert client.get("/api/orders/999999").status_code == 404


def test_database_outage_is_503_not_500(client, monkeypatch):
    def unavailable(*_):
        raise PoolTimeout("couldn't get a connection after 3.00 sec")

    monkeypatch.setattr(db, "get_order", unavailable)
    r = client.get("/api/orders/1")
    assert r.status_code == 503
    assert r.headers["Retry-After"] == "5"


def test_full_pickup_slot_is_rejected(client, monkeypatch):
    # The kitchen can only prepare so many meals for one pickup time.
    monkeypatch.setattr(main, "settings", replace(main.settings, slot_capacity=2))
    order = {"student_id": "s2024099", "item": "varenyky", "pickup_slot": "13:30"}
    assert client.post("/api/orders", json=order).status_code == 201
    assert client.post("/api/orders", json=order).status_code == 201
    r = client.post("/api/orders", json=order)
    assert r.status_code == 409
    assert "13:30" in r.json()["detail"]
