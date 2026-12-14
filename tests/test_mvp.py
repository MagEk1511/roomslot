from fastapi.testclient import TestClient
from pytest import fixture

from roomslot.api import create_app


@fixture
def client(tmp_path):
    with TestClient(create_app(tmp_path / "test.sqlite3")) as test_client:
        yield test_client


def booking(
    resource_id="room-201",
    starts_at="2030-03-20T09:00:00+00:00",
    ends_at="2030-03-20T10:00:00+00:00",
):
    return {
        "resource_id": resource_id,
        "holder": "Анна",
        "starts_at": starts_at,
        "ends_at": ends_at,
    }


def test_catalog(client):
    response = client.get("/resources")
    assert response.status_code == 200
    assert {resource["kind"] for resource in response.json()} == {"room", "lab", "equipment"}


def test_book_and_filter(client):
    response = client.post("/bookings", json=booking())
    assert response.status_code == 201
    assert response.json()["status"] == "active"
    assert client.get("/bookings?resource_id=room-201").json() == [response.json()]
    assert client.get("/bookings?resource_id=lab-305").json() == []


def test_overlapping_active_booking_is_rejected(client):
    assert client.post("/bookings", json=booking()).status_code == 201
    assert client.post("/bookings", json=booking()).status_code == 409


def test_cancellation_releases_time(client):
    created = client.post("/bookings", json=booking()).json()
    path = f"/bookings/{created['id']}"
    assert client.delete(path).status_code == 204
    assert client.delete(path).status_code == 204
    assert client.get("/bookings").json()[0]["status"] == "cancelled"
    assert client.post("/bookings", json=booking()).status_code == 201
