from datetime import datetime

from ledwall.config import ScheduleSettings
from ledwall.schedule import scheduled_mode

DAY = ScheduleSettings.model_validate({"weekdays": [
    {"from": "09:00", "to": "15:00", "mode": "photos"},
    {"from": "15:00", "to": "17:00", "mode": "animations"},
    {"from": "17:00", "to": "22:00", "mode": "photos"},
    {"from": "22:00", "to": "09:00", "mode": "sleep"},
]})


def at(day, hhmm):
    h, m = map(int, hhmm.split(":"))
    return datetime(2026, 12, day, h, m)  # Dec 21, 2026 is a Monday


def test_daily_plan():
    assert scheduled_mode(DAY, at(21, "09:00"))[0] == "photos"
    assert scheduled_mode(DAY, at(21, "14:59"))[0] == "photos"
    assert scheduled_mode(DAY, at(21, "15:00"))[0] == "animations"
    assert scheduled_mode(DAY, at(21, "17:30"))[0] == "photos"
    assert scheduled_mode(DAY, at(21, "22:00"))[0] == "sleep"
    assert scheduled_mode(DAY, at(22, "03:00"))[0] == "sleep"


def test_night_slot_keeps_one_key_across_midnight():
    assert scheduled_mode(DAY, at(21, "23:00"))[1] == scheduled_mode(DAY, at(22, "08:59"))[1]
    assert scheduled_mode(DAY, at(22, "08:59"))[1] != scheduled_mode(DAY, at(22, "22:30"))[1]


def test_weekends_can_differ_and_gaps_use_default():
    sched = ScheduleSettings.model_validate({
        "weekdays": [{"from": "09:00", "to": "17:00", "mode": "photos"}],
        "weekends": [{"from": "10:00", "to": "12:00", "mode": "animations"}],
        "default": "sleep",
    })
    assert scheduled_mode(sched, at(26, "11:00"))[0] == "animations"  # Saturday
    assert scheduled_mode(sched, at(21, "11:00"))[0] == "photos"
    assert scheduled_mode(sched, at(21, "20:00"))[0] == "sleep"


def test_empty_schedule_shows_photos():
    assert scheduled_mode(ScheduleSettings(), at(21, "12:00"))[0] == "photos"
