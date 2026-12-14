"""Run these HTTP compatibility checks against either revision."""

import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from threading import Barrier, BrokenBarrierError

import pytest
from fastapi.testclient import TestClient

from roomslot.api import create_app


@pytest.fixture
def http(tmp_path):
    with TestClient(create_app(tmp_path / "contract.sqlite3")) as client:
        yield client


def payload(**changes):
    return {
        "resource_id": "room-201",
        "holder": "Анна",
        "starts_at": "2030-03-20T09:00:00+00:00",
        "ends_at": "2030-03-20T10:00:00+00:00",
        **changes,
    }


def test_parallel_requests_cannot_double_book(tmp_path, monkeypatch):
    inserts = Barrier(2)
    connect = sqlite3.connect

    class InterleavedConnection(sqlite3.Connection):
        def execute(self, sql, parameters=(), /):
            if sql.startswith("INSERT INTO bookings"):
                # Give another request time to finish its overlap check before either inserts.
                try:
                    inserts.wait(timeout=1)
                except BrokenBarrierError:
                    pass
            return super().execute(sql, parameters)

    def connect_with_barrier(database, **options):
        return connect(database, factory=InterleavedConnection, **options)

    monkeypatch.setattr(sqlite3, "connect", connect_with_barrier)
    app = create_app(tmp_path / "race.sqlite3")
    with TestClient(app) as first, TestClient(app) as second, ThreadPoolExecutor(2) as pool:
        first_response = pool.submit(first.post, "/bookings", json=payload())
        second_response = pool.submit(second.post, "/bookings", json=payload())
        statuses = sorted(
            [first_response.result().status_code, second_response.result().status_code]
        )
        assert statuses == [201, 409]
        assert len(first.get("/bookings").json()) == 1


def test_sorts_by_instant_across_timezones(http):
    later = http.post("/bookings", json=payload())
    earlier = http.post(
        "/bookings",
        json=payload(starts_at="2030-03-20T11:00:00+03:00", ends_at="2030-03-20T12:00:00+03:00"),
    )
    assert [later.status_code, earlier.status_code] == [201, 201]
    ids = [row["id"] for row in http.get("/bookings?resource_id=room-201").json()]
    assert ids == [earlier.json()["id"], later.json()["id"]]


def test_rejects_whitespace_holder(http):
    assert http.post("/bookings", json=payload(holder=" \t ")).status_code == 422


def test_rejects_unknown_filter(http):
    assert http.get("/bookings?resource_id=missing").status_code == 404


@pytest.mark.parametrize(
    "change,status_code",
    [
        ({"resource_id": "missing"}, 404),
        ({"starts_at": "2030-03-20T09:00:00"}, 422),
        ({"ends_at": "2030-03-20T09:00:00+00:00"}, 422),
        ({"ends_at": "2030-03-20T08:59:00+00:00"}, 422),
        ({"holder": "А" * 81}, 422),
    ],
)
def test_invalid_booking(http, change, status_code):
    assert http.post("/bookings", json=payload(**change)).status_code == status_code
    assert http.get("/bookings").json() == []


def test_accepts_name_at_limit_after_trimming(http):
    name = "А" * 80
    response = http.post("/bookings", json=payload(holder=f" {name} "))
    assert response.status_code == 201
    assert response.json()["holder"] == name


def test_different_resources_can_use_same_slot(http):
    assert http.post("/bookings", json=payload()).status_code == 201
    assert http.post("/bookings", json=payload(resource_id="projector-1")).status_code == 201


def test_overlap_normalizes_offsets(http):
    assert http.post("/bookings", json=payload()).status_code == 201
    shifted = payload(
        starts_at="2030-03-20T12:15:00+03:00",
        ends_at="2030-03-20T12:45:00+03:00",
    )
    assert http.post("/bookings", json=shifted).status_code == 409


def test_cancel_missing_booking(http):
    assert http.delete("/bookings/999").status_code == 404


def test_reads_existing_sqlite_and_persists_after_reopen(tmp_path):
    database = tmp_path / "existing.sqlite3"
    with closing(sqlite3.connect(database)) as connection, connection:
        connection.executescript(
            """
            CREATE TABLE bookings (
                id INTEGER PRIMARY KEY,
                resource_id TEXT NOT NULL,
                holder TEXT NOT NULL,
                starts_at TEXT NOT NULL,
                ends_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'active'
            );
            INSERT INTO bookings VALUES
              (9, 'room-201', ' Анна ', '2030-03-20T12:00:00+03:00',
               '2030-03-20T13:00:00+03:00', 'active');
            """
        )
    with TestClient(create_app(database)) as first:
        saved = first.get("/bookings").json()[0]
        assert saved == {
            "id": 9,
            "resource_id": "room-201",
            "holder": " Анна ",
            "starts_at": "2030-03-20T12:00:00+03:00",
            "ends_at": "2030-03-20T13:00:00+03:00",
            "status": "active",
        }
        assert first.delete("/bookings/9").status_code == 204
    with TestClient(create_app(database)) as second:
        assert second.get("/bookings").json()[0]["status"] == "cancelled"
        assert second.post("/bookings", json=payload()).status_code == 201
