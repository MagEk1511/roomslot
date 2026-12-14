"""REST API for rooms and equipment bookings."""

import os
import sqlite3
from contextlib import closing
from datetime import datetime
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Response
from pydantic import AwareDatetime, BaseModel, Field

RESOURCES = (
    {"id": "room-201", "name": "Аудитория 201", "kind": "room"},
    {"id": "lab-305", "name": "Лаборатория 305", "kind": "lab"},
    {"id": "projector-1", "name": "Проектор 1", "kind": "equipment"},
)


class BookingRequest(BaseModel):
    resource_id: str
    holder: Annotated[str, Field(min_length=1, max_length=80)]
    starts_at: AwareDatetime
    ends_at: AwareDatetime


class Scheduler:
    def __init__(self, database: Path):
        self.database = database
        self.resources = RESOURCES
        with closing(self.connect()) as connection:
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS bookings (
                    id INTEGER PRIMARY KEY,
                    resource_id TEXT NOT NULL,
                    holder TEXT NOT NULL,
                    starts_at TEXT NOT NULL,
                    ends_at TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'active'
                )
                """
            )

    def connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.database)
        connection.row_factory = sqlite3.Row
        return connection

    def list_resources(self) -> tuple[dict[str, str], ...]:
        return self.resources

    def create(self, request: BookingRequest) -> dict:
        if not any(resource["id"] == request.resource_id for resource in self.resources):
            raise HTTPException(404, "Ресурс не найден")
        if request.starts_at >= request.ends_at:
            raise HTTPException(422, "Конец должен быть позже начала")

        with closing(self.connect()) as connection, connection:
            existing = connection.execute(
                "SELECT starts_at, ends_at FROM bookings WHERE resource_id = ? AND status = 'active'",
                (request.resource_id,),
            )
            for booking in existing:
                starts_at = datetime.fromisoformat(booking["starts_at"])
                ends_at = datetime.fromisoformat(booking["ends_at"])
                if request.starts_at < ends_at and starts_at < request.ends_at:
                    raise HTTPException(409, "Ресурс уже занят")

            values = (
                request.resource_id,
                request.holder,
                request.starts_at.isoformat(),
                request.ends_at.isoformat(),
            )
            cursor = connection.execute(
                "INSERT INTO bookings (resource_id, holder, starts_at, ends_at) VALUES (?, ?, ?, ?)",
                values,
            )
            row = connection.execute(
                "SELECT * FROM bookings WHERE id = ?", (cursor.lastrowid,)
            ).fetchone()
            return dict(row)

    def list_bookings(self, resource_id: str | None) -> list[dict]:
        query = "SELECT * FROM bookings"
        parameters = ()
        if resource_id is not None:
            query += " WHERE resource_id = ?"
            parameters = (resource_id,)
        with closing(self.connect()) as connection:
            rows = connection.execute(query + " ORDER BY starts_at, id", parameters)
            return [dict(row) for row in rows]

    def cancel(self, booking_id: int) -> None:
        with closing(self.connect()) as connection, connection:
            result = connection.execute(
                "UPDATE bookings SET status = 'cancelled' WHERE id = ?", (booking_id,)
            )
            if result.rowcount == 0:
                raise HTTPException(404, "Бронь не найдена")


def create_app(database: Path | None = None) -> FastAPI:
    scheduler = Scheduler(database or Path(os.environ.get("ROOMSLOT_DB", "roomslot.sqlite3")))
    app = FastAPI(title="RoomSlot", description="Бронирование ресурсов университета")

    @app.get("/resources")
    def list_resources() -> tuple[dict[str, str], ...]:
        return scheduler.list_resources()

    @app.get("/bookings")
    def list_bookings(resource_id: str | None = None) -> list[dict]:
        return scheduler.list_bookings(resource_id)

    @app.post("/bookings", status_code=201)
    def create_booking(request: BookingRequest) -> dict:
        return scheduler.create(request)

    @app.delete("/bookings/{booking_id}", status_code=204)
    def cancel_booking(booking_id: int) -> Response:
        scheduler.cancel(booking_id)
        return Response(status_code=204)

    return app
