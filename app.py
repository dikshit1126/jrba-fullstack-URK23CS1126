"""Flask API and web application for Aadukalam Sports Arena."""

from contextlib import contextmanager
from datetime import date, datetime, time
import hmac
import os
from pathlib import Path
import secrets
import sqlite3
from zoneinfo import ZoneInfo

import click
from flask import Flask, jsonify, render_template, request, session
from werkzeug.security import check_password_hash, generate_password_hash


BASE_DIR = Path(__file__).resolve().parent
DATABASE = Path(os.environ.get("DATABASE_PATH", BASE_DIR / "aadukalam.db"))
SPORTS = ("football", "badminton", "cricket")
OPENING_HOUR = 7
CLOSING_HOUR = 22
SLOT_HOURS = 1
ARENA_TIMEZONE = ZoneInfo("Asia/Kolkata")

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.environ.get("SECRET_KEY", "local-development-key-change-before-deploying"),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("SESSION_COOKIE_SECURE", "false").lower() == "true",
    MAX_CONTENT_LENGTH=16 * 1024 * 1024,
)


@contextmanager
def get_db_connection():
    """Open a SQLite connection with foreign key checks enabled."""
    connection = sqlite3.connect(DATABASE, timeout=10)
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
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    with get_db_connection() as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'customer'
                    CHECK (role IN ('customer', 'staff')),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE TABLE IF NOT EXISTS courts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                sport TEXT NOT NULL
                    CHECK (sport IN ('football', 'badminton', 'cricket')),
                price_per_hour INTEGER NOT NULL CHECK (price_per_hour >= 0),
                is_active INTEGER NOT NULL DEFAULT 1
                    CHECK (is_active IN (0, 1))
            );

            CREATE TABLE IF NOT EXISTS bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL REFERENCES users(id),
                court_id INTEGER NOT NULL REFERENCES courts(id),
                booking_date TEXT NOT NULL,
                start_time TEXT NOT NULL,
                end_time TEXT NOT NULL,
                total_price INTEGER NOT NULL CHECK (total_price >= 0),
                status TEXT NOT NULL DEFAULT 'confirmed'
                    CHECK (status IN ('confirmed', 'cancelled')),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );

            CREATE INDEX IF NOT EXISTS idx_bookings_court_date
                ON bookings(court_id, booking_date, status);
            CREATE INDEX IF NOT EXISTS idx_bookings_user_date
                ON bookings(user_id, booking_date);
            """
        )
        court_count = connection.execute("SELECT COUNT(*) FROM courts").fetchone()[0]
        if court_count == 0:
            connection.executemany(
                "INSERT INTO courts (name, sport, price_per_hour) VALUES (?, ?, ?)",
                [
                    ("Football Pitch 1", "football", 1200),
                    ("Badminton Court 1", "badminton", 300),
                    ("Badminton Court 2", "badminton", 300),
                    ("Cricket Practice Pitch", "cricket", 1000),
                ],
            )


def error(message, status=400):
    return jsonify({"error": message}), status


def request_data():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def arena_now():
    return datetime.now(ARENA_TIMEZONE)


def valid_iso_date(value):
    try:
        parsed = date.fromisoformat(value)
        return parsed if parsed.isoformat() == value else None
    except (TypeError, ValueError):
        return None


def get_current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    with get_db_connection() as connection:
        row = connection.execute(
            "SELECT id, name, email, role FROM users WHERE id = ?", (user_id,)
        ).fetchone()
    return dict(row) if row else None


def require_user(staff_only=False):
    user = get_current_user()
    if user is None:
        return None, error("Please log in to continue.", 401)
    if staff_only and user["role"] != "staff":
        return None, error("Staff access is required.", 403)
    return user, None


@app.before_request
def protect_api_writes():
    if "csrf_token" not in session:
        session["csrf_token"] = secrets.token_urlsafe(32)
    if request.path.startswith("/api/") and request.method in {"POST", "PUT", "PATCH", "DELETE"}:
        supplied = request.headers.get("X-CSRF-Token", "")
        if not hmac.compare_digest(supplied, session["csrf_token"]):
            return error("Invalid or missing CSRF token.", 403)


@app.get("/")
def home():
    return render_template("index.html")


@app.get("/api/health")
def health():
    return jsonify({"status": "ok"})


@app.get("/api/session")
def session_info():
    return jsonify({"user": get_current_user(), "csrf_token": session["csrf_token"]})


@app.post("/api/auth/register")
def register():
    data = request_data()
    name = data.get("name", "")
    email = data.get("email", "")
    password = data.get("password", "")
    if not isinstance(name, str) or not name.strip() or len(name.strip()) > 100:
        return error("Enter a name between 1 and 100 characters.")
    if not isinstance(email, str):
        return error("Enter a valid email address.")
    name = name.strip()
    email = email.strip().lower()
    if len(email) > 254 or "@" not in email or email.startswith("@") or email.endswith("@"):
        return error("Enter a valid email address.")
    if not isinstance(password, str) or len(password) < 8 or len(password) > 256:
        return error("Password must be between 8 and 256 characters.")
    try:
        with get_db_connection() as connection:
            cursor = connection.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                (name, email, generate_password_hash(password)),
            )
            user_id = cursor.lastrowid
    except sqlite3.IntegrityError:
        return error("An account with that email already exists.", 409)
    session.clear()
    session["user_id"] = user_id
    session["csrf_token"] = secrets.token_urlsafe(32)
    return jsonify({"user": get_current_user(), "csrf_token": session["csrf_token"]}), 201


@app.post("/api/auth/login")
def login():
    data = request_data()
    email = str(data.get("email", "")).strip().lower()
    password = data.get("password", "")
    with get_db_connection() as connection:
        row = connection.execute(
            "SELECT id, password_hash FROM users WHERE email = ?", (email,)
        ).fetchone()
    if row is None or not isinstance(password, str) or not check_password_hash(row["password_hash"], password):
        return error("Email or password is incorrect.", 401)
    session.clear()
    session["user_id"] = row["id"]
    session["csrf_token"] = secrets.token_urlsafe(32)
    return jsonify({"user": get_current_user(), "csrf_token": session["csrf_token"]})


@app.post("/api/auth/logout")
def logout():
    session.clear()
    return jsonify({"message": "You have been logged out."})


@app.get("/api/courts")
def list_courts():
    sport = request.args.get("sport", "").lower()
    if sport and sport not in SPORTS:
        return error("Sport must be football, badminton, or cricket.")
    with get_db_connection() as connection:
        if sport:
            rows = connection.execute(
                "SELECT id, name, sport, price_per_hour FROM courts WHERE is_active = 1 AND sport = ? ORDER BY name",
                (sport,),
            ).fetchall()
        else:
            rows = connection.execute(
                "SELECT id, name, sport, price_per_hour FROM courts WHERE is_active = 1 ORDER BY sport, name"
            ).fetchall()
    return jsonify([dict(row) for row in rows])


def slots_for_court(connection, court_id, booking_date, duration_hours=1):
    now = arena_now()
    current_time = now.time().replace(second=0, microsecond=0)
    slots = []
    for hour in range(OPENING_HOUR, CLOSING_HOUR - duration_hours + 1, SLOT_HOURS):
        start = time(hour).strftime("%H:%M")
        end = time(hour + duration_hours).strftime("%H:%M")
        is_past = booking_date == now.date().isoformat() and time(hour) <= current_time
        conflict = connection.execute(
            """SELECT 1 FROM bookings WHERE court_id = ? AND booking_date = ?
               AND status = 'confirmed' AND start_time < ? AND end_time > ? LIMIT 1""",
            (court_id, booking_date, end, start),
        ).fetchone()
        slots.append({
            "start_time": start,
            "end_time": end,
            "available": conflict is None and not is_past,
            "reason": "Past" if is_past else "Full" if conflict else "",
        })
    return slots


@app.get("/api/availability")
def availability():
    raw_date = request.args.get("date", "")
    selected_date = valid_iso_date(raw_date)
    if selected_date is None:
        return error("Provide a date in YYYY-MM-DD format.")
    if selected_date < arena_now().date():
        return error("Choose today or a future date.")
    try:
        duration_hours = int(request.args.get("duration_hours", "1"))
    except ValueError:
        return error("Duration must be 1 or 2 hours.")
    if duration_hours not in (1, 2):
        return error("Duration must be 1 or 2 hours.")
    sport = request.args.get("sport", "").lower()
    if sport and sport not in SPORTS:
        return error("Sport must be football, badminton, or cricket.")
    with get_db_connection() as connection:
        query = "SELECT id, name, sport, price_per_hour FROM courts WHERE is_active = 1"
        params = []
        if sport:
            query += " AND sport = ?"
            params.append(sport)
        query += " ORDER BY sport, name"
        courts = connection.execute(query, params).fetchall()
        result = []
        for court in courts:
            item = dict(court)
            item["slots"] = slots_for_court(connection, court["id"], raw_date, duration_hours)
            result.append(item)
    return jsonify({
        "date": raw_date,
        "duration_hours": duration_hours,
        "opening_time": "07:00",
        "closing_time": "22:00",
        "courts": result,
    })


@app.post("/api/bookings")
def create_booking():
    user, response = require_user()
    if response:
        return response
    data = request_data()
    selected_date = valid_iso_date(data.get("date"))
    court_id = data.get("court_id")
    start_time = data.get("start_time")
    try:
        duration_hours = int(data.get("duration_hours", 1))
    except (TypeError, ValueError):
        return error("Duration must be 1 or 2 hours.")
    if duration_hours not in (1, 2):
        return error("Duration must be 1 or 2 hours.")
    if selected_date is None or selected_date < arena_now().date():
        return error("Choose a valid date that is today or in the future.")
    try:
        court_id = int(court_id)
        parsed_time = datetime.strptime(start_time, "%H:%M").time()
        if parsed_time.strftime("%H:%M") != start_time:
            raise ValueError
    except (TypeError, ValueError):
        return error("Choose a valid court and start time.")
    hour = parsed_time.hour
    if parsed_time.minute != 0 or hour < OPENING_HOUR or hour + duration_hours > CLOSING_HOUR:
        return error("Bookings are available from 07:00 and must finish by 22:00.")
    end_time = time(hour + duration_hours).strftime("%H:%M")
    with get_db_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        court = connection.execute(
            "SELECT id, price_per_hour FROM courts WHERE id = ? AND is_active = 1", (court_id,)
        ).fetchone()
        if court is None:
            return error("That court is not available.", 404)
        if selected_date == arena_now().date() and parsed_time <= arena_now().time().replace(second=0, microsecond=0):
            return error("Choose a future time slot.")
        conflict = connection.execute(
            """SELECT 1 FROM bookings WHERE court_id = ? AND booking_date = ?
               AND status = 'confirmed' AND start_time < ? AND end_time > ?""",
            (court_id, selected_date.isoformat(), end_time, start_time),
        ).fetchone()
        if conflict:
            return error("That time slot was just booked. Choose another slot.", 409)
        cursor = connection.execute(
            """INSERT INTO bookings
               (user_id, court_id, booking_date, start_time, end_time, total_price)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                user["id"], court_id, selected_date.isoformat(), start_time, end_time,
                court["price_per_hour"] * duration_hours,
            ),
        )
        booking_id = cursor.lastrowid
        booking = connection.execute(
            """SELECT b.id, b.booking_date, b.start_time, b.end_time, b.total_price,
                      b.status, c.name AS court_name, c.sport
               FROM bookings b JOIN courts c ON c.id = b.court_id WHERE b.id = ?""",
            (booking_id,),
        ).fetchone()
    booking = dict(booking)
    booking["duration_hours"] = duration_hours
    return jsonify({"booking": booking}), 201


