"""SQLite connection and data access for the habit tracker.

Every habit and check-in belongs to a user; all data-access functions take the
current ``user_id`` and filter by it, so users can never read or change each
other's rows.
"""

import os
import sqlite3
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path

from .models import (
    CREATE_CHECKINS_TABLE,
    CREATE_HABITS_TABLE,
    CREATE_USERS_TABLE,
    Checkin,
    DayStatus,
    Habit,
    HabitSummary,
    User,
)

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "app.db"

DEMO_HABITS = (
    ("Read 20 pages", "Read every day for at least 20 pages."),
    ("Morning run", "Run 3 km before breakfast."),
    ("Drink water", "Drink 8 glasses of water during the day."),
    ("Practice English", "15 minutes of English practice every day."),
)

# Demo check-ins for the demo habits, expressed as "days ago" relative to today
# (0 = today). Each new user receives a private copy of these demo records.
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


class DuplicateUsernameError(Exception):
    """Raised when a username is already registered."""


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
    """Create the tables, reset legacy single-user tables and enable demo data.

    Databases from milestones D1-D3 had no ``user_id`` columns and only held
    the shared demo records; they are dropped and recreated with the new
    multi-user schema. Demo records are now copied to each new user on
    registration (see ``seed_demo_data``), so no demo data is shared.
    """
    with get_connection() as connection:
        tables = {
            row["name"]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        if "habits" in tables:
            columns = {
                row["name"] for row in connection.execute("PRAGMA table_info(habits)")
            }
            if "user_id" not in columns:
                connection.execute("DROP TABLE IF EXISTS checkins")
                connection.execute("DROP TABLE IF EXISTS habits")
        connection.execute(CREATE_USERS_TABLE)
        connection.execute(CREATE_HABITS_TABLE)
        connection.execute(CREATE_CHECKINS_TABLE)


# --- users -----------------------------------------------------------------


def _user_from_row(row: sqlite3.Row) -> User:
    return User(id=row["id"], username=row["username"], created_at=row["created_at"])


def create_user(username: str, password_hash: str) -> int:
    try:
        with get_connection() as connection:
            cursor = connection.execute(
                "INSERT INTO users (username, password_hash) VALUES (?, ?)",
                (username, password_hash),
            )
            return int(cursor.lastrowid)
    except sqlite3.IntegrityError as exc:
        raise DuplicateUsernameError(f"Username {username!r} is already taken.") from exc


def get_user(user_id: int) -> User | None:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id, username, created_at FROM users WHERE id = ?", (user_id,)
        ).fetchone()
    return _user_from_row(row) if row else None


def get_user_credentials(username: str) -> tuple[User, str] | None:
    """Return the user and stored password hash for login checks."""
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id, username, created_at, password_hash FROM users "
            "WHERE username = ?",
            (username,),
        ).fetchone()
    if row is None:
        return None
    return _user_from_row(row), row["password_hash"]


def seed_demo_data(user_id: int) -> None:
    """Give a newly registered user their own copy of the demo habits."""
    today = local_today()
    with get_connection() as connection:
        habit_ids: dict[str, int] = {}
        for name, goal in DEMO_HABITS:
            cursor = connection.execute(
                "INSERT INTO habits (user_id, name, goal) VALUES (?, ?, ?)",
                (user_id, name, goal),
            )
            habit_ids[name] = int(cursor.lastrowid)
        rows = []
        for name, offsets in DEMO_CHECKINS:
            habit_id = habit_ids.get(name)
            if habit_id is None:
                continue
            for offset in offsets:
                day = (today - timedelta(days=offset)).isoformat()
                rows.append((user_id, habit_id, day, 1))
        if rows:
            connection.executemany(
                "INSERT OR IGNORE INTO checkins (user_id, habit_id, date, done) "
                "VALUES (?, ?, ?, ?)",
                rows,
            )


# --- habits ----------------------------------------------------------------


def _habit_from_row(row: sqlite3.Row) -> Habit:
    return Habit(
        id=row["id"],
        user_id=row["user_id"],
        name=row["name"],
        goal=row["goal"],
        created_at=row["created_at"],
    )


