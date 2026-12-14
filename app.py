"""Flask API for the Aadukalam Sports Arena assessment."""
# AI-assisted (OpenAI Codex), reviewed against the assessment contract and pytest suite.

import os
import re
import sqlite3
from contextlib import contextmanager
from datetime import date
from functools import wraps
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory, session
from werkzeug.security import check_password_hash, generate_password_hash

import pricing


BASE_DIR = Path(__file__).resolve().parent
APP_ENV = os.environ.get("APP_ENV", "development")
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-secret")
DATABASE_PATH = os.environ.get("DATABASE_PATH", "arena.db")
SEED_PASSWORDS = {
    "nandhini@aadukalam.in": "Staff@2026",
    "arun@example.com": "Arun@2026",
    "divya@example.com": "Divya@2026",
    "farhan@example.com": "Farhan@2026",
}

if APP_ENV == "production" and (not SECRET_KEY or SECRET_KEY == "dev-only-secret"):
    raise RuntimeError("SECRET_KEY must be set in production")

app = Flask(__name__)
app.config.update(
    SECRET_KEY=SECRET_KEY,
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=APP_ENV == "production",
)


@contextmanager
def get_db():
    """Open SQLite and enforce foreign keys on this connection."""
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def init_db():
    """Create a fresh assessment database and seed its sample records."""
    with get_db() as connection:
        connection.executescript((BASE_DIR / "schema.sql").read_text())
        connection.executescript((BASE_DIR / "seed.sql").read_text())
        for email, password in SEED_PASSWORDS.items():
            connection.execute(
                "UPDATE users SET password_hash = ? WHERE email = ?",
                (generate_password_hash(password), email),
            )


def json_error(message, status, details=None):
    body = {"error": message}
    if details is not None:
        body["details"] = details
    return jsonify(body), status


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if session.get("user_id") is None:
            return json_error("Login required", 401)
        return view(*args, **kwargs)
    return wrapped


def staff_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user_id = session.get("user_id")
        if user_id is None:
            return json_error("Login required", 401)
        with get_db() as connection:
            user = connection.execute(
                "SELECT role FROM users WHERE id = ?", (user_id,)
            ).fetchone()
        if user is None or user["role"] != "staff":
            return json_error("Staff only", 403)
        return view(*args, **kwargs)
    return wrapped


def current_user(connection=None):
    user_id = session.get("user_id")
    if user_id is None:
        return None
    if connection is None:
        with get_db() as db:
            row = db.execute(
                "SELECT id, name, email, role FROM users WHERE id = ?", (user_id,)
            ).fetchone()
    else:
        row = connection.execute(
            "SELECT id, name, email, role FROM users WHERE id = ?", (user_id,)
        ).fetchone()
    return dict(row) if row else None


def valid_date(value):
    if not isinstance(value, str):
        return False
    try:
        return date.fromisoformat(value).isoformat() == value
    except ValueError:
        return False


def json_body():
    if not request.is_json:
        return None, json_error("Request body must be JSON", 400)
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return None, json_error("Request body must be JSON", 400)
    return data, None


def validation_error(details):
    return json_error("Validation failed", 400, details)


def parse_booking_values(data):
    errors = {}
    court_id = data.get("court_id")
    play_date = data.get("date")
    start_hour = data.get("start_hour")
    hours = data.get("hours")
    if type(court_id) is not int or court_id <= 0:
        errors["court_id"] = "Must be a positive JSON number"
    if not valid_date(play_date):
        errors["date"] = "Must be a real date in YYYY-MM-DD format"
    if type(start_hour) is not int:
        errors["start_hour"] = "Must be a JSON number"
    if type(hours) is not int:
        errors["hours"] = "Must be a JSON number"
    if type(start_hour) is int and type(hours) is int:
        slot_error = pricing.check_slot(start_hour, hours)
        if slot_error:
            errors["slot"] = slot_error
    return (court_id, play_date, start_hour, hours), errors


def active_court(connection, court_id):
    return connection.execute(
        "SELECT id, name, sport, price_per_hour FROM courts "
        "WHERE id = ? AND is_active = 1",
        (court_id,),
    ).fetchone()


def booking_conflict(connection, court_id, play_date, start_hour, hours):
    return connection.execute(
        """SELECT 1 FROM bookings
           WHERE court_id = ? AND play_date = ? AND status = 'booked'
             AND start_hour < ? AND start_hour + bookings.hours > ?
           LIMIT 1""",
        (court_id, play_date, start_hour + hours, start_hour),
    ).fetchone() is not None


def booking_json(row):
    return dict(row)


@app.get("/")
def home():
    return send_from_directory(BASE_DIR / "static", "index.html")


@app.get("/api/health")
def health():
    return jsonify({"status": "ok", "env": APP_ENV})


