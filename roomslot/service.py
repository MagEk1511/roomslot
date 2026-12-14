"""Application operations and their storage requirements."""

from collections.abc import Iterable
from contextlib import AbstractContextManager
from datetime import datetime
from typing import Protocol

from roomslot.domain import (
    Booking,
    BookingConflict,
    InvalidHolder,
    Period,
    UnknownBooking,
    require_resource,
)


class BookingWriter(Protocol):
    def active_periods(self, resource_id: str) -> Iterable[Period]: ...

    def add(self, resource_id: str, holder: str, period: Period) -> Booking: ...


class BookingRepository(Protocol):
    def write(self) -> AbstractContextManager[BookingWriter]: ...

    def list(self, resource_id: str | None) -> list[Booking]: ...

    def cancel(self, booking_id: int) -> bool: ...


class BookingService:
    def __init__(self, repository: BookingRepository) -> None:
        self.repository = repository

    def reserve(
        self, resource_id: str, holder: str, starts_at: datetime, ends_at: datetime
    ) -> Booking:
        require_resource(resource_id)
        period = Period(starts_at, ends_at)
        holder = holder.strip()
        if not 1 <= len(holder) <= 80:
            raise InvalidHolder("Имя должно содержать от 1 до 80 символов")

        with self.repository.write() as writer:
            if any(period.overlaps(existing) for existing in writer.active_periods(resource_id)):
                raise BookingConflict("Ресурс уже занят")
            return writer.add(resource_id, holder, period)

    def list(self, resource_id: str | None) -> list[Booking]:
        if resource_id is not None:
            require_resource(resource_id)
        return self.repository.list(resource_id)

    def cancel(self, booking_id: int) -> None:
        if not self.repository.cancel(booking_id):
            raise UnknownBooking("Бронь не найдена")
