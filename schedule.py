"""Class timing rules used by the live board and ticket checks."""

from __future__ import annotations

from datetime import date, datetime, time

DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]

SESSION_STATUSES = ("scheduled", "live", "delayed", "cancelled", "completed")
TICKET_STATUSES = ("open", "in_progress", "resolved", "closed")
TICKET_KINDS = ("class_off", "maintenance")
CLASS_CATEGORIES = (
    ("faculty_absent", "Faculty not taking the class"),
    ("class_cancelled", "Class marked off"),
    ("class_delayed", "Class delayed"),
    ("room_locked", "Room locked or unavailable"),
)
MAINTENANCE_CATEGORIES = (
    ("projector", "Projector"),
    ("ac", "Air conditioning"),
    ("lighting", "Lighting"),
    ("furniture", "Furniture"),
    ("network", "Network / Wi-Fi"),
    ("cleanliness", "Cleanliness"),
    ("other", "Other maintenance"),
)


def parse_hhmm(value: str) -> time:
    hour, minute = value.split(":")
    return time(int(hour), int(minute))


def combine(day: date, hhmm: str) -> datetime:
    clock = parse_hhmm(hhmm)
    return datetime(day.year, day.month, day.day, clock.hour, clock.minute)


def clock_status(start_hhmm: str, end_hhmm: str, when: datetime, session_day: date) -> str:
    start = combine(session_day, start_hhmm)
    end = combine(session_day, end_hhmm)
    current = when.replace(tzinfo=None)
    if current < start:
        return "upcoming"
    if start <= current <= end:
        return "live"
    return "completed"


def resolve_status(
    start_hhmm: str,
    end_hhmm: str,
    when: datetime,
    session_day: date,
    override: str | None,
) -> str:
    if override in ("cancelled", "delayed", "live", "completed"):
        if override == "live" and clock_status(start_hhmm, end_hhmm, when, session_day) == "completed":
            return "completed"
        return override
    return clock_status(start_hhmm, end_hhmm, when, session_day)


CATEGORY_LABELS = {
    key: label for key, label in CLASS_CATEGORIES + MAINTENANCE_CATEGORIES
}


def category_label(category: str) -> str:
    return CATEGORY_LABELS.get(category, category.replace("_", " ").title())


def priority_label(priority: str) -> str:
    return priority.replace("_", " ").title()


def status_label(status: str) -> str:
    return {
        "upcoming": "Upcoming",
        "live": "In session",
        "delayed": "Delayed",
        "cancelled": "Class off",
        "completed": "Completed",
        "scheduled": "Scheduled",
        "open": "Open",
        "in_progress": "In progress",
        "resolved": "Resolved",
        "closed": "Closed",
    }.get(status, status.replace("_", " ").title())
