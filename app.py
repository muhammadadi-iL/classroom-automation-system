"""Classroom Automation System — Flask portal for local lab demo."""

from __future__ import annotations

import argparse
import os
import secrets
from functools import wraps

from flask import (
    Flask,
    abort,
    flash,
    g,
    redirect,
    render_template,
    request,
    session,
    url_for,
)

import db
from schedule import (
    CLASS_CATEGORIES,
    DAYS,
    MAINTENANCE_CATEGORIES,
    TICKET_STATUSES,
    category_label,
    priority_label,
    resolve_status,
    status_label,
)

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY") or secrets.token_hex(32)
app.config["TEMPLATES_AUTO_RELOAD"] = True

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


@app.before_request
def load_user_and_block_cross_site_writes():
    if request.method not in SAFE_METHODS:
        fetch_site = request.headers.get("Sec-Fetch-Site")
        if fetch_site in ("same-origin", "none"):
            pass
        elif fetch_site:
            abort(403)
        else:
            origin = request.headers.get("Origin")
            if not origin or origin == "null":
                abort(403)

    g.user = None
    user_id = session.get("user_id")
    if user_id:
        g.user = db.query_one("SELECT * FROM users WHERE id = ?", (user_id,))
        if g.user is None:
            session.clear()

    g.campus_now = db.now()
    g.status_label = status_label


