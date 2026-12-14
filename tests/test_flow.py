"""AI-assisted integration tests for the full JRBA booking journey."""

import app as arena
import pytest


@pytest.fixture
def client():
    arena.init_db()
    arena.app.config.update(TESTING=True, SECRET_KEY="flow-test-secret")
    return arena.app.test_client()


def register_player(client, email):
    return client.post("/api/auth/register", json={
        "name": "Flow Player", "email": email, "password": "player123",
    })


def test_customer_booking_journey(client):
    registered = register_player(client, "journey@example.com")
    assert registered.status_code == 201
    me = client.get("/api/auth/me")
    assert me.status_code == 200
    assert me.get_json()["user"]["email"] == "journey@example.com"

    slots = client.get("/api/courts/4/slots?date=2026-12-16").get_json()["slots"]
    assert len(slots) == 16
    assert slots[4] == {"hour": 10, "available": True}

    booking = client.post("/api/bookings", json={
        "court_id": 4,
        "date": "2026-12-16",
        "start_hour": 10,
        "hours": 2,
        "amount": 1,
    })
    assert booking.status_code == 201
    booking_data = booking.get_json()
    assert booking_data["amount"] == 944
    booking_id = booking_data["id"]

    updated_slots = client.get("/api/courts/4/slots?date=2026-12-16").get_json()["slots"]
    assert updated_slots[4:6] == [
        {"hour": 10, "available": False}, {"hour": 11, "available": False}
    ]
    mine = client.get("/api/bookings/mine").get_json()
    assert mine["count"] == 1
    assert mine["bookings"][0]["id"] == booking_id

    cancelled = client.post(f"/api/bookings/{booking_id}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.get_json()["status"] == "cancelled"
    freed_slots = client.get("/api/courts/4/slots?date=2026-12-16").get_json()["slots"]
    assert freed_slots[4:6] == [
        {"hour": 10, "available": True}, {"hour": 11, "available": True}
    ]

    assert client.post("/api/auth/logout").get_json() == {"status": "logged out"}
    assert client.get("/api/bookings/mine").status_code == 401


def test_customer_cannot_cancel_another_customers_booking(client):
    owner = client
    login_response = owner.post("/api/auth/login", json={
        "email": "arun@example.com", "password": "Arun@2026",
    })
    assert login_response.status_code == 200
    target_booking = 3  # Seed booking 3 belongs to Farhan.
    owner.post("/api/auth/logout")
    assert register_player(owner, "another@example.com").status_code == 201
    response = owner.post(f"/api/bookings/{target_booking}/cancel")
    assert response.status_code == 403
    assert response.get_json() == {"error": "Not your booking"}
