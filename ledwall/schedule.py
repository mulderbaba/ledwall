"""Which mode the day plan asks for at a given local time."""

from __future__ import annotations

from datetime import datetime

from .config import ScheduleSettings, Slot


def slots_for(schedule: ScheduleSettings, when: datetime) -> list[Slot]:
    weekend = when.weekday() >= 5
    if weekend and schedule.weekends != "same_as_weekdays":
        return schedule.weekends
    return schedule.weekdays


def active_slot(schedule: ScheduleSettings, when: datetime) -> tuple[int, Slot] | None:
    """The slot that covers this moment, with its index, or None."""
    minute = when.hour * 60 + when.minute
    for index, slot in enumerate(slots_for(schedule, when)):
        start, end = slot.minutes()
        if start == end:
            continue
        inside = start <= minute < end if start < end else (minute >= start or minute < end)
        if inside:
            return index, slot
    return None


def scheduled_mode(schedule: ScheduleSettings, when: datetime) -> tuple[str, str]:
    """(mode, key). The key changes whenever a new slot starts, which ends a manual mode."""
    found = active_slot(schedule, when)
    day = "weekend" if when.weekday() >= 5 and schedule.weekends != "same_as_weekdays" else "weekday"
    if found is None:
        return schedule.default, f"{when.date()}:{day}:default"
    index, slot = found
    start, end = slot.minutes()
    minute = when.hour * 60 + when.minute
    # A slot that runs past midnight belongs to the day it started.
    started = when.date().toordinal() - (1 if start > end and minute < end else 0)
    return slot.mode, f"{started}:{day}:{index}"