def booking_query(connection, where_clause="", params=()):
    sql = """SELECT b.id, b.booking_date, b.start_time, b.end_time, b.total_price,
                    b.status, b.created_at, c.id AS court_id, c.name AS court_name,
                    c.sport, u.id AS user_id, u.name AS customer_name, u.email AS customer_email
             FROM bookings b JOIN courts c ON c.id = b.court_id
             JOIN users u ON u.id = b.user_id"""
    if where_clause:
        sql += " WHERE " + where_clause
    sql += " ORDER BY b.booking_date DESC, b.start_time DESC, b.id DESC"
    return [dict(row) for row in connection.execute(sql, params).fetchall()]


@app.get("/api/bookings")
def list_bookings():
    user, response = require_user()
    if response:
        return response
    with get_db_connection() as connection:
        if user["role"] == "staff":
            bookings = booking_query(connection)
        else:
            bookings = booking_query(connection, "b.user_id = ?", (user["id"],))
    return jsonify(bookings)


@app.delete("/api/bookings/<int:booking_id>")
def cancel_booking(booking_id):
    user, response = require_user()
    if response:
        return response
    with get_db_connection() as connection:
        booking = connection.execute(
            "SELECT user_id, status, booking_date, start_time FROM bookings WHERE id = ?",
            (booking_id,),
        ).fetchone()
        if booking is None:
            return error("Booking not found.", 404)
        if booking["user_id"] != user["id"] and user["role"] != "staff":
            return error("You can only cancel your own bookings.", 403)
        if booking["status"] != "confirmed":
            return error("This booking is already cancelled.", 409)
        connection.execute("UPDATE bookings SET status = 'cancelled' WHERE id = ?", (booking_id,))
    return jsonify({"message": "Booking cancelled."})


@app.get("/api/staff/bookings")
def staff_bookings():
    user, response = require_user(staff_only=True)
    if response:
        return response
    with get_db_connection() as connection:
        bookings = booking_query(connection)
    return jsonify(bookings)


@app.cli.command("create-staff")
def create_staff():
    """Create a staff login without exposing staff privileges at registration."""
    email = click.prompt("Staff email").strip().lower()
    name = click.prompt("Staff name").strip()
    password = click.prompt("Staff password", hide_input=True, confirmation_prompt=True)
    if not name or len(name) > 100 or "@" not in email or not 8 <= len(password) <= 256:
        raise click.ClickException("Enter a valid name and email, and use a password of at least 8 characters.")
    try:
        with get_db_connection() as connection:
            connection.execute(
                "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'staff')",
                (name, email, generate_password_hash(password)),
            )
    except sqlite3.IntegrityError as exc:
        raise click.ClickException("That email address is already registered.") from exc
    click.echo(f"Staff account created for {email}.")


init_db()


if __name__ == "__main__":
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1")
