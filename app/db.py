"""SQLite connection and data access for the task tracker."""

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .models import CREATE_TASKS_TABLE, DEMO_TASKS, STATUSES, Task

DB_PATH = Path(os.getenv("PY4_DB_PATH", "app.db"))


@contextmanager
def get_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def init_db():
    """Create the table and seed demo records when the database is empty."""
    with get_connection() as connection:
        connection.execute(CREATE_TASKS_TABLE)
        count = connection.execute("SELECT COUNT(*) FROM tasks").fetchone()[0]
        if count == 0:
            connection.executemany(
                "INSERT INTO tasks (title, description, status, priority, deadline) "
                "VALUES (?, ?, ?, ?, ?)",
                DEMO_TASKS,
            )


def list_tasks(search: str = "", status: str = "") -> list[Task]:
    query = "SELECT * FROM tasks WHERE 1 = 1"
    params: list[str] = []
    if search:
        query += " AND (title LIKE ? OR description LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])
    if status in STATUSES:
        query += " AND status = ?"
        params.append(status)
    query += " ORDER BY created_at DESC, id DESC"
    with get_connection() as connection:
        rows = connection.execute(query, params).fetchall()
    return [Task(**dict(row)) for row in rows]


def get_task(task_id: int) -> Task | None:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM tasks WHERE id = ?", (task_id,)
        ).fetchone()
    return Task(**dict(row)) if row else None


def create_task(values: dict) -> int:
    with get_connection() as connection:
        cursor = connection.execute(
            "INSERT INTO tasks (title, description, status, priority, deadline) "
            "VALUES (?, ?, ?, ?, ?)",
            (
                values["title"],
                values["description"],
                values["status"],
                values["priority"],
                values["deadline"],
            ),
        )
        return cursor.lastrowid


def update_task(task_id: int, values: dict) -> None:
    with get_connection() as connection:
        connection.execute(
            "UPDATE tasks SET title = ?, description = ?, status = ?, "
            "priority = ?, deadline = ? WHERE id = ?",
            (
                values["title"],
                values["description"],
                values["status"],
                values["priority"],
                values["deadline"],
                task_id,
            ),
        )


def delete_task(task_id: int) -> None:
    with get_connection() as connection:
        connection.execute("DELETE FROM tasks WHERE id = ?", (task_id,))
