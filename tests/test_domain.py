"""Run interval and booking policy tests without HTTP or SQLite."""

from contextlib import contextmanager
from datetime import datetime

import pytest

from roomslot.domain import Booking, BookingConflict, BookingStatus, InvalidPeriod, Period
from roomslot.service import BookingService


def time(hour, minute=0):
    return datetime.fromisoformat(f"2030-03-20T{hour:02}:{minute:02}:00+00:00")


@pytest.mark.parametrize(
    "start,end,overlap",
    [
        (time(8), time(9), False),
        (time(10), time(11), False),
        (time(9), time(10), True),
        (time(9, 15), time(9, 45), True),
        (time(8), time(11), True),
        (time(8, 30), time(9, 30), True),
    ],
)
def test_period_overlap(start, end, overlap):
    period = Period(time(9), time(10))
    other = Period(start, end)
    assert period.overlaps(other) is overlap
    assert other.overlaps(period) is overlap


@pytest.mark.parametrize(
    "start,end",
    [
        (time(9), time(9)),
        (time(10), time(9)),
        (time(9).replace(tzinfo=None), time(10)),
        (time(9), time(10).replace(tzinfo=None)),
    ],
)
def test_period_requires_ordered_aware_bounds(start, end):
    with pytest.raises(InvalidPeriod):
        Period(start, end)


class InMemoryWriter:
    def __init__(self):
        self.rows = []

    @contextmanager
    def write(self):
        yield self

    def active_periods(self, resource_id):
        return (row.period for row in self.rows if row.resource_id == resource_id)

    def add(self, resource_id, holder, period):
        booking = Booking(len(self.rows) + 1, resource_id, holder, period, BookingStatus.ACTIVE)
        self.rows.append(booking)
        return booking


def test_service_never_calls_add_for_conflicting_booking():
    repository = InMemoryWriter()
    service = BookingService(repository)
    first = service.reserve("room-201", "  Анна  ", time(9), time(10))
    assert first.holder == "Анна"
    with pytest.raises(BookingConflict):
        service.reserve("room-201", "Борис", time(9, 30), time(10, 30))
    assert repository.rows == [first]
