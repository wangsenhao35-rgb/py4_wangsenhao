"""Shared pytest fixtures.

Every test runs against a temporary SQLite file created through the
``PY4_DB_PATH`` environment variable, so the working database (``app.db`` in the
project root) is never created or modified by the test suite.
"""

import pytest
from fastapi.testclient import TestClient

from app import db
from app.main import app

DEFAULT_USER = {"username": "alice", "password": "password123"}


@pytest.fixture(autouse=True, scope="session")
def working_database_untouched():
    """Fail the session if tests accidentally create the working database."""
    existed_before = db.DEFAULT_DB_PATH.exists()
    yield
    if not existed_before:
        assert not db.DEFAULT_DB_PATH.exists(), (
            f"Tests must not create the working database {db.DEFAULT_DB_PATH}"
        )


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    """Point the application at a fresh temporary database for one test."""
    path = tmp_path / "test_habits.db"
    monkeypatch.setenv("PY4_DB_PATH", str(path))
    monkeypatch.setenv("SECRET_KEY", "test-secret-key-not-for-production")
    return path


@pytest.fixture
def client(db_path):
    """Return a TestClient with startup/shutdown lifespan handled."""
    with TestClient(app) as test_client:
        yield test_client


def register(
    client: TestClient,
    username: str = DEFAULT_USER["username"],
    password: str = DEFAULT_USER["password"],
    follow_redirects: bool = True,
):
    """Register an account through the HTML form (logs the client in)."""
    return client.post(
        "/register",
        data={
            "username": username,
            "password": password,
            "password_confirm": password,
        },
        follow_redirects=follow_redirects,
    )


def login(client: TestClient, username: str, password: str, follow_redirects: bool = False):
    return client.post(
        "/login",
        data={"username": username, "password": password, "next": ""},
        follow_redirects=follow_redirects,
    )
