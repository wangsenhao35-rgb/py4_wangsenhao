"""Tests for HTML habit pages, check-ins, statistics, search and filters."""

import datetime as dt
import sqlite3

from app import db
from conftest import register

TODAY = dt.date.today()


def iso(days_ago: int = 0) -> str:
    return (TODAY - dt.timedelta(days=days_ago)).isoformat()


def test_habit_crud_through_pages(client):
    register(client, follow_redirects=False)

    new_form = client.get("/habits/new")
    assert new_form.status_code == 200
    assert "New habit" in new_form.text

    empty = client.post("/habits", data={"name": "   ", "goal": "x"})
    assert empty.status_code == 422
    assert "Habit name is required." in empty.text

    created = client.post(
        "/habits",
        data={"name": "  Stretch  ", "goal": "  Ten minutes  "},
        follow_redirects=False,
    )
    assert created.status_code == 303
    habit_id = int(created.headers["location"].rsplit("/", 1)[1])

    detail = client.get(f"/habits/{habit_id}")
    assert detail.status_code == 200
    assert "Stretch" in detail.text  # trimmed on save
    assert "Ten minutes" in detail.text

    edit_form = client.get(f"/habits/{habit_id}/edit")
    assert edit_form.status_code == 200
    assert "Stretch" in edit_form.text

    invalid_edit = client.post(
        f"/habits/{habit_id}/edit", data={"name": "", "goal": "still"}
    )
    assert invalid_edit.status_code == 422
    assert "Habit name is required." in invalid_edit.text

    saved = client.post(
        f"/habits/{habit_id}/edit",
        data={"name": "Evening stretch", "goal": "Before bed"},
        follow_redirects=False,
    )
    assert saved.status_code == 303
    assert "Evening stretch" in client.get(f"/habits/{habit_id}").text

    deleted = client.post(f"/habits/{habit_id}/delete", follow_redirects=False)
    assert deleted.status_code == 303
    assert deleted.headers["location"] == "/"
    assert client.get(f"/habits/{habit_id}").status_code == 404
    assert client.post(f"/habits/{habit_id}/delete").status_code == 404


def test_search_and_status_filters(client):
    register(client, follow_redirects=False)
    created = client.post(
        "/habits", data={"name": "Meditate", "goal": "five minutes"}, follow_redirects=False
    )
    habit_id = int(created.headers["location"].rsplit("/", 1)[1])

    assert "Meditate" in client.get("/?q=medit").text
    assert "Meditate" in client.get("/?q=five").text
    assert "Meditate" not in client.get("/?q=zzzzz").text
    assert "No habits match" in client.get("/?q=zzzzz").text

    # Not done today: the new habit appears under todo_today but not done_today
    todo = client.get("/?status=todo_today").text
    assert "Meditate" in todo
    assert "Read 20 pages" not in todo  # demo habit is checked in today
    done = client.get("/?status=done_today").text
    assert "Read 20 pages" in done and "Meditate" not in done

    # Active vs inactive in the last 7 days
    active = client.get("/?status=active_week").text
    assert "Meditate" not in active
    assert "Morning run" in active
    inactive = client.get("/?status=inactive_week").text
    assert "Meditate" in inactive
    assert "Morning run" not in inactive

    # Unknown status falls back to "all"
    fallback = client.get("/?status=bogus").text
    assert "Meditate" in fallback and "Read 20 pages" in fallback

    client.post(f"/habits/{habit_id}/checkins/toggle", data={"date": iso(0)})
    done_after = client.get("/?status=done_today").text
    assert "Meditate" in done_after