def _checkin_from_row(row: sqlite3.Row) -> Checkin:
    return Checkin(
        id=row["id"],
        user_id=row["user_id"],
        habit_id=row["habit_id"],
        date=row["date"],
        done=bool(row["done"]),
        created_at=row["created_at"],
    )


def list_habits(user_id: int, search: str = "") -> list[Habit]:
    query = "SELECT id, user_id, name, goal, created_at FROM habits WHERE user_id = ?"
    params: list[object] = [user_id]
    if search:
        query += " AND (name LIKE ? OR goal LIKE ?)"
        pattern = f"%{search}%"
        params.extend([pattern, pattern])
    query += " ORDER BY id"
    with get_connection() as connection:
        rows = connection.execute(query, params).fetchall()
    return [_habit_from_row(row) for row in rows]


def get_habit(user_id: int, habit_id: int) -> Habit | None:
    """Return a habit only when it belongs to ``user_id``."""
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id, user_id, name, goal, created_at FROM habits "
            "WHERE id = ? AND user_id = ?",
            (habit_id, user_id),
        ).fetchone()
    return _habit_from_row(row) if row else None


def create_habit(user_id: int, values: dict) -> int:
    with get_connection() as connection:
        cursor = connection.execute(
            "INSERT INTO habits (user_id, name, goal) VALUES (?, ?, ?)",
            (user_id, values["name"], values["goal"]),
        )
        return int(cursor.lastrowid)


def update_habit(user_id: int, habit_id: int, values: dict) -> bool:
    with get_connection() as connection:
        cursor = connection.execute(
            "UPDATE habits SET name = ?, goal = ? WHERE id = ? AND user_id = ?",
            (values["name"], values["goal"], habit_id, user_id),
        )
        return cursor.rowcount > 0


def delete_habit(user_id: int, habit_id: int) -> bool:
    """Delete a habit; its check-ins are removed by ON DELETE CASCADE."""
    with get_connection() as connection:
        cursor = connection.execute(
            "DELETE FROM habits WHERE id = ? AND user_id = ?", (habit_id, user_id)
        )
        return cursor.rowcount > 0


# --- check-ins -------------------------------------------------------------


def _done_dates_for_habit(
    connection: sqlite3.Connection, user_id: int, habit_id: int
) -> set[str]:
    rows = connection.execute(
        "SELECT date FROM checkins WHERE habit_id = ? AND user_id = ? AND done = 1",
        (habit_id, user_id),
    ).fetchall()
    return {row["date"] for row in rows}


def _done_dates_by_habit(
    connection: sqlite3.Connection, user_id: int, habit_ids: list[int]
) -> dict[int, set[str]]:
    if not habit_ids:
        return {}
    placeholders = ",".join("?" for _ in habit_ids)
    rows = connection.execute(
        f"SELECT habit_id, date FROM checkins "
        f"WHERE done = 1 AND user_id = ? AND habit_id IN ({placeholders})",
        [user_id, *habit_ids],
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
    user_id: int, search: str = "", status: str = "all", today: date | None = None
) -> list[HabitSummary]:
    """List a user's habits with today's status, last-7-days count and streak."""
    today = today or local_today()
    if status not in HABIT_FILTERS:
        status = "all"
    week = {(today - timedelta(days=offset)).isoformat() for offset in range(7)}
    with get_connection() as connection:
        habits = [
            _habit_from_row(row)
            for row in connection.execute(
                "SELECT id, user_id, name, goal, created_at FROM habits "
                "WHERE user_id = ? ORDER BY id",
                (user_id,),
            ).fetchall()
        ]
        done_map = _done_dates_by_habit(connection, user_id, [habit.id for habit in habits])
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


def get_habit_stats(
    user_id: int, habit_id: int, today: date | None = None
) -> dict | None:
    """Return streak, last-7-days strip and totals for one owned habit."""
    today = today or local_today()
    with get_connection() as connection:
        exists = connection.execute(
            "SELECT 1 FROM habits WHERE id = ? AND user_id = ?", (habit_id, user_id)
        ).fetchone()
        if exists is None:
            return None
        done = _done_dates_for_habit(connection, user_id, habit_id)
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


