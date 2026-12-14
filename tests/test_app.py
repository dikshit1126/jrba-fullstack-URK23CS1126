"""AI-assisted (OpenAI Codex) API regression tests, reviewed against the JRBA brief."""

import os
import re
import sqlite3
import subprocess
import sys
from pathlib import Path
os.environ["DATABASE_PATH"] = "test_arena.db"  # assessment tests use their own database

import pytest
import app as arena
import pricing


@pytest.fixture
def client():
    arena.init_db()
    arena.app.config.update(TESTING=True, SECRET_KEY="test-secret")
    return arena.app.test_client()


def login(client, email, password):
    return client.post("/api/auth/login", json={"email": email, "password": password})


def test_health(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ok", "env": arena.APP_ENV}


def test_homepage_contains_assessment_ids_and_script_order(client):
    response = client.get("/")
    html = response.get_data(as_text=True)
    assert response.status_code == 200
    for element_id in (
        "login-form", "register-form", "court-select", "date-input", "hours-select",
        "slots", "quote", "book-btn", "my-bookings", "message", "user-info", "logout-btn",
    ):
        assert f'id="{element_id}"' in html
    assert html.index("/static/quote.js") < html.index("/static/app.js")


def test_quote_weekday_morning():
    assert pricing.quote(400, "2026-12-14", 7, 1)["total"] == 472


def test_courts_returns_active_only_in_id_order(client):
    result = client.get("/api/courts").get_json()
    assert result["count"] == 5
    assert [court["id"] for court in result["courts"]] == [1, 2, 3, 4, 5]
    assert set(result["courts"][0]) == {"id", "name", "sport", "price_per_hour"}


def test_court_sport_filter_is_case_insensitive(client):
    result = client.get("/api/courts?sport=badminton").get_json()
    assert result["count"] == 2


def test_inactive_court_is_not_found(client):
    response = client.get("/api/courts/6")
    assert response.status_code == 404
    assert response.get_json() == {"error": "Court not found"}


def test_seeded_slots_cover_six_am_through_nine_pm(client):
    response = client.get("/api/courts/1/slots?date=2026-12-12")
    result = response.get_json()
    assert response.status_code == 200
    assert len(result["slots"]) == 16
    assert [slot["hour"] for slot in result["slots"]] == list(range(6, 22))
    assert [slot["hour"] for slot in result["slots"] if not slot["available"]] == [18, 19, 20]


def test_slot_date_validation(client):
    response = client.get("/api/courts/1/slots?date=2026-02-30")
    assert response.status_code == 400
    assert "date" in response.get_json()["details"]


def test_unknown_route_and_method_use_json_errors(client):
    missing = client.get("/api/not-a-route")
    wrong_method = client.delete("/api/courts")
    assert missing.status_code == 404
    assert missing.get_json() == {"error": "Not found"}
    assert wrong_method.status_code == 405
    assert wrong_method.get_json() == {"error": "Method not allowed"}


def test_me_requires_authentication(client):
    response = client.get("/api/auth/me")
    assert response.status_code == 401
    assert response.get_json() == {"error": "Login required"}


def test_register_ignores_requested_staff_role_and_hashes_password(client):
    response = client.post("/api/auth/register", json={
        "name": "New Player", "email": "new@example.com",
        "password": "secure123", "role": "staff",
    })
    assert response.status_code == 201
    assert response.get_json()["user"]["role"] == "customer"
    with arena.get_db() as connection:
        saved = connection.execute(
            "SELECT password_hash FROM users WHERE email = ?", ("new@example.com",)
        ).fetchone()["password_hash"]
    assert saved != "secure123"


def test_register_duplicate_email_returns_409(client):
    response = client.post("/api/auth/register", json={
        "name": "Another Player", "email": "ARUN@example.com",
        "password": "secure123",
    })
    assert response.status_code == 409
    assert response.get_json() == {"error": "Email already registered"}


def test_register_rejects_non_json_body(client):
    response = client.post("/api/auth/register", data="name=Player", content_type="text/plain")
    assert response.status_code == 400
    assert response.get_json() == {"error": "Request body must be JSON"}


def test_login_uses_same_error_for_unknown_email_and_wrong_password(client):
    unknown = login(client, "missing@example.com", "anything123")
    wrong = login(client, "arun@example.com", "wrongpass123")
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.get_json() == wrong.get_json() == {"error": "Invalid email or password"}


def test_auth_cookie_is_httponly_and_samesite_lax(client):
    login(client, "arun@example.com", "Arun@2026")
    cookie = client.get_cookie("session")
    assert cookie is not None
    assert cookie.http_only is True
    assert cookie.same_site == "Lax"


def test_customer_gets_403_from_admin_endpoint(client):
    login(client, "arun@example.com", "Arun@2026")
    response = client.get("/api/admin/bookings?date=2026-12-12")
    assert response.status_code == 403
    assert response.get_json() == {"error": "Staff only"}


def test_slots_endpoint_reports_invalid_date_when_missing(client):
    response = client.get("/api/courts/1/slots")
    assert response.status_code == 400
    assert response.get_json()["error"] == "Validation failed"


def test_quote_missing_fields_returns_validation_details(client):
    response = client.get("/api/quote")
    assert response.status_code == 400
    assert set(response.get_json()["details"]) == {"court_id", "date", "start_hour", "hours"}


def test_quote_api_matches_contract_for_weekday_peak_hours(client):
    response = client.get(
        "/api/quote?court_id=1&date=2026-12-14&start_hour=18&hours=2"
    )
    assert response.status_code == 200
    assert response.get_json() == {
        "court_id": 1,
        "date": "2026-12-14",
        "start_hour": 18,
        "hours": 2,
        "lines": [{"hour": 18, "rate": 1500}, {"hour": 19, "rate": 1500}],
        "subtotal": 3000,
        "gst": 540,
        "total": 3540,
    }


def test_customer_can_book_nine_pm_one_hour_and_server_ignores_amount(client):
    login(client, "arun@example.com", "Arun@2026")
    response = client.post("/api/bookings", json={
        "court_id": 5,
        "date": "2026-12-21",
        "start_hour": 21,
        "hours": 1,
        "amount": 1,
    })
    assert response.status_code == 201
    assert response.get_json()["amount"] == 443


def test_booking_overlap_returns_409(client):
    login(client, "arun@example.com", "Arun@2026")
    first = client.post("/api/bookings", json={
        "court_id": 1, "date": "2026-12-21", "start_hour": 16, "hours": 2,
    })
    overlap = client.post("/api/bookings", json={
        "court_id": 1, "date": "2026-12-21", "start_hour": 17, "hours": 1,
    })
    assert first.status_code == 201
    assert overlap.status_code == 409
    assert overlap.get_json() == {"error": "Slot already booked"}


def test_staff_admin_can_view_bookings_for_date(client):
    login(client, "nandhini@aadukalam.in", "Staff@2026")
    response = client.get("/api/admin/bookings?date=2026-12-12")
    assert response.status_code == 200
    assert response.get_json()["count"] == 4
    assert response.get_json()["bookings"][0]["customer_name"] == "Arun Kumar"


def test_sql_queries_match_expected_seed_results(client):
    blocks = re.split(r"-- Q[1-5]\s*", (Path(__file__).parents[1] / "queries.sql").read_text())[1:]
    assert len(blocks) == 5
    with arena.get_db() as connection:
        q1 = connection.execute(blocks[0]).fetchall()
        q3 = connection.execute(blocks[2]).fetchall()
    assert [row["id"] for row in q1] == [2, 1, 3, 4, 5]
    assert [tuple(row) for row in q3] == [
        ("Turf B (7-a-side)", 1, 6726),
        ("Turf A (5-a-side)", 2, 5664),
        ("Badminton Court 1", 2, 1534),
        ("Cricket Net", 1, 443),
        ("Badminton Court 2", 0, 0),
    ]


def test_database_constraints_reject_invalid_booking_hours(client):
    with arena.get_db() as connection:
        with pytest.raises(sqlite3.IntegrityError):
            connection.execute(
                """INSERT INTO bookings
                   (user_id, court_id, play_date, start_hour, hours, amount, status)
                   VALUES (2, 1, '2026-12-20', 20, 3, 1, 'booked')"""
            )


def test_production_requires_custom_secret_and_secure_cookie(tmp_path):
    root = Path(__file__).parents[1]
    env = os.environ.copy()
    env.update(APP_ENV="production", SECRET_KEY="dev-only-secret", DATABASE_PATH=str(tmp_path / "prod.db"))
    rejected = subprocess.run(
        [sys.executable, "-c", "import app"], cwd=root, env=env, capture_output=True, text=True
    )
    assert rejected.returncode != 0
    assert "SECRET_KEY must be set in production" in rejected.stderr

    env["SECRET_KEY"] = "test-production-secret"
    accepted = subprocess.run(
        [sys.executable, "-c", "import app; print(app.app.config['SESSION_COOKIE_SECURE'])"],
        cwd=root, env=env, capture_output=True, text=True,
    )
    assert accepted.returncode == 0
    assert accepted.stdout.strip() == "True"
