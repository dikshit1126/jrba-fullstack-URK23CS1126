import pytest

import app as app_module


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(app_module, "DATABASE", tmp_path / "test.sqlite3")
    app_module.app.config.update(TESTING=True, SECRET_KEY="test-secret")
    app_module.init_db()
    with app_module.app.test_client() as test_client:
        yield test_client


def csrf_token(client):
    response = client.get("/api/session")
    assert response.status_code == 200
    return response.get_json()["csrf_token"]


def write(client, path, method="post", **kwargs):
    token = csrf_token(client)
    return getattr(client, method)(
        path,
        headers={"X-CSRF-Token": token},
        **kwargs,
    )


def register(client, email="player@example.com", password="secure-pass-123"):
    return write(
        client,
        "/api/auth/register",
        json={"name": "Player One", "email": email, "password": password},
    )


def test_home_and_seeded_courts(client):
    assert client.get("/").status_code == 200
    response = client.get("/api/courts")
    assert response.status_code == 200
    assert {court["sport"] for court in response.get_json()} == {
        "football", "badminton", "cricket"
    }


def test_registration_hashes_password_and_does_not_allow_staff_role(client):
    response = write(
        client,
        "/api/auth/register",
        json={
            "name": "Player One", "email": "player@example.com",
            "password": "secure-pass-123", "role": "staff",
        },
    )
    assert response.status_code == 201
    assert response.get_json()["user"]["role"] == "customer"
    with app_module.get_db_connection() as connection:
        saved_hash = connection.execute(
            "SELECT password_hash FROM users WHERE email = ?", ("player@example.com",)
        ).fetchone()[0]
    assert saved_hash != "secure-pass-123"


def test_registration_rejects_short_password(client):
    response = write(
        client,
        "/api/auth/register",
        json={"name": "Player", "email": "player@example.com", "password": "short"},
    )
    assert response.status_code == 400


def test_customer_can_log_in(client):
    assert register(client).status_code == 201
    client.post("/api/auth/logout", headers={"X-CSRF-Token": csrf_token(client)}, json={})
    response = write(
        client,
        "/api/auth/login",
        json={"email": "player@example.com", "password": "secure-pass-123"},
    )
    assert response.status_code == 200
    assert response.get_json()["user"]["email"] == "player@example.com"


def test_write_requires_csrf_token(client):
    response = client.post(
        "/api/auth/register",
        json={"name": "Player", "email": "player@example.com", "password": "secure-pass-123"},
    )
    assert response.status_code == 403


def test_booking_requires_login(client):
    response = write(
        client,
        "/api/bookings",
        json={"court_id": 1, "date": "2099-06-01", "start_time": "10:00"},
    )
    assert response.status_code == 401


def test_customer_can_book_and_cancel_a_slot(client):
    assert register(client).status_code == 201
    booking_response = write(
        client,
        "/api/bookings",
        json={"court_id": 1, "date": "2099-06-01", "start_time": "10:00"},
    )
    assert booking_response.status_code == 201
    booking_id = booking_response.get_json()["booking"]["id"]

    availability = client.get("/api/availability?date=2099-06-01").get_json()
    football = next(court for court in availability["courts"] if court["id"] == 1)
    assert next(slot for slot in football["slots"] if slot["start_time"] == "10:00")["available"] is False

    cancelled = write(client, f"/api/bookings/{booking_id}", method="delete")
    assert cancelled.status_code == 200
    availability = client.get("/api/availability?date=2099-06-01").get_json()
    football = next(court for court in availability["courts"] if court["id"] == 1)
    assert next(slot for slot in football["slots"] if slot["start_time"] == "10:00")["available"] is True


def test_customer_cannot_double_book_a_court_slot(client):
    assert register(client).status_code == 201
    payload = {"court_id": 1, "date": "2099-06-01", "start_time": "10:00"}
    assert write(client, "/api/bookings", json=payload).status_code == 201
    assert write(client, "/api/bookings", json=payload).status_code == 409


def test_two_hour_booking_prices_and_blocks_the_full_duration(client):
    assert register(client).status_code == 201
    response = write(
        client,
        "/api/bookings",
        json={
            "court_id": 1, "date": "2099-06-01", "start_time": "10:00",
            "duration_hours": 2,
        },
    )
    assert response.status_code == 201
    booking = response.get_json()["booking"]
    assert booking["end_time"] == "12:00"
    assert booking["total_price"] == 2400

    availability = client.get("/api/availability?date=2099-06-01").get_json()
    football = next(court for court in availability["courts"] if court["id"] == 1)
    assert next(slot for slot in football["slots"] if slot["start_time"] == "10:00")["available"] is False
    assert next(slot for slot in football["slots"] if slot["start_time"] == "11:00")["available"] is False


def test_staff_can_view_all_bookings(client):
    assert register(client).status_code == 201
    booking = write(
        client,
        "/api/bookings",
        json={"court_id": 1, "date": "2099-06-01", "start_time": "10:00"},
    )
    assert booking.status_code == 201
    with app_module.get_db_connection() as connection:
        connection.execute(
            "INSERT INTO users (name, email, password_hash, role) VALUES (?, ?, ?, 'staff')",
            ("Arena Staff", "staff@example.com", "unused"),
        )
        staff_id = connection.execute(
            "SELECT id FROM users WHERE email = ?", ("staff@example.com",)
        ).fetchone()[0]
    with client.session_transaction() as flask_session:
        flask_session["user_id"] = staff_id
    response = client.get("/api/staff/bookings")
    assert response.status_code == 200
    assert len(response.get_json()) == 1
