from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

TEST_DB = Path(__file__).resolve().parent / "test_classroom.db"
TZ = ZoneInfo("Asia/Karachi")
MONDAY_DURING_SE = datetime(2026, 12, 28, 10, 30, tzinfo=TZ)
MONDAY_DURING_GED = datetime(2026, 12, 28, 14, 30, tzinfo=TZ)
SATURDAY = datetime(2026, 12, 26, 11, 0, tzinfo=TZ)
SAME_ORIGIN = {"Sec-Fetch-Site": "same-origin"}


@pytest.fixture()
def app_env(tmp_path, monkeypatch):
    db_path = tmp_path / "classroom.db"
    monkeypatch.setenv("CLASSROOM_DB", str(db_path))
    import importlib
    import db
    import app as app_module

    importlib.reload(db)
    importlib.reload(app_module)
    app_module.app.config["TESTING"] = True
    return app_module, db


@pytest.fixture()
def client(app_env):
    app_module, _db = app_env
    with app_module.app.test_client() as test_client:
        yield test_client
    if TEST_DB.exists():
        TEST_DB.unlink()


def freeze(app_env, when):
    app_module, db = app_env
    db.now = lambda: when
    db.today = lambda: when.date()
    app_module.db.now = db.now
    app_module.db.today = db.today


def enter(client, user_id: int):
    return client.post(
        "/enter",
        data={"user_id": str(user_id)},
        headers=SAME_ORIGIN,
        follow_redirects=True,
    )


def test_write_without_origin_is_rejected(client):
    response = client.post("/enter", data={"user_id": "1"})
    assert response.status_code == 403


def test_anonymous_pages_redirect_to_enter(client):
    for path in ("/", "/live", "/timetable", "/rooms", "/tickets", "/tickets/new"):
        response = client.get(path)
        assert response.status_code == 302
        assert "/enter" in response.headers["Location"]


def test_enter_and_dashboard(client):
    response = enter(client, 1)
    assert response.status_code == 200
    assert b"Hello, Warisha Zehra" in response.data
    assert b"Live board" in response.data


def test_saturday_has_no_class(client, app_env):
    freeze(app_env, SATURDAY)
    enter(client, 1)
    live = client.get("/live")
    rooms = client.get("/rooms")
    assert b"No class is scheduled" in live.data
    assert b"Free right now" in rooms.data


def test_monday_live_board_and_room_status(client, app_env):
    freeze(app_env, MONDAY_DURING_SE)
    enter(client, 1)
    live = client.get("/live")
    rooms = client.get("/rooms").data.decode()
    assert b"CCC-231" in live.data
    assert b"In session" in live.data
    assert b"Upcoming" in live.data
    s3 = rooms[rooms.find(">S-3<") : rooms.find(">S-3<") + 220]
    assert "In session" in s3
    assert "CCC-231" in s3


def test_combined_room_marks_member_rooms_in_use(client, app_env):
    freeze(app_env, MONDAY_DURING_GED)
    enter(client, 1)
    rooms = client.get("/rooms").data.decode()
    for code in ("S-1, LR-4", "S-1", "LR-4"):
        snippet = rooms[rooms.find(f">{code}<") : rooms.find(f">{code}<") + 220]
        assert "In session" in snippet
        assert "GED-241" in snippet


