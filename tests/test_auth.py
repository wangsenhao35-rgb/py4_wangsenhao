"""Tests for authentication, access protection and per-user data isolation."""

import sqlite3

from fastapi.testclient import TestClient

from app import auth, db
from app.main import app
from conftest import login, register


def test_anonymous_pages_redirect_to_login(client):
    for path in ["/", "/habits/new", "/habits/1", "/habits/1/edit"]:
        response = client.get(path, follow_redirects=False)
        assert response.status_code == 303
        assert response.headers["location"] == f"/login?next={path}"

    response = client.post("/habits", data={"name": "x"}, follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"].startswith("/login")

    login_page = client.get("/login")
    assert login_page.status_code == 200
    assert "Log in" in login_page.text
    register_page = client.get("/register")
    assert register_page.status_code == 200
    assert "Create an account" in register_page.text


def test_anonymous_api_returns_401(client):
    today = db.local_today().isoformat()
    requests = [
        ("GET", "/api/me", None),
        ("GET", "/api/habits", None),
        ("POST", "/api/habits", {"name": "x"}),
        ("GET", "/api/habits/1", None),
        ("PUT", "/api/habits/1", {"name": "x", "goal": ""}),
        ("PATCH", "/api/habits/1", {"name": "x"}),
        ("DELETE", "/api/habits/1", None),
        ("GET", "/api/habits/1/checkins", None),
        ("POST", "/api/habits/1/checkins", {"date": today}),
        ("GET", "/api/habits/1/stats", None),
        ("GET", "/api/checkins", None),
        ("GET", "/api/checkins/1", None),
        ("DELETE", "/api/checkins/1", None),
    ]
    for method, path, body in requests:
        response = client.request(method, path, json=body)
        assert response.status_code == 401, (method, path, response.status_code)
        assert response.json() == {"detail": "Not authenticated."}


def test_register_hashes_password_and_logs_in(client, db_path):
    response = register(client, follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/"
    assert "habits_session" in client.cookies

    page = client.get("/")
    assert page.status_code == 200
    assert "alice" in page.text
    assert "Read 20 pages" in page.text  # private demo copy for the new user

    me = client.get("/api/me")
    assert me.status_code == 200
    assert me.json()["username"] == "alice"

    connection = sqlite3.connect(db_path)
    stored = connection.execute(
        "SELECT password_hash FROM users WHERE username = 'alice'"
    ).fetchone()[0]
    connection.close()
    assert stored.startswith("pbkdf2_sha256$200000$")
    assert "password123" not in stored
    assert auth.verify_password("password123", stored)
    assert not auth.verify_password("wrong-password", stored)


def test_register_validation_and_duplicate_username(client):
    short_password = register(client, "alice", "short")
    assert short_password.status_code == 422
    assert "at least 8" in short_password.text

    mismatch = client.post(
        "/register",
        data={"username": "alice", "password": "password123", "password_confirm": "different1"},
    )
    assert mismatch.status_code == 422
    assert "do not match" in mismatch.text

    bad_username = register(client, "a!", "password123")
    assert bad_username.status_code == 422

    first = register(client, follow_redirects=False)
    assert first.status_code == 303
    client.post("/logout")

    duplicate = register(client, "ALICE", "password456")
    assert duplicate.status_code == 422
    assert "already taken" in duplicate.text
    # Still not logged in after the failed registration
    assert client.get("/", follow_redirects=False).status_code == 303


def test_login_logout_and_redirect_back(client):
    register(client, follow_redirects=False)
    logout = client.post("/logout", follow_redirects=False)
    assert logout.status_code == 303
    assert logout.headers["location"] == "/login"
    assert client.get("/", follow_redirects=False).status_code == 303
    assert client.get("/api/habits").status_code == 401

    wrong = login(client, "alice", "wrong-password")
    assert wrong.status_code == 401
    assert "Invalid username or password" in wrong.text

    unknown = login(client, "nobody", "password123")
    assert unknown.status_code == 401

    back = client.post(
        "/login",
        data={"username": "alice", "password": "password123", "next": "/habits/new"},
        follow_redirects=False,
    )
    assert back.status_code == 303
    assert back.headers["location"] == "/habits/new"
    assert client.get("/api/me").json()["username"] == "alice"

    # next must be a local path; external targets fall back to home
    client.post("/logout")
    safe = client.post(
        "/login",
        data={"username": "alice", "password": "password123", "next": "https://evil.example"},
        follow_redirects=False,
    )
    assert safe.status_code == 303
    assert safe.headers["location"] == "/"


def test_html_and_api_data_isolation_between_users(client):
    register(client, "alice", "password123", follow_redirects=False)
    created = client.post("/habits", data={"name": "Alice secret", "goal": "private"}, follow_redirects=False)
    assert created.status_code == 303
    alice_habit_id = int(created.headers["location"].rsplit("/", 1)[1])
    today = db.local_today().isoformat()
    assert client.post(f"/habits/{alice_habit_id}/checkins/toggle", data={"date": today}, follow_redirects=False).status_code == 303
    alice_habit = client.post("/api/habits", json={"name": "Alice API"}).json()
    alice_checkin = client.post(
        f"/api/habits/{alice_habit['id']}/checkins", json={"date": today}
    ).json()

    with TestClient(app) as bob:
        register(bob, "bob", "password789", follow_redirects=False)
        assert bob.get("/").status_code == 200
        bob_habits = bob.get("/api/habits").json()
        bob_habit_ids = {habit["id"] for habit in bob_habits}
        assert len(bob_habit_ids) == 4  # own copy of the demo habits
        assert alice_habit_id not in bob_habit_ids
        assert alice_habit["id"] not in bob_habit_ids
        assert "Alice secret" not in bob.get("/").text

        # HTML pages of another user's habit are hidden (404)
        assert bob.get(f"/habits/{alice_habit_id}").status_code == 404
        assert bob.get(f"/habits/{alice_habit_id}/edit").status_code == 404
        assert bob.post(f"/habits/{alice_habit_id}/edit", data={"name": "hacked"}).status_code == 404
        assert bob.post(f"/habits/{alice_habit_id}/delete").status_code == 404
        assert bob.post(f"/habits/{alice_habit_id}/checkins/toggle", data={"date": today}).status_code == 404

        # API of another user's resources is hidden (404)
        api_calls = [
            ("GET", f"/api/habits/{alice_habit_id}", None),
            ("PUT", f"/api/habits/{alice_habit_id}", {"name": "hacked", "goal": ""}),
            ("PATCH", f"/api/habits/{alice_habit_id}", {"name": "hacked"}),
            ("DELETE", f"/api/habits/{alice_habit_id}", None),
            ("GET", f"/api/habits/{alice_habit_id}/checkins", None),
            ("POST", f"/api/habits/{alice_habit_id}/checkins", {"date": today}),
            ("GET", f"/api/habits/{alice_habit_id}/stats", None),
            ("GET", f"/api/checkins/{alice_checkin['id']}", None),
            ("PUT", f"/api/checkins/{alice_checkin['id']}", {"date": today, "done": False}),
            ("PATCH", f"/api/checkins/{alice_checkin['id']}", {"done": False}),
            ("DELETE", f"/api/checkins/{alice_checkin['id']}", None),
        ]
        for method, path, body in api_calls:
            response = bob.request(method, path, json=body)
            assert response.status_code == 404, (method, path, response.status_code)

        # Bob's check-in list never contains Alice's rows
        bob_checkins = bob.get("/api/checkins").json()
        assert all(checkin["habit_id"] in bob_habit_ids for checkin in bob_checkins)
        assert alice_checkin["id"] not in {checkin["id"] for checkin in bob_checkins}

        # Bob toggling his own demo habit does not change Alice's copy
        bob_habit = bob_habits[0]
        bob.post(f"/habits/{bob_habit['id']}/checkins/toggle", data={"date": today})
        assert bob.get("/api/habits/" + str(alice_habit_id)).status_code == 404

    # Alice's data is unchanged by Bob's requests
    alice_after = client.get(f"/api/habits/{alice_habit_id}")
    assert alice_after.status_code == 200
    assert alice_after.json()["name"] == "Alice secret"
    assert len(client.get("/api/habits").json()) == 6  # 4 demo + 2 habits created by Alice


def test_protected_routes_require_explicit_session(client):
    # A forged/unknown user id in the session must not grant access
    from itsdangerous import TimestampSigner

    signer = TimestampSigner("test-secret-key-not-for-production")
    token = signer.sign('{"user_id": 999}').decode()
    client.cookies.set("habits_session", token)
    assert client.get("/", follow_redirects=False).status_code == 303
    assert client.get("/api/habits").status_code == 401


def test_docs_and_openapi_are_public(client):
    assert client.get("/docs").status_code == 200
    schema = client.get("/openapi.json")
    assert schema.status_code == 200
    paths = schema.json()["paths"]
    assert "/api/habits" in paths
    assert "/api/checkins" in paths
    assert "/api/me" in paths


def test_data_survives_restart(db_path):
    with TestClient(app) as first:
        register(first, follow_redirects=False)
        habit = first.post("/api/habits", json={"name": "Persistent habit"}).json()
        today = db.local_today().isoformat()
        first.post(f"/api/habits/{habit['id']}/checkins", json={"date": today})

    with TestClient(app) as second:
        assert second.get("/", follow_redirects=False).status_code == 303
        assert login(second, "alice", "password123").status_code == 303
        names = {item["name"] for item in second.get("/api/habits").json()}
        assert "Persistent habit" in names
        stats = second.get(f"/api/habits/{habit['id']}/stats").json()
        assert stats["done_today"] is True
