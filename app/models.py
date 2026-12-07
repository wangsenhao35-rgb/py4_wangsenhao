"""Database schema and domain model for the task tracker."""

from dataclasses import dataclass

STATUSES = ("todo", "in_progress", "done")
PRIORITIES = ("low", "medium", "high")

CREATE_TASKS_TABLE = """
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'todo',
    priority TEXT NOT NULL DEFAULT 'medium',
    deadline TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""

DEMO_TASKS = [
    ("Set up the project", "Create the FastAPI skeleton and git repository", "done", "high", "2026-12-08"),
    ("Add related entities", "Projects will own tasks at the good level", "in_progress", "medium", "2026-12-14"),
    ("Deploy on Render", "Publish the service and check /docs", "todo", "low", "2026-12-19"),
]


@dataclass
class Task:
    id: int | None
    title: str
    description: str = ""
    status: str = "todo"
    priority: str = "medium"
    deadline: str | None = None
    created_at: str | None = None
