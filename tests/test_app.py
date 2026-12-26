import os
from pathlib import Path

import pytest

TEST_DB = Path(__file__).resolve().parent / "test_classroom.db"


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "classroom.db"
    monkeypatch.setenv("CLASSROOM_DB", str(db_path))
    import importlib
    import db
    import app as app_module

    importlib.reload(db)
    importlib.reload(app_module)
    app_module.app.config["TESTING"] = True
    with app_module.app.test_client() as test_client:
        yield test_client
    if TEST_DB.exists():
        TEST_DB.unlink()


SAME_ORIGIN = {"Sec-Fetch-Site": "same-origin"}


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


def test_enter_and_dashboard(client):
    response = enter(client, 1)
    assert response.status_code == 200
    assert b"Hello, Warisha Zehra" in response.data
    assert b"Live board" in response.data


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


def test_faculty_class_off_creates_ticket(client):
    enter(client, 8)
    live = client.get("/live")
    assert live.status_code == 200
    response = client.post(
        "/classes/1/mark",
        data={"status": "cancelled", "note": "Sir is not taking the class today."},
        headers=SAME_ORIGIN,
        follow_redirects=True,
    )
    assert response.status_code == 200
    tickets = client.get("/tickets?kind=class_off")
    assert b"class is off today" in tickets.data or b"Class off" in tickets.data
