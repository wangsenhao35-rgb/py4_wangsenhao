"""SQLite connection and data access for the habit tracker."""

import os
import sqlite3
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path

from .models import (
    CREATE_CHECKINS_TABLE,
    CREATE_HABITS_TABLE,
    Checkin,
    DayStatus,
    Habit,
    HabitSummary,
)

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "app.db"

DEMO_HABITS = (
    ("Read 20 pages", "Read every day for at least 20 pages."),
    ("Morning run", "Run 3 km before breakfast."),
    ("Drink water", "Drink 8 glasses of water during the day."),
    ("Practice English", "15 minutes of English practice every day."),
)

# Demo check-ins for the demo habits, expressed as "days ago" relative to today
# (0 = today). They are inserted once, when the checkins table is empty.
DEMO_CHECKINS = (
    ("Read 20 pages", (0, 1, 2, 3, 5)),
    ("Morning run", (1, 2, 4)),
    ("Drink water", (0, 2, 3, 4, 5, 6)),
    ("Practice English", ()),
)

# Values accepted by the status filter on the habit list.
HABIT_FILTERS = (
    "all",
    "done_today",
    "todo_today",
    "active_week",
    "inactive_week",
)


class DuplicateCheckinError(Exception):
    """Raised when a habit already has a check-in row for the given date."""


def get_db_path() -> Path:
    """Return the database file path, overridable with PY4_DB_PATH."""
    return Path(os.getenv("PY4_DB_PATH", DEFAULT_DB_PATH))


def local_today() -> date:
    """Return today's local date (used for check-ins and streaks)."""
    return date.today()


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
    """Create the tables and insert demo records when the database is empty."""
    with get_connection() as connection:
        connection.execute(CREATE_HABITS_TABLE)
        connection.execute(CREATE_CHECKINS_TABLE)
        empty = connection.execute("SELECT COUNT(*) FROM habits").fetchone()[0] == 0
        if empty:
            connection.executemany(
                "INSERT INTO habits (name, goal) VALUES (?, ?)", DEMO_HABITS
            )
        has_checkins = (
            connection.execute("SELECT COUNT(*) FROM checkins").fetchone()[0] > 0
        )
        if not has_checkins:
            today = local_today()
            rows = []
            for name, offsets in DEMO_CHECKINS:
                habit_row = connection.execute(
                    "SELECT id FROM habits WHERE name = ? ORDER BY id LIMIT 1",
                    (name,),
                ).fetchone()
                if habit_row is None:
                    continue
                for offset in offsets:
                    day = (today - timedelta(days=offset)).isoformat()
                    rows.append((habit_row["id"], day, 1))
            if rows:
                connection.executemany(
                    "INSERT OR IGNORE INTO checkins (habit_id, date, done) "
                    "VALUES (?, ?, ?)",
                    rows,
                )


# --- habits ----------------------------------------------------------------


def _habit_from_row(row: sqlite3.Row) -> Habit:
    return Habit(
        id=row["id"],
        name=row["name"],
        goal=row["goal"],
        created_at=row["created_at"],
    )


def _checkin_from_row(row: sqlite3.Row) -> Checkin:
    return Checkin(
        id=row["id"],
        habit_id=row["habit_id"],
        date=row["date"],
        done=bool(row["done"]),
        created_at=row["created_at"],
    )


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
    return [_habit_from_row(row) for row in rows]


def get_habit(habit_id: int) -> Habit | None:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id, name, goal, created_at FROM habits WHERE id = ?",
            (habit_id,),
        ).fetchone()
    return _habit_from_row(row) if row else None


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
    """Delete a habit; its check-ins are removed by ON DELETE CASCADE."""
    with get_connection() as connection:
        cursor = connection.execute("DELETE FROM habits WHERE id = ?", (habit_id,))
        return cursor.rowcount > 0


# --- check-ins -------------------------------------------------------------


def _done_dates_for_habit(connection: sqlite3.Connection, habit_id: int) -> set[str]:
    rows = connection.execute(
        "SELECT date FROM checkins WHERE habit_id = ? AND done = 1", (habit_id,)
    ).fetchall()
    return {row["date"] for row in rows}


def _done_dates_by_habit(
    connection: sqlite3.Connection, habit_ids: list[int]
) -> dict[int, set[str]]:
    if not habit_ids:
        return {}
    placeholders = ",".join("?" for _ in habit_ids)
    rows = connection.execute(
        f"SELECT habit_id, date FROM checkins "
        f"WHERE done = 1 AND habit_id IN ({placeholders})",
        habit_ids,
    ).fetchall()
    result: dict[int, set[str]] = {habit_id: set() for habit_id in habit_ids}
    for row in rows:
        result[row["habit_id"]].add(row["date"])
    return result


def current_streak(done_dates: set[str], today: date) -> int:
    """Count consecutive completed days ending today.

    If today is not completed yet, the streak may still be alive from
    yesterday, so counting starts at yesterday instead.
    """
    day = today if today.isoformat() in done_dates else today - timedelta(days=1)
    streak = 0
    while day.isoformat() in done_dates:
        streak += 1
        day -= timedelta(days=1)
    return streak


def best_streak(done_dates: set[str]) -> int:
    """Return the longest run of consecutive completed days."""
    best = 0
    run = 0
    previous: date | None = None
    for iso in sorted(done_dates):
        try:
            day = date.fromisoformat(iso)
        except ValueError:
            continue
        if previous is not None and (day - previous).days == 1:
            run += 1
        else:
            run = 1
        best = max(best, run)
        previous = day
    return best