@app.get("/api/courts")
def list_courts():
    sport = request.args.get("sport")
    with get_db() as connection:
        if sport:
            rows = connection.execute(
                "SELECT id, name, sport, price_per_hour FROM courts "
                "WHERE is_active = 1 AND sport = ? COLLATE NOCASE ORDER BY id",
                (sport,),
            ).fetchall()
        else:
            rows = connection.execute(
                "SELECT id, name, sport, price_per_hour FROM courts "
                "WHERE is_active = 1 ORDER BY id"
            ).fetchall()
    courts = [dict(row) for row in rows]
    return jsonify({"count": len(courts), "courts": courts})


@app.get("/api/courts/<int:court_id>")
def court_detail(court_id):
    with get_db() as connection:
        court = active_court(connection, court_id)
    if court is None:
        return json_error("Court not found", 404)
    return jsonify(dict(court))


@app.get("/api/courts/<int:court_id>/slots")
def court_slots(court_id):
    play_date = request.args.get("date", "")
    if not valid_date(play_date):
        return validation_error({"date": "Provide a real date in YYYY-MM-DD format"})
    with get_db() as connection:
        court = active_court(connection, court_id)
        if court is None:
            return json_error("Court not found", 404)
        booked = connection.execute(
            """SELECT start_hour, hours FROM bookings
               WHERE court_id = ? AND play_date = ? AND status = 'booked'""",
            (court_id, play_date),
        ).fetchall()
    unavailable = {
        hour
        for booking in booked
        for hour in range(booking["start_hour"], booking["start_hour"] + booking["hours"])
    }
    slots = [
        {"hour": hour, "available": hour not in unavailable}
        for hour in range(pricing.OPEN_HOUR, pricing.CLOSE_HOUR)
    ]
    return jsonify({"court_id": court_id, "date": play_date, "slots": slots})


@app.get("/api/quote")
def quote_endpoint():
    raw = {
        "court_id": request.args.get("court_id"),
        "date": request.args.get("date"),
        "start_hour": request.args.get("start_hour"),
        "hours": request.args.get("hours"),
    }
    errors = {}
    try:
        court_id = int(raw["court_id"])
        if court_id <= 0:
            raise ValueError
    except (TypeError, ValueError):
        errors["court_id"] = "Must be a positive number"
    play_date = raw["date"]
    if not valid_date(play_date):
        errors["date"] = "Must be a real date in YYYY-MM-DD format"
    parsed = {}
    for key in ("start_hour", "hours"):
        try:
            parsed[key] = int(raw[key])
            if str(parsed[key]) != raw[key]:
                raise ValueError
        except (TypeError, ValueError):
            errors[key] = "Must be a whole number"
    if "start_hour" in parsed and "hours" in parsed:
        slot_error = pricing.check_slot(parsed["start_hour"], parsed["hours"])
        if slot_error:
            errors["slot"] = slot_error
    if errors:
        return validation_error(errors)
    with get_db() as connection:
        court = active_court(connection, court_id)
    if court is None:
        return json_error("Court not found", 404)
    result = pricing.quote(court["price_per_hour"], play_date, parsed["start_hour"], parsed["hours"])
    return jsonify({
        "court_id": court_id,
        "date": play_date,
        "start_hour": parsed["start_hour"],
        "hours": parsed["hours"],
        **result,
    })


@app.post("/api/auth/register")
def register():
    data, error = json_body()
    if error:
        return error
    details = {}
    name = data.get("name")
    email = data.get("email")
    password = data.get("password")
    if not isinstance(name, str) or not 2 <= len(name.strip()) <= 60:
        details["name"] = "Must be between 2 and 60 characters"
    if not isinstance(email, str) or not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email.strip()):
        details["email"] = "Enter a valid email address"
    if (not isinstance(password, str) or len(password) < 8
            or not re.search(r"[A-Za-z]", password) or not re.search(r"\d", password)):
        details["password"] = "Must be at least 8 characters with a letter and a digit"
    if details:
        return validation_error(details)
    email = email.strip().lower()
    try:
        with get_db() as connection:
            cursor = connection.execute(
                "INSERT INTO users (name, email, password_hash, role) "
                "VALUES (?, ?, ?, 'customer')",
                (name.strip(), email, generate_password_hash(password)),
            )
            user_id = cursor.lastrowid
    except sqlite3.IntegrityError:
        return json_error("Email already registered", 409)
    session.clear()
    session["user_id"] = user_id
    return jsonify({"user": current_user()}), 201


