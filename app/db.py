"""SQLite connection and data access for the habit tracker."""

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .models import CREATE_HABITS_TABLE, Habit

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "app.db"

DEMO_HABITS = (
    ("Read 20 pages", "Read every day for at least 20 pages."),
    ("Morning run", "Run 3 km before breakfast."),
    ("Drink water", "Drink 8 glasses of water during the day."),
    ("Practice English", "15 minutes of English practice every day."),
)


def get_db_path() -> Path:
    """Return the database file path, overridable with PY4_DB_PATH."""
    return Path(os.getenv("PY4_DB_PATH", DEFAULT_DB_PATH))


@contextmanager
def get_connection():
    connection = sqlite3.connect(get_db_path())
    connection.row_factory = sqlite3.Row
    # SQLite disables foreign keys by default; enable them on every connection.
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def init_db() -> None:
    """Create the table and insert demo records when the database is empty."""
    with get_connection() as connection:
        connection.execute(CREATE_HABITS_TABLE)
        empty = connection.execute("SELECT COUNT(*) FROM habits").fetchone()[0] == 0
        if empty:
            connection.executemany(
                "INSERT INTO habits (name, goal) VALUES (?, ?)", DEMO_HABITS
            )


# --- habits ----------------------------------------------------------------


def list_habits(search: str = "") -> list[Habit]:
    query = "SELECT id, name, goal, created_at FROM habits"
    params: list[str] = []
    if search:
        query += " WHERE name LIKE ? OR goal LIKE ?"
        pattern = f"%{search}%"
        params = [pattern, pattern]
    query += " ORDER BY id"
    with get_connection() as connection:
        rows = connection.execute(query, params).fetchall()
    return [Habit(**dict(row)) for row in rows]


def get_habit(habit_id: int) -> Habit | None:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id, name, goal, created_at FROM habits WHERE id = ?",
            (habit_id,),
        ).fetchone()
    return Habit(**dict(row)) if row else None


def create_habit(values: dict) -> int:
    with get_connection() as connection:
        cursor = connection.execute(
            "INSERT INTO habits (name, goal) VALUES (?, ?)",
            (values["name"], values["goal"]),
        )
        return int(cursor.lastrowid)


def update_habit(habit_id: int, values: dict) -> bool:
    with get_connection() as connection:
        cursor = connection.execute(
            "UPDATE habits SET name = ?, goal = ? WHERE id = ?",
            (values["name"], values["goal"], habit_id),
        )
        return cursor.rowcount > 0


def delete_habit(habit_id: int) -> bool:
    with get_connection() as connection:
        cursor = connection.execute("DELETE FROM habits WHERE id = ?", (habit_id,))
        return cursor.rowcount > 0