def list_habit_summaries(
    search: str = "", status: str = "all", today: date | None = None
) -> list[HabitSummary]:
    """List habits with today's status, last-7-days count and streak."""
    today = today or local_today()
    if status not in HABIT_FILTERS:
        status = "all"
    week = {(today - timedelta(days=offset)).isoformat() for offset in range(7)}
    with get_connection() as connection:
        habits = [
            _habit_from_row(row)
            for row in connection.execute(
                "SELECT id, name, goal, created_at FROM habits ORDER BY id"
            ).fetchall()
        ]
        done_map = _done_dates_by_habit(connection, [habit.id for habit in habits])
    search_lower = search.lower()
    summaries: list[HabitSummary] = []
    for habit in habits:
        if search_lower and (
            search_lower not in habit.name.lower()
            and search_lower not in habit.goal.lower()
        ):
            continue
        done = done_map.get(habit.id, set())
        summary = HabitSummary(
            habit=habit,
            done_today=today.isoformat() in done,
            done_last_7=len(done & week),
            current_streak=current_streak(done, today),
        )
        if status == "done_today" and not summary.done_today:
            continue
        if status == "todo_today" and summary.done_today:
            continue
        if status == "active_week" and summary.done_last_7 == 0:
            continue
        if status == "inactive_week" and summary.done_last_7 > 0:
            continue
        summaries.append(summary)
    return summaries


def get_habit_stats(habit_id: int, today: date | None = None) -> dict | None:
    """Return streak, last-7-days strip and totals for one habit."""
    today = today or local_today()
    with get_connection() as connection:
        exists = connection.execute(
            "SELECT 1 FROM habits WHERE id = ?", (habit_id,)
        ).fetchone()
        if exists is None:
            return None
        done = _done_dates_for_habit(connection, habit_id)
    week: list[DayStatus] = []
    for offset in range(6, -1, -1):
        day = today - timedelta(days=offset)
        iso = day.isoformat()
        week.append(
            DayStatus(
                date=iso,
                weekday=day.strftime("%a"),
                day_number=day.day,
                done=iso in done,
                is_today=offset == 0,
            )
        )
    return {
        "today": today.isoformat(),
        "done_today": today.isoformat() in done,
        "current_streak": current_streak(done, today),
        "best_streak": best_streak(done),
        "completed_last_7": sum(1 for day in week if day.done),
        "total_done": len(done),
        "week": week,
    }


def toggle_checkin(habit_id: int, day: str) -> bool:
    """Toggle the check-in of a habit for one day; return the new state."""
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id, done FROM checkins WHERE habit_id = ? AND date = ?",
            (habit_id, day),
        ).fetchone()
        if row is None:
            connection.execute(
                "INSERT INTO checkins (habit_id, date, done) VALUES (?, ?, 1)",
                (habit_id, day),
            )
            return True
        if row["done"]:
            connection.execute("DELETE FROM checkins WHERE id = ?", (row["id"],))
            return False
        connection.execute("UPDATE checkins SET done = 1 WHERE id = ?", (row["id"],))
        return True


def list_checkins(
    habit_id: int | None = None,
    start: str | None = None,
    end: str | None = None,
) -> list[Checkin]:
    """List check-ins, optionally filtered by habit and date range."""
    query = "SELECT id, habit_id, date, done, created_at FROM checkins"
    clauses: list[str] = []
    params: list[object] = []
    if habit_id is not None:
        clauses.append("habit_id = ?")
        params.append(habit_id)
    if start:
        clauses.append("date >= ?")
        params.append(start)
    if end:
        clauses.append("date <= ?")
        params.append(end)
    if clauses:
        query += " WHERE " + " AND ".join(clauses)
    query += " ORDER BY date DESC, habit_id, id"
    with get_connection() as connection:
        rows = connection.execute(query, params).fetchall()
    return [_checkin_from_row(row) for row in rows]


def get_checkin(checkin_id: int) -> Checkin | None:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id, habit_id, date, done, created_at FROM checkins WHERE id = ?",
            (checkin_id,),
        ).fetchone()
    return _checkin_from_row(row) if row else None


def get_checkin_by_date(habit_id: int, day: str) -> Checkin | None:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id, habit_id, date, done, created_at FROM checkins "
            "WHERE habit_id = ? AND date = ?",
            (habit_id, day),
        ).fetchone()
    return _checkin_from_row(row) if row else None


def create_checkin(habit_id: int, day: str, done: bool = True) -> int:
    try:
        with get_connection() as connection:
            cursor = connection.execute(
                "INSERT INTO checkins (habit_id, date, done) VALUES (?, ?, ?)",
                (habit_id, day, 1 if done else 0),
            )
            return int(cursor.lastrowid)
    except sqlite3.IntegrityError as exc:
        if "UNIQUE" in str(exc):
            raise DuplicateCheckinError(
                f"Habit {habit_id} already has a check-in for {day}."
            ) from exc
        raise


def update_checkin(checkin_id: int, day: str, done: bool) -> bool:
    try:
        with get_connection() as connection:
            cursor = connection.execute(
                "UPDATE checkins SET date = ?, done = ? WHERE id = ?",
                (day, 1 if done else 0, checkin_id),
            )
            return cursor.rowcount > 0
    except sqlite3.IntegrityError as exc:
        if "UNIQUE" in str(exc):
            raise DuplicateCheckinError(
                f"This habit already has a check-in for {day}."
            ) from exc
        raise


def delete_checkin(checkin_id: int) -> bool:
    with get_connection() as connection:
        cursor = connection.execute("DELETE FROM checkins WHERE id = ?", (checkin_id,))
        return cursor.rowcount > 0