@app.post("/api/auth/login")
def login():
    data, error = json_body()
    if error:
        return error
    email = data.get("email")
    password = data.get("password")
    if not isinstance(email, str) or not isinstance(password, str):
        return json_error("Invalid email or password", 401)
    with get_db() as connection:
        user = connection.execute(
            "SELECT id, password_hash FROM users WHERE email = ? COLLATE NOCASE",
            (email.strip(),),
        ).fetchone()
    if user is None or not check_password_hash(user["password_hash"], password):
        return json_error("Invalid email or password", 401)
    session.clear()
    session["user_id"] = user["id"]
    return jsonify({"user": current_user()}), 200


@app.post("/api/auth/logout")
def logout():
    session.clear()
    return jsonify({"status": "logged out"})


@app.get("/api/auth/me")
@login_required
def auth_me():
    return jsonify({"user": current_user()})


@app.post("/api/bookings")
@login_required
def create_booking():
    data, error = json_body()
    if error:
        return error
    (court_id, play_date, start_hour, hours), details = parse_booking_values(data)
    if details:
        return validation_error(details)
    with get_db() as connection:
        court = active_court(connection, court_id)
        if court is None:
            return json_error("Court not found", 404)
        connection.execute("BEGIN IMMEDIATE")
        if booking_conflict(connection, court_id, play_date, start_hour, hours):
            return json_error("Slot already booked", 409)
        amount = pricing.quote(court["price_per_hour"], play_date, start_hour, hours)["total"]
        cursor = connection.execute(
            """INSERT INTO bookings
               (user_id, court_id, play_date, start_hour, hours, amount, status)
               VALUES (?, ?, ?, ?, ?, ?, 'booked')""",
            (session["user_id"], court_id, play_date, start_hour, hours, amount),
        )
        booking_id = cursor.lastrowid
        row = connection.execute(
            """SELECT b.id, b.user_id, b.court_id, c.name AS court_name,
                      b.play_date, b.start_hour, b.hours, b.amount, b.status
               FROM bookings b JOIN courts c ON c.id = b.court_id WHERE b.id = ?""",
            (booking_id,),
        ).fetchone()
    return jsonify(booking_json(row)), 201


@app.get("/api/bookings/mine")
@login_required
def my_bookings():
    with get_db() as connection:
        rows = connection.execute(
            """SELECT b.id, b.user_id, b.court_id, c.name AS court_name,
                      b.play_date, b.start_hour, b.hours, b.amount, b.status
               FROM bookings b JOIN courts c ON c.id = b.court_id
               WHERE b.user_id = ? ORDER BY b.play_date, b.start_hour""",
            (session["user_id"],),
        ).fetchall()
    bookings = [booking_json(row) for row in rows]
    return jsonify({"count": len(bookings), "bookings": bookings})


@app.post("/api/bookings/<int:booking_id>/cancel")
@login_required
def cancel_booking(booking_id):
    with get_db() as connection:
        booking = connection.execute(
            """SELECT b.id, b.user_id, b.court_id, c.name AS court_name,
                      b.play_date, b.start_hour, b.hours, b.amount, b.status
               FROM bookings b JOIN courts c ON c.id = b.court_id WHERE b.id = ?""",
            (booking_id,),
        ).fetchone()
        if booking is None:
            return json_error("Booking not found", 404)
        user = connection.execute(
            "SELECT role FROM users WHERE id = ?", (session["user_id"],)
        ).fetchone()
        if booking["user_id"] != session["user_id"] and user["role"] != "staff":
            return json_error("Not your booking", 403)
        if booking["status"] == "cancelled":
            return json_error("Booking already cancelled", 409)
        connection.execute(
            "UPDATE bookings SET status = 'cancelled' WHERE id = ?", (booking_id,)
        )
        updated = dict(booking)
        updated["status"] = "cancelled"
    return jsonify(updated)


@app.get("/api/admin/bookings")
@staff_required
def admin_bookings():
    play_date = request.args.get("date", "")
    if not valid_date(play_date):
        return validation_error({"date": "Provide a real date in YYYY-MM-DD format"})
    with get_db() as connection:
        rows = connection.execute(
            """SELECT b.id, b.user_id, b.court_id, c.name AS court_name,
                      u.name AS customer_name, b.play_date, b.start_hour,
                      b.hours, b.amount, b.status
               FROM bookings b JOIN courts c ON c.id = b.court_id
               JOIN users u ON u.id = b.user_id
               WHERE b.play_date = ?
               ORDER BY b.court_id, b.start_hour""",
            (play_date,),
        ).fetchall()
    bookings = [booking_json(row) for row in rows]
    return jsonify({"count": len(bookings), "bookings": bookings})


@app.errorhandler(404)
def not_found(_error):
    return json_error("Not found", 404)


@app.errorhandler(405)
def method_not_allowed(_error):
    return json_error("Method not allowed", 405)


@app.errorhandler(500)
def internal_error(_error):
    return json_error("Internal server error", 500)


if not Path(DATABASE_PATH).exists():
    init_db()


if __name__ == "__main__":
    app.run(debug=False)
