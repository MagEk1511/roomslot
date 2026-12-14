"""REST API for rooms and equipment bookings."""

import os
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AwareDatetime, BaseModel

from roomslot.domain import (
    RESOURCES,
    Booking,
    BookingConflict,
    BookingError,
    BookingStatus,
    InvalidHolder,
    InvalidPeriod,
    Resource,
    UnknownBooking,
    UnknownResource,
)
from roomslot.service import BookingService
from roomslot.storage import SQLiteBookingRepository

ERROR_STATUS = {
    BookingConflict: 409,
    InvalidHolder: 422,
    InvalidPeriod: 422,
    UnknownBooking: 404,
    UnknownResource: 404,
}
WEB_ROOT = Path(__file__).with_name("web")


class BookingRequest(BaseModel):
    resource_id: str
    holder: str
    starts_at: AwareDatetime
    ends_at: AwareDatetime


class BookingView(BaseModel):
    id: int
    resource_id: str
    holder: str
    starts_at: str
    ends_at: str
    status: BookingStatus

    @classmethod
    def from_booking(cls, booking: Booking) -> "BookingView":
        return cls(
            id=booking.id,
            resource_id=booking.resource_id,
            holder=booking.holder,
            starts_at=booking.period.starts_at.isoformat(),
            ends_at=booking.period.ends_at.isoformat(),
            status=booking.status,
        )


async def handle_booking_error(_request: Request, error: BookingError) -> JSONResponse:
    return JSONResponse({"detail": str(error)}, status_code=ERROR_STATUS[type(error)])


def create_app(database: Path | None = None) -> FastAPI:
    database = database or Path(os.environ.get("ROOMSLOT_DB", "roomslot.sqlite3"))
    service = BookingService(SQLiteBookingRepository(database))
    app = FastAPI(title="RoomSlot", description="Бронирование ресурсов университета")
    app.add_exception_handler(BookingError, handle_booking_error)
    app.mount("/assets", StaticFiles(directory=WEB_ROOT), name="assets")

    @app.get("/", include_in_schema=False)
    def dashboard() -> FileResponse:
        return FileResponse(WEB_ROOT / "index.html")

    @app.get("/resources")
    def list_resources() -> tuple[Resource, ...]:
        return RESOURCES

    @app.get("/bookings")
    def list_bookings(resource_id: str | None = None) -> list[BookingView]:
        return [BookingView.from_booking(booking) for booking in service.list(resource_id)]

    @app.post("/bookings", status_code=201)
    def create_booking(request: BookingRequest) -> BookingView:
        booking = service.reserve(
            request.resource_id, request.holder, request.starts_at, request.ends_at
        )
        return BookingView.from_booking(booking)

    @app.delete("/bookings/{booking_id}", status_code=204)
    def cancel_booking(booking_id: int) -> Response:
        service.cancel(booking_id)
        return Response(status_code=204)

    return app
