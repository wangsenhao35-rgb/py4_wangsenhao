"""SQLite connection and data access for the task tracker."""

import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .models import (
    CREATE_PROJECTS_TABLE,
    CREATE_TASKS_TABLE,
    DEMO_PROJECTS,
    DEMO_TASKS,
    STATUSES,
    Project,
    Task,
)

DB_PATH = Path(os.getenv("PY4_DB_PATH", "app.db"))


@contextmanager
def get_connection():
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    # SQLite disables foreign keys by default. They must be enabled on every
    # connection, otherwise ON DELETE CASCADE would silently do nothing.
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def init_db():
    """Create both tables and seed demo records when the database is empty."""
    with get_connection() as connection:
        # Earlier versions had a tasks table without project_id. Rebuild both
        # tables so the one-to-many relation is always present.
        columns = [row[1] for row in connection.execute("PRAGMA table_info(tasks)")]
        if columns and "project_id" not in columns:
            connection.execute("DROP TABLE tasks")
            connection.execute("DROP TABLE IF EXISTS projects")

        connection.execute(CREATE_PROJECTS_TABLE)
        connection.execute(CREATE_TASKS_TABLE)

        if connection.execute("SELECT COUNT(*) FROM projects").fetchone()[0] == 0:
            connection.executemany(
                "INSERT INTO projects (name, description) VALUES (?, ?)",
                DEMO_PROJECTS,
            )

        if connection.execute("SELECT COUNT(*) FROM tasks").fetchone()[0] == 0:
            project_ids = {
                name: pid
                for name, pid in connection.execute("SELECT name, id FROM projects")
            }
            rows = [
                (project_ids[name], title, description, status, priority, deadline)
                for name, title, description, status, priority, deadline in DEMO_TASKS
            ]
            connection.executemany(
                "INSERT INTO tasks "
                "(project_id, title, description, status, priority, deadline) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                rows,
            )


# --- projects --------------------------------------------------------------


def list_projects() -> list[Project]:
    with get_connection() as connection:
        rows = connection.execute("SELECT * FROM projects ORDER BY name").fetchall()
    return [Project(**dict(row)) for row in rows]


def get_project(project_id: int) -> Project | None:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM projects WHERE id = ?", (project_id,)
        ).fetchone()
    return Project(**dict(row)) if row else None


def create_project(values: dict) -> int:
    with get_connection() as connection:
        cursor = connection.execute(
            "INSERT INTO projects (name, description) VALUES (?, ?)",
            (values["name"], values["description"]),
        )
        return cursor.lastrowid


def update_project(project_id: int, values: dict) -> None:
    with get_connection() as connection:
        connection.execute(
            "UPDATE projects SET name = ?, description = ? WHERE id = ?",
            (values["name"], values["description"], project_id),
        )


def delete_project(project_id: int) -> None:
    with get_connection() as connection:
        connection.execute("DELETE FROM projects WHERE id = ?", (project_id,))


# --- tasks -----------------------------------------------------------------


def list_tasks(
    search: str = "", status: str = "", project_id: int | None = None
) -> list[Task]:
    query = "SELECT * FROM tasks WHERE 1 = 1"
    params: list = []
    if search:
        query += " AND (title LIKE ? OR description LIKE ?)"
        params.extend([f"%{search}%", f"%{search}%"])
    if status in STATUSES:
        query += " AND status = ?"
        params.append(status)
    if project_id:
        query += " AND project_id = ?"
        params.append(project_id)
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
            "INSERT INTO tasks "
            "(project_id, title, description, status, priority, deadline) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                values["project_id"],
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
            "UPDATE tasks SET project_id = ?, title = ?, description = ?, "
            "status = ?, priority = ?, deadline = ? WHERE id = ?",
            (
                values["project_id"],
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