def test_student_can_generate_maintenance_ticket(client):
    enter(client, 1)
    response = client.post(
        "/tickets/new",
        data={
            "kind": "maintenance",
            "category": "ac",
            "title": "AC is not cooling S-3",
            "description": "The classroom AC is running but the room stays warm during the lecture.",
            "priority": "high",
            "room_id": "3",
            "course_id": "8",
        },
        headers=SAME_ORIGIN,
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"AC is not cooling S-3" in response.data


def test_duplicate_ticket_is_rejected(client):
    enter(client, 1)
    payload = {
        "kind": "maintenance",
        "category": "ac",
        "title": "AC is not cooling S-3",
        "description": "The classroom AC is running but the room stays warm during the lecture.",
        "priority": "high",
        "room_id": "3",
        "course_id": "8",
    }
    first = client.post("/tickets/new", data=payload, headers=SAME_ORIGIN, follow_redirects=True)
    second = client.post("/tickets/new", data=payload, headers=SAME_ORIGIN, follow_redirects=True)
    assert first.status_code == 200
    assert second.status_code == 200
    assert b"already open" in second.data


def test_invalid_ticket_room_is_rejected(client):
    enter(client, 1)
    response = client.post(
        "/tickets/new",
        data={
            "kind": "maintenance",
            "category": "network",
            "title": "WiFi down in LR-1",
            "description": "Campus WiFi is not connecting in LR-1 during the lecture.",
            "priority": "high",
            "room_id": "abc",
        },
        headers=SAME_ORIGIN,
        follow_redirects=True,
    )
    assert response.status_code == 200
    assert b"valid room" in response.data


def test_mismatched_ticket_category_is_rejected(client):
    enter(client, 1)
    response = client.post(
        "/tickets/new",
        data={
            "kind": "class_off",
            "category": "projector",
            "title": "Wrong category mix",
            "description": "Trying to submit a maintenance category on a class ticket.",
            "priority": "medium",
        },
        headers=SAME_ORIGIN,
        follow_redirects=True,
    )
    assert b"class-related category" in response.data


def test_faculty_class_off_creates_ticket(client, app_env):
    freeze(app_env, MONDAY_DURING_SE)
    enter(client, 8)
    live = client.get("/live")
    assert live.status_code == 200
    assert b"Mark class off" in live.data
    response = client.post(
        "/classes/1/mark",
        data={"status": "cancelled", "note": "Sir is not taking the class today."},
        headers=SAME_ORIGIN,
        follow_redirects=True,
    )
    assert response.status_code == 200
    tickets = client.get("/tickets?kind=class_off")
    assert b"CCC-231 class is off today" in tickets.data
    rooms = client.get("/rooms").data.decode()
    s3 = rooms[rooms.find(">S-3<") : rooms.find(">S-3<") + 220]
    assert "Free right now" in s3


def test_faculty_cannot_mark_another_teachers_class(client, app_env):
    freeze(app_env, MONDAY_DURING_SE)
    enter(client, 8)
    response = client.post(
        "/classes/4/mark",
        data={"status": "cancelled", "note": "Trying to mark another class."},
        headers=SAME_ORIGIN,
    )
    assert response.status_code == 403


def test_faculty_cannot_mark_class_on_the_wrong_day(client, app_env):
    freeze(app_env, SATURDAY)
    enter(client, 8)
    response = client.post(
        "/classes/1/mark",
        data={"status": "cancelled", "note": "Trying to mark a Monday class on Saturday."},
        headers=SAME_ORIGIN,
        follow_redirects=True,
    )
    assert b"not on the timetable for today" in response.data
    tickets = client.get("/tickets?kind=class_off")
    assert b"CCC-231 class is off today" not in tickets.data


def test_delayed_class_keeps_room_occupied(client, app_env):
    freeze(app_env, MONDAY_DURING_SE)
    enter(client, 8)
    client.post(
        "/classes/1/mark",
        data={"status": "delayed", "note": "Faculty asked students to wait. Class is delayed."},
        headers=SAME_ORIGIN,
        follow_redirects=True,
    )
    rooms = client.get("/rooms").data.decode()
    s3 = rooms[rooms.find(">S-3<") : rooms.find(">S-3<") + 220]
    assert "Delayed" in s3
    assert "CCC-231" in s3


def test_role_ticket_permissions(client):
    enter(client, 1)
    assert client.get("/tickets/2").status_code == 200
    student_update = client.post(
        "/tickets/1",
        data={"status": "closed", "note": "Student should not close this."},
        headers=SAME_ORIGIN,
    )
    assert student_update.status_code == 403

    client.post("/leave", headers=SAME_ORIGIN)
    enter(client, 9)
    maintenance_new = client.get("/tickets/new", follow_redirects=True)
    assert b"Maintenance staff update tickets" in maintenance_new.data
    assert client.get("/tickets/2").status_code == 403
    updated = client.post(
        "/tickets/1",
        data={"status": "in_progress", "note": "Technician assigned to S-3."},
        headers=SAME_ORIGIN,
        follow_redirects=True,
    )
    assert b"Ticket updated" in updated.data

    client.post("/leave", headers=SAME_ORIGIN)
    enter(client, 5)
    faculty_view = client.get("/tickets/2")
    assert faculty_view.status_code == 200
    faculty_update = client.post(
        "/tickets/2",
        data={"status": "resolved", "note": "Class will be compensated later."},
        headers=SAME_ORIGIN,
        follow_redirects=True,
    )
    assert b"Ticket updated" in faculty_update.data
    maintenance_forbidden = client.post(
        "/tickets/1",
        data={"status": "closed", "note": "Faculty should not close maintenance."},
        headers=SAME_ORIGIN,
    )
    assert maintenance_forbidden.status_code == 403

    client.post("/leave", headers=SAME_ORIGIN)
    enter(client, 8)
    assert client.get("/tickets/2").status_code == 403

    client.post("/leave", headers=SAME_ORIGIN)
    enter(client, 10)
    admin_board = client.get("/tickets")
    assert b"Projector not powering on in S-3" in admin_board.data
    assert b"Data Structures class was not held" in admin_board.data
