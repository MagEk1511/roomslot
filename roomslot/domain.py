"""Shared types and booking rules, independent of HTTP and SQLite."""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class BookingError(Exception):
    """A rejected booking operation."""


class UnknownResource(BookingError):
    """The resource is absent from the catalog."""


class UnknownBooking(BookingError):
    """The booking ID is absent from storage."""


class InvalidPeriod(BookingError):
    """The interval has no positive duration."""


class BookingConflict(BookingError):
    """An active booking intersects the requested period."""


class BookingStatus(StrEnum):
    ACTIVE = "active"
    CANCELLED = "cancelled"


@dataclass(frozen=True, slots=True)
class Resource:
    id: str
    name: str
    kind: str


RESOURCES = (
    Resource("room-201", "Аудитория 201", "room"),
    Resource("lab-305", "Лаборатория 305", "lab"),
    Resource("projector-1", "Проектор 1", "equipment"),
)
RESOURCE_IDS = frozenset(resource.id for resource in RESOURCES)


@dataclass(frozen=True, slots=True)
class Period:
    starts_at: datetime
    ends_at: datetime

    def __post_init__(self) -> None:
        if self.starts_at >= self.ends_at:
            raise InvalidPeriod("Конец должен быть позже начала")

    def overlaps(self, other: "Period") -> bool:
        return self.starts_at < other.ends_at and other.starts_at < self.ends_at


@dataclass(frozen=True, slots=True)
class Booking:
    id: int
    resource_id: str
    holder: str
    period: Period
    status: BookingStatus
