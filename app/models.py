"""Database schema and domain model for the task tracker."""

from dataclasses import dataclass

STATUSES = ("todo", "in_progress", "done")
PRIORITIES = ("low", "medium", "high")

CREATE_PROJECTS_TABLE = """
CREATE TABLE IF NOT EXISTS projects (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""

CREATE_TASKS_TABLE = """
CREATE TABLE IF NOT EXISTS tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    project_id INTEGER NOT NULL,
    title TEXT NOT NULL,
    description TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'todo',
    priority TEXT NOT NULL DEFAULT 'medium',
    deadline TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (project_id) REFERENCES projects(id) ON DELETE CASCADE
)
"""

DEMO_PROJECTS = [
    ("Course work", "Lab #4 and other university assignments"),
    ("Personal", "Errands and things to do at home"),
]

# (project name, title, description, status, priority, deadline)
DEMO_TASKS = [
    ("Course work", "Set up the project",
     "Create the FastAPI skeleton and git repository", "done", "high", "2026-12-08"),
    ("Course work", "Add related entities",
     "Projects now own tasks through a foreign key", "in_progress", "medium", "2026-12-14"),
    ("Course work", "Deploy on Render",
     "Publish the service and check /docs", "todo", "low", "2026-12-19"),
    ("Personal", "Buy groceries",
     "Milk, bread and coffee", "todo", "medium", None),
    ("Personal", "Call home",
     "Weekly call with the family", "todo", "low", None),
]


@dataclass
class Project:
    id: int | None
    name: str
    description: str = ""
    created_at: str | None = None


@dataclass
class Task:
    id: int | None
    project_id: int
    title: str
    description: str = ""
    status: str = "todo"
    priority: str = "medium"
    deadline: str | None = None
    created_at: str | None = None
