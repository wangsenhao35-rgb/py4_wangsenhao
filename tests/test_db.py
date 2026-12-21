"""Tests for the SQLite schema, password helpers and legacy migration."""

import sqlite3

import pytest

from app import auth, db


def test_password_hash_is_salted_and_verifiable():
    first = auth.hash_password("correct horse")
    second = auth.hash_password("correct horse")
    assert first != second  # different random salts
    assert first.startswith("pbkdf2_sha256$200000$")
    assert "correct horse" not in first
    assert auth.verify_password("correct horse", first)
    assert auth.verify_password("correct horse", second)
    assert not auth.verify_password("wrong", first)
    assert not auth.verify_password("correct horse", "not-a-valid-hash")


def test_credential_validation_helpers():
    assert auth.validate_username("alice") is None
    assert auth.validate_username("a.b-c_1") is None
    assert auth.validate_username("ab") is not None
    assert auth.validate_username("a" * 33) is not None
    assert auth.validate_username("bad name") is not None
    assert auth.validate_password("password") is None
    assert auth.validate_password("short") is not None
    assert auth.validate_password("x" * 129) is not None
    assert auth.safe_next_url("/habits/2") == "/habits/2"
    assert auth.safe_next_url("https://evil.example") == "/"
    assert auth.safe_next_url("//evil.example") == "/"
    assert auth.safe_next_url(None) == "/"


def test_schema_has_foreign_keys_and_unique_checkin(client, db_path):
    register = client.post(
        "/register",
        data={"username": "schema", "password": "password123", "password_confirm": "password123"},
    )
    assert register.status_code == 200

    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    habits_sql = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'habits'"
    ).fetchone()["sql"]
    checkins_sql = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'checkins'"
    ).fetchone()["sql"]
    users_sql = connection.execute(
        "SELECT sql FROM sqlite_master WHERE type = 'table' AND name = 'users'"
    ).fetchone()["sql"]
    assert "REFERENCES users(id) ON DELETE CASCADE" in habits_sql
    assert "REFERENCES users(id) ON DELETE CASCADE" in checkins_sql
    assert "REFERENCES habits(id) ON DELETE CASCADE" in checkins_sql
    assert "UNIQUE (habit_id, date)" in checkins_sql
    assert "UNIQUE COLLATE NOCASE" in users_sql

    # Foreign keys are enforced: a check-in for a missing habit fails.
    with pytest.raises(sqlite3.IntegrityError):
        with db.get_connection() as connection:
            connection.execute(
                "INSERT INTO checkins (user_id, habit_id, date, done) VALUES (1, 9999, '2026-01-01', 1)"
            )

    # Unique (habit_id, date) is enforced in the database.
    with db.get_connection() as connection:
        row = connection.execute(
            "SELECT habit_id, date FROM checkins WHERE user_id = 1 LIMIT 1"
        ).fetchone()
    with pytest.raises(sqlite3.IntegrityError):
        with db.get_connection() as connection:
            connection.execute(
                "INSERT INTO checkins (user_id, habit_id, date, done) VALUES (1, ?, ?, 1)",
                (row["habit_id"], row["date"]),
            )
    connection.close()


def test_legacy_single_user_schema_is_migrated(tmp_path, monkeypatch):
    legacy_path = tmp_path / "legacy.db"
    connection = sqlite3.connect(legacy_path)
    connection.execute(
        "CREATE TABLE habits (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, "
        "goal TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL DEFAULT (date('now')))"
    )
    connection.execute(
        "CREATE TABLE checkins (id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "habit_id INTEGER NOT NULL REFERENCES habits(id) ON DELETE CASCADE, "
        "date TEXT NOT NULL, done INTEGER NOT NULL DEFAULT 1, "
        "created_at TEXT NOT NULL DEFAULT (datetime('now')), UNIQUE(habit_id, date))"
    )
    connection.execute("INSERT INTO habits (name, goal) VALUES ('Old demo', 'x')")
    connection.commit()
    connection.close()

    monkeypatch.setenv("PY4_DB_PATH", str(legacy_path))
    db.init_db()

    connection = sqlite3.connect(legacy_path)
    connection.row_factory = sqlite3.Row
    tables = {
        row["name"]
        for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    }
    assert {"users", "habits", "checkins"} <= tables
    habit_columns = {row["name"] for row in connection.execute("PRAGMA table_info(habits)")}
    checkin_columns = {row["name"] for row in connection.execute("PRAGMA table_info(checkins)")}
    assert "user_id" in habit_columns and "user_id" in checkin_columns
    # Legacy shared demo rows are discarded; demo data is now created per user.
    assert connection.execute("SELECT COUNT(*) FROM habits").fetchone()[0] == 0
    assert connection.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0
    connection.close()