def test_toggle_checkin_streak_week_and_validation(client):
    register(client, follow_redirects=False)
    created = client.post("/habits", data={"name": "Stretch", "goal": ""}, follow_redirects=False)
    habit_id = int(created.headers["location"].rsplit("/", 1)[1])

    page = client.get(f"/habits/{habit_id}")
    assert page.status_code == 200
    assert "Not done yet" in page.text
    assert "Check in for today" in page.text

    # Invalid, future and too-old dates are rejected with 422
    assert client.post(f"/habits/{habit_id}/checkins/toggle", data={"date": "nope"}).status_code == 422
    assert client.post(f"/habits/{habit_id}/checkins/toggle", data={"date": iso(-1)}).status_code == 422
    assert client.post(f"/habits/{habit_id}/checkins/toggle", data={"date": iso(7)}).status_code == 422

    # Check in today and yesterday -> 2-day streak
    today = client.post(
        f"/habits/{habit_id}/checkins/toggle", data={"date": iso(0)}, follow_redirects=False
    )
    assert today.status_code == 303
    assert today.headers["location"] == f"/habits/{habit_id}#checkins"
    client.post(f"/habits/{habit_id}/checkins/toggle", data={"date": iso(1)})
    client.post(f"/habits/{habit_id}/checkins/toggle", data={"date": iso(6)})

    stats = db.get_habit_stats(1, habit_id)
    assert stats["done_today"] is True
    assert stats["current_streak"] == 2
    assert stats["best_streak"] == 2
    assert stats["completed_last_7"] == 3
    assert stats["total_done"] == 3
    assert len(stats["week"]) == 7
    assert [day.date for day in stats["week"]] == [iso(offset) for offset in range(6, -1, -1)]
    assert stats["week"][-1].date == iso(0) and stats["week"][-1].is_today
    assert stats["week"][-1].done and stats["week"][-2].done
    assert stats["week"][0].done and not stats["week"][1].done

    detail = client.get(f"/habits/{habit_id}").text
    assert "Done today" in detail
    assert "Undo today's check-in" in detail
    assert "2" in detail  # streak shown on the page

    # Undo today -> not done, but yesterday keeps a 1-day streak alive
    client.post(f"/habits/{habit_id}/checkins/toggle", data={"date": iso(0)})
    stats = db.get_habit_stats(1, habit_id)
    assert stats["done_today"] is False
    assert stats["current_streak"] == 1
    assert stats["total_done"] == 2

    # Toggle is idempotent in the sense that a second toggle flips back
    client.post(f"/habits/{habit_id}/checkins/toggle", data={"date": iso(0)})
    assert db.get_habit_stats(1, habit_id)["done_today"] is True
    client.post(f"/habits/{habit_id}/checkins/toggle", data={"date": iso(0)})
    assert db.get_habit_stats(1, habit_id)["done_today"] is False

    # Unknown habit gives 404
    assert client.post("/habits/9999/checkins/toggle", data={"date": iso(0)}).status_code == 404
    assert client.get("/habits/9999").status_code == 404


def test_cascade_delete_and_checkin_rows(client, db_path):
    register(client, follow_redirects=False)
    created = client.post("/habits", data={"name": "Cascade", "goal": ""}, follow_redirects=False)
    habit_id = int(created.headers["location"].rsplit("/", 1)[1])
    client.post(f"/habits/{habit_id}/checkins/toggle", data={"date": iso(0)})
    client.post(f"/habits/{habit_id}/checkins/toggle", data={"date": iso(1)})

    connection = sqlite3.connect(db_path)
    connection.row_factory = sqlite3.Row
    rows = connection.execute(
        "SELECT user_id, habit_id, date FROM checkins WHERE habit_id = ?", (habit_id,)
    ).fetchall()
    assert len(rows) == 2
    assert all(row["user_id"] == 1 for row in rows)
    connection.close()

    client.post(f"/habits/{habit_id}/delete")

    connection = sqlite3.connect(db_path)
    remaining = connection.execute(
        "SELECT COUNT(*) FROM checkins WHERE habit_id = ?", (habit_id,)
    ).fetchone()[0]
    connection.close()
    assert remaining == 0


def test_demo_data_is_private_per_user(client):
    register(client, "alice", "password123", follow_redirects=False)
    alice_habits = db.list_habits(1)
    assert len(alice_habits) == 4
    assert all(habit.user_id == 1 for habit in alice_habits)
    alice_checkins = db.list_checkins(1)
    assert len(alice_checkins) == 14  # 5 + 3 + 6 + 0 demo check-ins

    client.post("/logout")
    register(client, "bob", "password456", follow_redirects=False)
    bob = db.get_user_credentials("bob")[0]
    bob_habits = db.list_habits(bob.id)
    assert len(bob_habits) == 4
    assert {habit.id for habit in bob_habits}.isdisjoint({habit.id for habit in alice_habits})
    assert all(habit.user_id == bob.id for habit in bob_habits)
    bob_checkins = db.list_checkins(bob.id)
    assert len(bob_checkins) == 14
    assert all(checkin.user_id == bob.id for checkin in bob_checkins)
    assert {c.id for c in bob_checkins}.isdisjoint({c.id for c in alice_checkins})
