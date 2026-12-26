from datetime import date, datetime

from schedule import clock_status, resolve_status


DAY = date(2026, 12, 28)


def test_clock_status_upcoming_live_and_completed():
    assert clock_status("10:00", "12:00", datetime(2026, 12, 28, 9, 15), DAY) == "upcoming"
    assert clock_status("10:00", "12:00", datetime(2026, 12, 28, 10, 0), DAY) == "live"
    assert clock_status("10:00", "12:00", datetime(2026, 12, 28, 12, 0), DAY) == "live"
    assert clock_status("10:00", "12:00", datetime(2026, 12, 28, 12, 1), DAY) == "completed"


def test_cancelled_override_wins():
    when = datetime(2026, 12, 28, 10, 15)
    assert resolve_status("10:00", "12:00", when, DAY, "cancelled") == "cancelled"
    assert resolve_status("10:00", "12:00", when, DAY, "delayed") == "delayed"


def test_live_override_expires_after_class_end():
    after = datetime(2026, 12, 28, 12, 30)
    assert resolve_status("10:00", "12:00", after, DAY, "live") == "completed"
