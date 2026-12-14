"""SQLite adapter for the booking repository."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path

from roomslot.domain import Booking, BookingStatus, Period

SCHEMA = """
CREATE TABLE IF NOT EXISTS bookings (
    id INTEGER PRIMARY KEY,
    resource_id TEXT NOT NULL,
    holder TEXT NOT NULL,
    starts_at TEXT NOT NULL,
    ends_at TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'active'
);
CREATE INDEX IF NOT EXISTS bookings_resource_status ON bookings(resource_id, status);
"""


def period_from_row(row: sqlite3.Row) -> Period:
    return Period(datetime.fromisoformat(row["starts_at"]), datetime.fromisoformat(row["ends_at"]))


def booking_from_row(row: sqlite3.Row) -> Booking:
    return Booking(
        id=row["id"],
        resource_id=row["resource_id"],
        holder=row["holder"],
        period=period_from_row(row),
        status=BookingStatus(row["status"]),
    )


class SQLiteBookingWriter:
    def __init__(self, connection: sqlite3.Connection) -> None:
        self.connection = connection

    def active_periods(self, resource_id: str) -> Iterator[Period]:
        rows = self.connection.execute(
            "SELECT starts_at, ends_at FROM bookings WHERE resource_id = ? AND status = 'active'",
            (resource_id,),
        )
        return (period_from_row(row) for row in rows)

    def add(self, resource_id: str, holder: str, period: Period) -> Booking:
        result = self.connection.execute(
            "INSERT INTO bookings (resource_id, holder, starts_at, ends_at) VALUES (?, ?, ?, ?)",
            (resource_id, holder, period.starts_at.isoformat(), period.ends_at.isoformat()),
        )
        return Booking(result.lastrowid, resource_id, holder, period, BookingStatus.ACTIVE)


class SQLiteBookingRepository:
    def __init__(self, database: Path) -> None:
        self.database = database
        with closing(self.connect()) as connection:
            connection.executescript(SCHEMA)

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database)
        connection.row_factory = sqlite3.Row
        return connection

    @contextmanager
    def write(self) -> Iterator[SQLiteBookingWriter]:
        with closing(self.connect()) as connection, connection:
            # Acquire the write lock before reading active bookings.
            connection.execute("BEGIN IMMEDIATE")
            yield SQLiteBookingWriter(connection)

    def list(self, resource_id: str | None) -> list[Booking]:
        query = "SELECT * FROM bookings"
        parameters = ()
        if resource_id is not None:
            query += " WHERE resource_id = ?"
            parameters = (resource_id,)
        with closing(self.connect()) as connection:
            bookings = [booking_from_row(row) for row in connection.execute(query, parameters)]
        return sorted(bookings, key=lambda booking: (booking.period.starts_at, booking.id))

    def cancel(self, booking_id: int) -> bool:
        with closing(self.connect()) as connection, connection:
            result = connection.execute(
                "UPDATE bookings SET status = 'cancelled' WHERE id = ?", (booking_id,)
            )
            return result.rowcount > 0