@app.context_processor
def inject_globals():
    return {
        "current_user": g.get("user"),
        "campus_now": g.get("campus_now") or db.now(),
        "status_label": status_label,
        "category_label": category_label,
        "priority_label": priority_label,
        "days": DAYS,
        "group_name": "The Code Duo",
        "project_name": "Classroom Automation System",
    }


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("enter"))
        return view(*args, **kwargs)

    return wrapped


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                return redirect(url_for("enter"))
            if g.user["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator


def timetable_rows(day_of_week: int | None = None) -> list:
    sql = """
        SELECT t.*, c.code AS course_code, c.title AS course_title, c.faculty_id,
               u.name AS faculty_name, r.code AS room_code, r.building
        FROM timetable t
        JOIN courses c ON c.id = t.course_id
        JOIN users u ON u.id = c.faculty_id
        JOIN rooms r ON r.id = t.room_id
    """
    params: tuple = ()
    if day_of_week is not None:
        sql += " WHERE t.day_of_week = ?"
        params = (day_of_week,)
    sql += " ORDER BY t.day_of_week, t.start_time"
    return db.query(sql, params)


def session_map(session_day) -> dict[int, object]:
    rows = db.query(
        "SELECT * FROM class_sessions WHERE session_date = ?",
        (session_day.isoformat(),),
    )
    return {row["timetable_id"]: row for row in rows}


def decorate_classes(rows, session_day, when) -> list[dict]:
    overrides = session_map(session_day)
    decorated = []
    for row in rows:
        override_row = overrides.get(row["id"])
        override = override_row["status"] if override_row else None
        status = resolve_status(row["start_time"], row["end_time"], when, session_day, override)
        decorated.append(
            {
                **dict(row),
                "status": status,
                "note": override_row["note"] if override_row else "",
                "session_date": session_day.isoformat(),
            }
        )
    return decorated


def parse_optional_id(value: str | None) -> int | None | bool:
    if not value:
        return None
    try:
        parsed = int(value)
    except (TypeError, ValueError):
        return False
    return parsed if parsed > 0 else False


def record_exists(table: str, record_id: int) -> bool:
    allowed = {"rooms", "courses", "timetable"}
    if table not in allowed:
        raise ValueError("Unsupported lookup table")
    return db.query_one(f"SELECT id FROM {table} WHERE id = ?", (record_id,)) is not None


def room_code_parts(code: str) -> set[str]:
    return {part.strip() for part in (code or "").split(",") if part.strip()}


def rooms_overlap(left: str, right: str) -> bool:
    return bool(room_code_parts(left) & room_code_parts(right))


def ticket_rows(where: str = "1=1", params: tuple = ()) -> list:
    return db.query(
        f"""
        SELECT tk.*, u.name AS creator_name, u.role AS creator_role,
               r.code AS room_code, c.code AS course_code, c.title AS course_title,
               c.faculty_id AS course_faculty_id
        FROM tickets tk
        JOIN users u ON u.id = tk.created_by
        LEFT JOIN rooms r ON r.id = tk.room_id
        LEFT JOIN courses c ON c.id = tk.course_id
        WHERE {where}
        ORDER BY tk.updated_at DESC
        """,
        params,
    )


@app.route("/enter", methods=["GET", "POST"])
def enter():
    people = db.query("SELECT * FROM users ORDER BY id")
    if request.method == "POST":
        try:
            user_id = int(request.form.get("user_id", ""))
        except ValueError:
            flash("Choose a lab demo account to continue.", "error")
            return redirect(url_for("enter"))
        person = db.query_one("SELECT * FROM users WHERE id = ?", (user_id,))
        if person is None:
            flash("That demo account is not on the campus list.", "error")
            return redirect(url_for("enter"))
        session["user_id"] = person["id"]
        flash(f"Signed in as {person['name']} ({person['title']}).", "ok")
        return redirect(url_for("dashboard"))
    return render_template("enter.html", people=people)


@app.route("/leave", methods=["POST"])
def leave():
    session.clear()
    flash("Signed out of the lab demo.", "ok")
    return redirect(url_for("enter"))


@app.route("/")
@login_required
def dashboard():
    when = db.now()
    session_day = db.today()
    today_classes = []
    notice = None
    if session_day.weekday() in (1, 5, 6):
        notice = "No class is scheduled for BS(SE)-25B today."
    else:
        today_classes = decorate_classes(timetable_rows(session_day.weekday()), session_day, when)

    tickets = ticket_rows()
    if g.user["role"] == "student":
        tickets = ticket_rows("tk.created_by = ?", (g.user["id"],))
    elif g.user["role"] == "faculty":
        tickets = ticket_rows("c.faculty_id = ? OR tk.created_by = ?", (g.user["id"], g.user["id"]))
    elif g.user["role"] == "maintenance":
        tickets = ticket_rows("tk.kind = 'maintenance'")

    stats = {
        "today": len(today_classes),
        "live": sum(1 for item in today_classes if item["status"] == "live"),
        "off": sum(1 for item in today_classes if item["status"] == "cancelled"),
        "open_tickets": sum(1 for item in tickets if item["status"] in ("open", "in_progress")),
    }
    return render_template(
        "dashboard.html",
        today_classes=today_classes,
        tickets=tickets[:6],
        stats=stats,
        notice=notice,
    )


@app.route("/live")
@login_required
def live_board():
    when = db.now()
    session_day = db.today()
    classes = []
    notice = None
    if session_day.weekday() in (1, 5, 6):
        notice = "No class is scheduled for BS(SE)-25B today."
    else:
        classes = decorate_classes(timetable_rows(session_day.weekday()), session_day, when)
    return render_template("live.html", classes=classes, notice=notice, session_day=session_day)


@app.route("/timetable")
@login_required
def timetable():
    rows = timetable_rows()
    by_day = {index: [] for index in range(6)}
    for row in rows:
        by_day[row["day_of_week"]].append(row)
    return render_template("timetable.html", by_day=by_day)


@app.route("/rooms")
@login_required
def rooms():
    when = db.now()
    session_day = db.today()
    classes = []
    if session_day.weekday() not in (1, 5, 6):
        classes = decorate_classes(timetable_rows(session_day.weekday()), session_day, when)
    open_maintenance = db.query(
        """SELECT tk.room_id, r.code AS room_code
           FROM tickets tk
           JOIN rooms r ON r.id = tk.room_id
           WHERE tk.kind = 'maintenance' AND tk.status IN ('open', 'in_progress')"""
    )
    room_cards = []
    for room in db.query("SELECT * FROM rooms ORDER BY code"):
        current = next(
            (
                item
                for item in classes
                if item["status"] in ("live", "delayed")
                and (item["room_id"] == room["id"] or rooms_overlap(item["room_code"], room["code"]))
            ),
            None,
        )
        open_count = sum(
            1
            for ticket in open_maintenance
            if ticket["room_id"] == room["id"] or rooms_overlap(ticket["room_code"], room["code"])
        )
        room_cards.append(
            {
                **dict(room),
                "current": current,
                "open_maintenance": open_count,
            }
        )
    return render_template("rooms.html", rooms=room_cards)


@app.route("/classes/<int:slot_id>/mark", methods=["POST"])
@role_required("faculty", "admin")
def mark_class(slot_id: int):
    slot = db.query_one(
        """SELECT t.*, c.faculty_id, c.code AS course_code, c.title AS course_title, r.id AS room_id
           FROM timetable t
           JOIN courses c ON c.id = t.course_id
           JOIN rooms r ON r.id = t.room_id
           WHERE t.id = ?""",
        (slot_id,),
    )
    if slot is None:
        abort(404)
    if g.user["role"] == "faculty" and slot["faculty_id"] != g.user["id"]:
        abort(403)

    status = request.form.get("status", "")
    note = (request.form.get("note") or "").strip()
    if status not in ("live", "delayed", "cancelled", "completed"):
        flash("Choose a valid class status.", "error")
        return redirect(url_for("live_board"))
    if status == "cancelled" and not note:
        flash("Add a short reason when a class is off.", "error")
        return redirect(url_for("live_board"))

    today = db.today()
    if today.weekday() != slot["day_of_week"]:
        flash("This class is not on the timetable for today.", "error")
        return redirect(url_for("live_board"))

    session_day = today.isoformat()
    existing = db.query_one(
        "SELECT id FROM class_sessions WHERE timetable_id = ? AND session_date = ?",
        (slot_id, session_day),
    )
    if existing:
        db.execute(
            """UPDATE class_sessions
               SET status = ?, note = ?, marked_by = ?, marked_at = ?
               WHERE id = ?""",
            (status, note, g.user["id"], db.stamp(), existing["id"]),
        )
    else:
        db.execute(
            """INSERT INTO class_sessions
               (timetable_id, session_date, status, note, marked_by, marked_at)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (slot_id, session_day, status, note, g.user["id"], db.stamp()),
        )

    if status == "cancelled":
        open_ticket = db.query_one(
            """SELECT id FROM tickets
               WHERE timetable_id = ? AND kind = 'class_off' AND status IN ('open', 'in_progress')
               AND date(created_at) = ?""",
            (slot_id, session_day),
        )
        if open_ticket is None:
            ticket_id = db.execute(
                """INSERT INTO tickets
                   (kind, category, title, description, room_id, course_id, timetable_id,
                    created_by, status, priority, created_at, updated_at)
                   VALUES ('class_off', 'class_cancelled', ?, ?, ?, ?, ?, ?, 'open', 'high', ?, ?)""",
                (
                    f"{slot['course_code']} class is off today",
                    note,
                    slot["room_id"],
                    slot["course_id"],
                    slot_id,
                    g.user["id"],
                    db.stamp(),
                    db.stamp(),
                ),
            )
            db.execute(
                """INSERT INTO ticket_updates (ticket_id, author_id, note, status, created_at)
                   VALUES (?, ?, ?, 'open', ?)""",
                (ticket_id, g.user["id"], "Faculty marked the class off. Ticket generated automatically.", db.stamp()),
            )

    flash("Class status updated on the live board.", "ok")
    return redirect(url_for("live_board"))


@app.route("/tickets")
@login_required
def tickets():
    kind = request.args.get("kind", "")
    status = request.args.get("status", "")
    clauses = ["1=1"]
    params: list = []
    if g.user["role"] == "student":
        clauses.append("tk.created_by = ?")
        params.append(g.user["id"])
    elif g.user["role"] == "faculty":
        clauses.append("(c.faculty_id = ? OR tk.created_by = ?)")
        params.extend([g.user["id"], g.user["id"]])
    elif g.user["role"] == "maintenance":
        clauses.append("tk.kind = 'maintenance'")
    if kind in ("class_off", "maintenance"):
        clauses.append("tk.kind = ?")
        params.append(kind)
    if status in TICKET_STATUSES:
        clauses.append("tk.status = ?")
        params.append(status)
    rows = ticket_rows(" AND ".join(clauses), tuple(params))
    return render_template("tickets.html", tickets=rows, kind=kind, status=status)


@app.route("/tickets/new", methods=["GET", "POST"])
@login_required
def new_ticket():
    if g.user["role"] == "maintenance":
        flash("Maintenance staff update tickets; students and faculty open them.", "error")
        return redirect(url_for("tickets"))

    rooms = db.query("SELECT * FROM rooms ORDER BY code")
    courses = db.query("SELECT * FROM courses ORDER BY code")
    slots = timetable_rows()
    if request.method == "POST":
        kind = request.form.get("kind", "")
        category = request.form.get("category", "")
        title = (request.form.get("title") or "").strip()
        description = (request.form.get("description") or "").strip()
        priority = request.form.get("priority", "medium")
        room_id = parse_optional_id(request.form.get("room_id"))
        course_id = parse_optional_id(request.form.get("course_id"))
        timetable_id = parse_optional_id(request.form.get("timetable_id"))
        if room_id is False or course_id is False or timetable_id is False:
            flash("Choose a valid room, course, or timetable slot.", "error")
            return redirect(url_for("new_ticket"))
        if room_id and not record_exists("rooms", room_id):
            flash("That room is not on the campus list.", "error")
            return redirect(url_for("new_ticket"))
        if course_id and not record_exists("courses", course_id):
            flash("That course is not on the campus list.", "error")
            return redirect(url_for("new_ticket"))
        if timetable_id and not record_exists("timetable", timetable_id):
            flash("That timetable slot is not on the campus list.", "error")
            return redirect(url_for("new_ticket"))

        allowed_categories = {key for key, _ in CLASS_CATEGORIES + MAINTENANCE_CATEGORIES}
        if kind not in ("class_off", "maintenance") or category not in allowed_categories:
            flash("Choose the ticket type and category.", "error")
            return redirect(url_for("new_ticket"))
        if kind == "class_off" and category not in {key for key, _ in CLASS_CATEGORIES}:
            flash("Class tickets need a class-related category.", "error")
            return redirect(url_for("new_ticket"))
        if kind == "maintenance" and category not in {key for key, _ in MAINTENANCE_CATEGORIES}:
            flash("Maintenance tickets need a maintenance category.", "error")
            return redirect(url_for("new_ticket"))
        if len(title) < 4 or len(description) < 10:
            flash("Add a clear title and a description of at least 10 characters.", "error")
            return redirect(url_for("new_ticket"))
        duplicate = db.query_one(
            """SELECT id FROM tickets
               WHERE created_by = ? AND kind = ? AND category = ? AND title = ?
               AND status IN ('open', 'in_progress') AND date(created_at) = ?""",
            (g.user["id"], kind, category, title, db.today().isoformat()),
        )
        if duplicate:
            flash("This ticket is already open. Campus staff can see it on the ticket board.", "error")
            return redirect(url_for("ticket_detail", ticket_id=duplicate["id"]))
        if priority not in ("low", "medium", "high"):
            priority = "medium"

        ticket_id = db.execute(
            """INSERT INTO tickets
               (kind, category, title, description, room_id, course_id, timetable_id,
                created_by, status, priority, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'open', ?, ?, ?)""",
            (
                kind,
                category,
                title,
                description,
                room_id,
                course_id,
                timetable_id,
                g.user["id"],
                priority,
                db.stamp(),
                db.stamp(),
            ),
        )
        db.execute(
            """INSERT INTO ticket_updates (ticket_id, author_id, note, status, created_at)
               VALUES (?, ?, 'Ticket opened from the portal.', 'open', ?)""",
            (ticket_id, g.user["id"], db.stamp()),
        )
        flash("Ticket generated. Campus staff can see it on the ticket board.", "ok")
        return redirect(url_for("ticket_detail", ticket_id=ticket_id))

    return render_template(
        "ticket_new.html",
        rooms=rooms,
        courses=courses,
        slots=slots,
        class_categories=CLASS_CATEGORIES,
        maintenance_categories=MAINTENANCE_CATEGORIES,
        prefill_kind=request.args.get("kind") if request.args.get("kind") in ("class_off", "maintenance") else "class_off",
        prefill_slot=request.args.get("slot", ""),
    )


@app.route("/tickets/<int:ticket_id>", methods=["GET", "POST"])
@login_required
def ticket_detail(ticket_id: int):
    ticket = ticket_rows("tk.id = ?", (ticket_id,))
    if not ticket:
        abort(404)
    ticket = ticket[0]
    if g.user["role"] == "student" and ticket["created_by"] != g.user["id"]:
        abort(403)
    if g.user["role"] == "maintenance" and ticket["kind"] != "maintenance":
        abort(403)
    if g.user["role"] == "faculty" and ticket["course_faculty_id"] != g.user["id"] and ticket["created_by"] != g.user["id"]:
        abort(403)

    if request.method == "POST":
        can_update = g.user["role"] in ("admin", "maintenance", "faculty")
        if g.user["role"] == "faculty" and (
            ticket["kind"] != "class_off" or ticket["course_faculty_id"] != g.user["id"]
        ):
            can_update = False
        if g.user["role"] == "maintenance" and ticket["kind"] != "maintenance":
            can_update = False
        if not can_update:
            abort(403)
        status = request.form.get("status", ticket["status"])
        note = (request.form.get("note") or "").strip()
        if status not in TICKET_STATUSES:
            flash("Choose a valid ticket status.", "error")
            return redirect(url_for("ticket_detail", ticket_id=ticket_id))
        if len(note) < 4:
            flash("Write a short update note.", "error")
            return redirect(url_for("ticket_detail", ticket_id=ticket_id))
        db.execute(
            "UPDATE tickets SET status = ?, updated_at = ? WHERE id = ?",
            (status, db.stamp(), ticket_id),
        )
        db.execute(
            """INSERT INTO ticket_updates (ticket_id, author_id, note, status, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (ticket_id, g.user["id"], note, status, db.stamp()),
        )
        flash("Ticket updated.", "ok")
        return redirect(url_for("ticket_detail", ticket_id=ticket_id))

    updates = db.query(
        """SELECT tu.*, u.name AS author_name, u.title AS author_title
           FROM ticket_updates tu
           JOIN users u ON u.id = tu.author_id
           WHERE tu.ticket_id = ?
           ORDER BY tu.id""",
        (ticket_id,),
    )
    can_update = g.user["role"] == "admin" or (
        g.user["role"] == "faculty"
        and ticket["kind"] == "class_off"
        and ticket["course_faculty_id"] == g.user["id"]
    ) or (g.user["role"] == "maintenance" and ticket["kind"] == "maintenance")
    return render_template(
        "ticket_detail.html",
        ticket=ticket,
        updates=updates,
        can_update=can_update,
        statuses=TICKET_STATUSES,
    )


@app.route("/health")
def health():
    return {"ok": True, "project": "Classroom Automation System"}


@app.errorhandler(403)
def forbidden(_error):
    return render_template("error.html", code=403, message="This lab account cannot open that page."), 403


@app.errorhandler(404)
def missing(_error):
    return render_template("error.html", code=404, message="That page is not on the campus portal."), 404


def create_app() -> Flask:
    db.init_db()
    return app


create_app()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Classroom Automation System locally.")
    parser.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "48721")))
    parser.add_argument("--debug", action="store_true", help="Force Flask debug mode.")
    parser.add_argument("--no-debug", action="store_true", help="Turn Flask debug mode off.")
    args = parser.parse_args()
    debug = bool(args.debug) and not args.no_debug
    app.run(host=args.host, port=args.port, debug=debug)


if __name__ == "__main__":
    main()
