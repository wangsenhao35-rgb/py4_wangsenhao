"""Database schema and domain models for the habit tracker."""

from dataclasses import dataclass

CREATE_USERS_TABLE = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT (datetime('now'))
)
"""

CREATE_HABITS_TABLE = """
CREATE TABLE IF NOT EXISTS habits (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name TEXT NOT NULL,
    goal TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT (date('now'))
)
"""

CREATE_CHECKINS_TABLE = """
CREATE TABLE IF NOT EXISTS checkins (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    habit_id INTEGER NOT NULL REFERENCES habits(id) ON DELETE CASCADE,
    date TEXT NOT NULL,
    done INTEGER NOT NULL DEFAULT 1 CHECK (done IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (datetime('now')),
    UNIQUE (habit_id, date)
)
"""


@dataclass
class User:
    id: int
    username: str
    created_at: str


@dataclass
class Habit:
    id: int
    user_id: int
    name: str
    goal: str
    created_at: str


@dataclass
class Checkin:
    id: int
    user_id: int
    habit_id: int
    date: str
    done: bool
    created_at: str


@dataclass
class HabitSummary:
    """A habit together with its check-in information for the list page."""

    habit: Habit
    done_today: bool
    done_last_7: int
    current_streak: int


@dataclass
class DayStatus:
    """One day in the recent-days check-in strip."""

    date: str
    weekday: str
    day_number: int
    done: bool
    is_today: bool
