"""Database schema and domain models for the habit tracker."""

from dataclasses import dataclass

CREATE_HABITS_TABLE = """
CREATE TABLE IF NOT EXISTS habits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    goal TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (date('now'))
)
"""


@dataclass
class Habit:
    id: int
    name: str
    goal: str
    created_at: str