def toggle_checkin(user_id: int, habit_id: int, day: str) -> bool:
    """Toggle the check-in of an owned habit for one day; return the new state."""
    with get_connection() as connection:
        owned = connection.execute(
            "SELECT 1 FROM habits WHERE id = ? AND user_id = ?", (habit_id, user_id)
        ).fetchone()
        if owned is None:
            raise LookupError("Habit not found")
        row = connection.execute(
            "SELECT id, done FROM checkins WHERE habit_id = ? AND user_id = ? AND date = ?",
            (habit_id, user_id, day),
        ).fetchone()
        if row is None:
            connection.execute(
                "INSERT INTO checkins (user_id, habit_id, date, done) VALUES (?, ?, ?, 1)",
                (user_id, habit_id, day),
            )
            return True
        if row["done"]:
            connection.execute(
                "DELETE FROM checkins WHERE id = ? AND user_id = ?", (row["id"], user_id)
            )
            return False
        connection.execute(
            "UPDATE checkins SET done = 1 WHERE id = ? AND user_id = ?",
            (row["id"], user_id),
        )
        return True


def list_checkins(
    user_id: int,
    habit_id: int | None = None,
    start: str | None = None,
    end: str | None = None,
) -> list[Checkin]:
    """List a user's check-ins, optionally filtered by habit and date range."""
    query = (
        "SELECT id, user_id, habit_id, date, done, created_at FROM checkins "
        "WHERE user_id = ?"
    )
    params: list[object] = [user_id]
    if habit_id is not None:
        query += " AND habit_id = ?"
        params.append(habit_id)
    if start:
        query += " AND date >= ?"
        params.append(start)
    if end:
        query += " AND date <= ?"
        params.append(end)
    query += " ORDER BY date DESC, habit_id, id"
    with get_connection() as connection:
        rows = connection.execute(query, params).fetchall()
    return [_checkin_from_row(row) for row in rows]


def get_checkin(user_id: int, checkin_id: int) -> Checkin | None:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id, user_id, habit_id, date, done, created_at FROM checkins "
            "WHERE id = ? AND user_id = ?",
            (checkin_id, user_id),
        ).fetchone()
    return _checkin_from_row(row) if row else None


def get_checkin_by_date(
    user_id: int, habit_id: int, day: str
) -> Checkin | None:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT id, user_id, habit_id, date, done, created_at FROM checkins "
            "WHERE habit_id = ? AND user_id = ? AND date = ?",
            (habit_id, user_id, day),
        ).fetchone()
    return _checkin_from_row(row) if row else None


def create_checkin(user_id: int, habit_id: int, day: str, done: bool = True) -> int:
    try:
        with get_connection() as connection:
            owned = connection.execute(
                "SELECT 1 FROM habits WHERE id = ? AND user_id = ?",
                (habit_id, user_id),
            ).fetchone()
            if owned is None:
                raise LookupError("Habit not found")
            cursor = connection.execute(
                "INSERT INTO checkins (user_id, habit_id, date, done) VALUES (?, ?, ?, ?)",
                (user_id, habit_id, day, 1 if done else 0),
            )
            return int(cursor.lastrowid)
    except sqlite3.IntegrityError as exc:
        if "UNIQUE" in str(exc):
            raise DuplicateCheckinError(
                f"Habit {habit_id} already has a check-in for {day}."
            ) from exc
        raise


def update_checkin(user_id: int, checkin_id: int, day: str, done: bool) -> bool:
    try:
        with get_connection() as connection:
            cursor = connection.execute(
                "UPDATE checkins SET date = ?, done = ? WHERE id = ? AND user_id = ?",
                (day, 1 if done else 0, checkin_id, user_id),
            )
            return cursor.rowcount > 0
    except sqlite3.IntegrityError as exc:
        if "UNIQUE" in str(exc):
            raise DuplicateCheckinError(
                f"This habit already has a check-in for {day}."
            ) from exc
        raise


def delete_checkin(user_id: int, checkin_id: int) -> bool:
    with get_connection() as connection:
        cursor = connection.execute(
            "DELETE FROM checkins WHERE id = ? AND user_id = ?",
            (checkin_id, user_id),
        )
        return cursor.rowcount > 0
