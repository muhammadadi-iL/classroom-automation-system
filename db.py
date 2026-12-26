"""SQLite helpers for Classroom Automation System.

The lab demo keeps its own file database so the portal runs on a PC
without installing a separate database server.
"""

from __future__ import annotations

import os
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

CAMPUS_TZ = ZoneInfo(os.environ.get("CAMPUS_TZ", "Asia/Karachi"))
DB_PATH = Path(os.environ.get("CLASSROOM_DB", Path(__file__).resolve().parent / "classroom.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    role TEXT NOT NULL,
    department TEXT NOT NULL,
    title TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS rooms (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    building TEXT NOT NULL,
    capacity INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS courses (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL,
    faculty_id INTEGER NOT NULL REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS timetable (
    id INTEGER PRIMARY KEY,
    course_id INTEGER NOT NULL REFERENCES courses(id),
    room_id INTEGER NOT NULL REFERENCES rooms(id),
    day_of_week INTEGER NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS class_sessions (
    id INTEGER PRIMARY KEY,
    timetable_id INTEGER NOT NULL REFERENCES timetable(id),
    session_date TEXT NOT NULL,
    status TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    marked_by INTEGER REFERENCES users(id),
    marked_at TEXT,
    UNIQUE (timetable_id, session_date)
);

CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY,
    kind TEXT NOT NULL,
    category TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL,
    room_id INTEGER REFERENCES rooms(id),
    course_id INTEGER REFERENCES courses(id),
    timetable_id INTEGER REFERENCES timetable(id),
    created_by INTEGER NOT NULL REFERENCES users(id),
    status TEXT NOT NULL,
    priority TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ticket_updates (
    id INTEGER PRIMARY KEY,
    ticket_id INTEGER NOT NULL REFERENCES tickets(id),
    author_id INTEGER NOT NULL REFERENCES users(id),
    note TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def now() -> datetime:
    return datetime.now(CAMPUS_TZ)


def today() -> date:
    return now().date()


def stamp() -> str:
    return now().strftime("%Y-%m-%d %H:%M:%S")


def connect() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def query(sql: str, params: tuple = ()) -> list[sqlite3.Row]:
    with connect() as conn:
        return conn.execute(sql, params).fetchall()


def query_one(sql: str, params: tuple = ()) -> sqlite3.Row | None:
    with connect() as conn:
        return conn.execute(sql, params).fetchone()


def execute(sql: str, params: tuple = ()) -> int:
    with connect() as conn:
        cur = conn.execute(sql, params)
        conn.commit()
        return int(cur.lastrowid)


def init_db() -> None:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with connect() as conn:
        conn.executescript(SCHEMA)
        conn.commit()
    if query_one("SELECT id FROM users LIMIT 1") is None:
        seed()


def seed() -> None:
    users = [
        (1, "Warisha Zehra", "student", "BS(SE)-25B · 3rd Semester", "Student"),
        (2, "Adil Noor Soomro", "faculty", "Department of Computing", "Faculty"),
        (3, "Farha Sadia Qureshi", "faculty", "Department of Computing", "Faculty"),
        (4, "Bisma Hameed", "faculty", "Department of Computing", "Faculty"),
        (5, "Ameer Mehmood", "faculty", "Department of Computing", "Faculty"),
        (6, "Sarfraz Hussain", "faculty", "Department of Computing", "Faculty"),
        (7, "Muhammad Younis", "faculty", "Department of Computing", "Faculty"),
        (8, "Muhammad Shahab Siddiqui", "faculty", "Department of Computing", "Faculty"),
        (9, "Maintenance Office", "maintenance", "Campus Facilities", "Maintenance"),
        (10, "Campus Desk", "admin", "Academic Office", "Admin"),
    ]
    rooms = [
        (1, "S-1", "Main Campus", 40),
        (2, "S-2", "Main Campus", 40),
        (3, "S-3", "Main Campus", 40),
        (4, "S-4", "Main Campus", 40),
        (5, "LR-1", "Main Campus", 40),
        (6, "LR-4", "Main Campus", 40),
        (7, "LR-5", "Main Campus", 40),
        (8, "CL-2", "Main Campus", 32),
        (9, "Basic Electronics Lab", "Main Campus", 32),
        (10, "S-1, LR-4", "Main Campus", 40),
        (11, "LR-4, LR-5", "Main Campus", 40),
    ]
    courses = [
        (1, "MTS-211", "Calculus and Analytical Geometry", 2),
        (2, "GED-241", "Communication and Presentation Skills", 3),
        (3, "CCC-221 Lab", "Data Structures (Lab)", 4),
        (4, "CCC-221", "Data Structures (Theory)", 5),
        (5, "CCC-241 Lab", "Digital Logic Design (Lab)", 6),
        (6, "CCC-241", "Digital Logic Design (Theory)", 6),
        (7, "GED-251", "Pakistan Studies", 7),
        (8, "CCC-231", "Software Engineering", 8),
    ]
    # Fall-2026 timetable from the Indus student portal. Tuesday, Saturday, and Sunday have no class.
    slots = [
        (1, 8, 3, 0, "10:00", "12:00"),
        (2, 2, 10, 0, "14:00", "16:00"),
        (3, 8, 3, 2, "09:00", "10:00"),
        (4, 4, 11, 2, "10:00", "12:00"),
        (5, 1, 7, 2, "12:00", "14:00"),
        (6, 6, 2, 2, "14:00", "16:00"),
        (7, 2, 4, 3, "09:00", "10:00"),
        (8, 1, 7, 3, "13:00", "14:00"),
        (9, 5, 9, 3, "14:00", "17:00"),
        (10, 4, 5, 4, "09:00", "10:00"),
        (11, 3, 8, 4, "10:00", "13:00"),
        (12, 7, 1, 4, "14:00", "16:00"),
    ]

    with connect() as conn:
        conn.executemany(
            "INSERT INTO users (id, name, role, department, title) VALUES (?, ?, ?, ?, ?)",
            users,
        )
        conn.executemany(
            "INSERT INTO rooms (id, code, building, capacity) VALUES (?, ?, ?, ?)",
            rooms,
        )
        conn.executemany(
            "INSERT INTO courses (id, code, title, faculty_id) VALUES (?, ?, ?, ?)",
            courses,
        )
        conn.executemany(
            """INSERT INTO timetable
               (id, course_id, room_id, day_of_week, start_time, end_time)
               VALUES (?, ?, ?, ?, ?, ?)""",
            slots,
        )

        session_day = today()
        if session_day.weekday() == 6:
            session_day = session_day + timedelta(days=1)
        day_slots = [slot for slot in slots if slot[3] == session_day.weekday()]
        if day_slots:
            cancelled = day_slots[1] if len(day_slots) > 1 else day_slots[0]
            conn.execute(
                """INSERT INTO class_sessions
                   (timetable_id, session_date, status, note, marked_by, marked_at)
                   VALUES (?, ?, 'cancelled', ?, 3, ?)""",
                (
                    cancelled[0],
                    session_day.isoformat(),
                    "Faculty is on official leave. Class will be compensated later.",
                    stamp(),
                ),
            )

        created = stamp()
        conn.execute(
            """INSERT INTO tickets
               (kind, category, title, description, room_id, course_id, timetable_id,
                created_by, status, priority, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                "maintenance",
                "projector",
                "Projector not powering on in S-3",
                "The classroom projector stays black after the power button. HDMI and remote were checked.",
                3,
                8,
                1,
                1,
                "open",
                "high",
                created,
                created,
            ),
        )
        conn.execute(
            """INSERT INTO ticket_updates (ticket_id, author_id, note, status, created_at)
               VALUES (1, 1, 'Ticket opened from the student portal.', 'open', ?)""",
            (created,),
        )
        conn.execute(
            """INSERT INTO tickets
               (kind, category, title, description, room_id, course_id, timetable_id,
                created_by, status, priority, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                "class_off",
                "faculty_absent",
                "Data Structures class was not held",
                "Students waited in LR-4. Faculty did not arrive and no notice was posted on the door.",
                11,
                4,
                4,
                1,
                "in_progress",
                "high",
                created,
                created,
            ),
        )
        conn.execute(
            """INSERT INTO ticket_updates (ticket_id, author_id, note, status, created_at)
               VALUES (2, 1, 'Class-off ticket submitted after the waiting period.', 'open', ?)""",
            (created,),
        )
        conn.execute(
            """INSERT INTO ticket_updates (ticket_id, author_id, note, status, created_at)
               VALUES (2, 10, 'Academic office is confirming with the department.', 'in_progress', ?)""",
            (created,),
        )
        conn.commit()
