from datetime import date, datetime

from schedule import clock_status, resolve_status


def test_clock_status_live_window():
    day = date(2026, 12, 26)
    when = datetime(2026, 12, 26, 9, 15)
    assert clock_status("09:00", "10:30", when, day) == "live"


def test_cancelled_override_wins():
    day = date(2026, 12, 26)
    when = datetime(2026, 12, 26, 9, 15)
    assert resolve_status("09:00", "10:30", when, day, "cancelled") == "cancelled"
