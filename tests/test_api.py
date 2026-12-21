"""Tests for the JSON API: CRUD, status codes, filters and statistics."""

import datetime as dt

from conftest import register

TODAY = dt.date.today()


def iso(days_ago: int = 0) -> str:
    return (TODAY - dt.timedelta(days=days_ago)).isoformat()


def test_api_habit_crud_and_status_codes(client):
    register(client, follow_redirects=False)

    listing = client.get("/api/habits")
    assert listing.status_code == 200
    assert len(listing.json()) == 4  # demo habits copied to the new account
    first = listing.json()[0]
    assert set(first) == {"id", "name", "goal", "created_at"}
    assert first["name"] == "Read 20 pages"

    # Validation errors -> 422
    assert client.post("/api/habits", json={"name": "   "}).status_code == 422
    assert client.post("/api/habits", json={"goal": "no name"}).status_code == 422
    assert client.post("/api/habits", json={"name": "x" * 101}).status_code == 422
    assert client.post("/api/habits", json={"name": "ok", "goal": "g" * 301}).status_code == 422

    created = client.post("/api/habits", json={"name": "  API habit  ", "goal": "  daily  "})
    assert created.status_code == 201
    body = created.json()
    habit_id = body["id"]
    assert body["name"] == "API habit" and body["goal"] == "daily"
    assert set(body) == {"id", "name", "goal", "created_at"}

    fetched = client.get(f"/api/habits/{habit_id}")
    assert fetched.status_code == 200 and fetched.json() == body

    replaced = client.put(f"/api/habits/{habit_id}", json={"name": "Replaced", "goal": "new goal"})
    assert replaced.status_code == 200
    assert replaced.json()["name"] == "Replaced" and replaced.json()["goal"] == "new goal"

    patched_name = client.patch(f"/api/habits/{habit_id}", json={"name": "Renamed"})
    assert patched_name.status_code == 200
    assert patched_name.json()["name"] == "Renamed" and patched_name.json()["goal"] == "new goal"

    patched_goal = client.patch(f"/api/habits/{habit_id}", json={"goal": "only goal"})
    assert patched_goal.status_code == 200
    assert patched_goal.json()["name"] == "Renamed" and patched_goal.json()["goal"] == "only goal"

    assert client.patch(f"/api/habits/{habit_id}", json={}).status_code == 422
    assert client.patch(f"/api/habits/{habit_id}", json={"name": "  "}).status_code == 422

    # Unknown ids -> 404
    assert client.get("/api/habits/9999").status_code == 404
    assert client.put("/api/habits/9999", json={"name": "x"}).status_code == 404
    assert client.patch("/api/habits/9999", json={"name": "x"}).status_code == 404
    assert client.delete("/api/habits/9999").status_code == 404

    deleted = client.delete(f"/api/habits/{habit_id}")
    assert deleted.status_code == 204 and deleted.content == b""
    assert client.get(f"/api/habits/{habit_id}").status_code == 404
    assert client.delete(f"/api/habits/{habit_id}").status_code == 404


def test_api_filters_and_search(client):
    register(client, follow_redirects=False)

    by_name = client.get("/api/habits", params={"q": "water"})
    assert by_name.status_code == 200
    assert [habit["name"] for habit in by_name.json()] == ["Drink water"]

    by_goal = client.get("/api/habits", params={"q": "english"})
    assert [habit["name"] for habit in by_goal.json()] == ["Practice English"]

    done_today = client.get("/api/habits", params={"status": "done_today"}).json()
    assert {habit["name"] for habit in done_today} == {"Read 20 pages", "Drink water"}

    todo_today = client.get("/api/habits", params={"status": "todo_today"}).json()
    assert {habit["name"] for habit in todo_today} == {"Morning run", "Practice English"}

    active_week = client.get("/api/habits", params={"status": "active_week"}).json()
    assert {habit["name"] for habit in active_week} == {
        "Read 20 pages",
        "Morning run",
        "Drink water",
    }
    inactive_week = client.get("/api/habits", params={"status": "inactive_week"}).json()
    assert {habit["name"] for habit in inactive_week} == {"Practice English"}

    combined = client.get("/api/habits", params={"q": "drink", "status": "todo_today"})
    assert combined.status_code == 200 and combined.json() == []

    invalid = client.get("/api/habits", params={"status": "bogus"})
    assert invalid.status_code == 422


def test_api_checkin_crud_status_codes_and_stats(client):
    register(client, follow_redirects=False)
    habit_id = client.post("/api/habits", json={"name": "API habit"}).json()["id"]

    empty_stats = client.get(f"/api/habits/{habit_id}/stats")
    assert empty_stats.status_code == 200
    assert empty_stats.json()["current_streak"] == 0
    assert empty_stats.json()["done_today"] is False
    assert len(empty_stats.json()["week"]) == 7

    # Validation and missing parent
    assert client.post(f"/api/habits/{habit_id}/checkins", json={"date": "not-a-date"}).status_code == 422
    assert client.post(f"/api/habits/{habit_id}/checkins", json={"date": iso(-1)}).status_code == 422
    assert client.post("/api/habits/9999/checkins", json={"date": iso(0)}).status_code == 404

    today_resp = client.post(
        f"/api/habits/{habit_id}/checkins", json={"date": iso(0), "done": True}
    )
    assert today_resp.status_code == 201
    checkin = today_resp.json()
    checkin_id = checkin["id"]
    assert checkin["habit_id"] == habit_id and checkin["done"] is True
    assert set(checkin) == {"id", "habit_id", "date", "done", "created_at"}

    duplicate = client.post(f"/api/habits/{habit_id}/checkins", json={"date": iso(0)})
    assert duplicate.status_code == 409

    yesterday = client.post(
        f"/api/habits/{habit_id}/checkins", json={"date": iso(1), "done": True}
    )
    assert yesterday.status_code == 201

    # Default date is today and default done is True
    other_habit = client.post("/api/habits", json={"name": "Default date habit"}).json()["id"]
    default_resp = client.post(f"/api/habits/{other_habit}/checkins", json={})
    assert default_resp.status_code == 201
    assert default_resp.json()["date"] == iso(0) and default_resp.json()["done"] is True

    stats = client.get(f"/api/habits/{habit_id}/stats").json()
    assert stats["habit_id"] == habit_id
    assert stats["today"] == iso(0)
    assert stats["done_today"] is True
    assert stats["current_streak"] == 2 and stats["best_streak"] == 2
    assert stats["completed_last_7"] == 2 and stats["total_done"] == 2
    assert len(stats["week"]) == 7
    assert stats["week"][-1]["is_today"] is True and stats["week"][-1]["done"] is True
    assert stats["week"][-2]["done"] is True and stats["week"][-3]["done"] is False

    # Listing and filtering check-ins
    habit_checkins = client.get(f"/api/habits/{habit_id}/checkins")
    assert habit_checkins.status_code == 200
    assert {item["date"] for item in habit_checkins.json()} == {iso(0), iso(1)}

    ranged = client.get(
        f"/api/habits/{habit_id}/checkins", params={"start": iso(0), "end": iso(0)}
    )
    assert [item["date"] for item in ranged.json()] == [iso(0)]

    all_for_habit = client.get("/api/checkins", params={"habit_id": habit_id})
    assert all_for_habit.status_code == 200 and len(all_for_habit.json()) == 2

    fired = client.get("/api/checkins", params={"start": iso(1), "end": iso(1)})
    assert all(item["date"] == iso(1) for item in fired.json())

    bad_range = client.get("/api/checkins", params={"start": "not-a-date"})
    assert bad_range.status_code == 422
    assert client.get("/api/habits/9999/checkins").status_code == 404
    assert client.get("/api/habits/9999/stats").status_code == 404

    # Get, replace, patch, delete
    assert client.get(f"/api/checkins/{checkin_id}").status_code == 200

    replaced = client.put(
        f"/api/checkins/{checkin_id}", json={"date": iso(0), "done": False}
    )
    assert replaced.status_code == 200 and replaced.json()["done"] is False

    patched = client.patch(f"/api/checkins/{checkin_id}", json={"done": True})
    assert patched.status_code == 200 and patched.json()["done"] is True

    moved = client.patch(f"/api/checkins/{checkin_id}", json={"date": iso(2)})
    assert moved.status_code == 200 and moved.json()["date"] == iso(2)

    conflict = client.patch(f"/api/checkins/{checkin_id}", json={"date": iso(1)})
    assert conflict.status_code == 409
    conflict_put = client.put(
        f"/api/checkins/{checkin_id}", json={"date": iso(1), "done": True}
    )
    assert conflict_put.status_code == 409

    assert client.patch(f"/api/checkins/{checkin_id}", json={}).status_code == 422
    assert client.put(f"/api/checkins/{checkin_id}", json={"date": iso(-1)}).status_code == 422
    assert client.get("/api/checkins/9999").status_code == 404
    assert client.put("/api/checkins/9999", json={"date": iso(0)}).status_code == 404
    assert client.patch("/api/checkins/9999", json={"done": True}).status_code == 404

    deleted = client.delete(f"/api/checkins/{checkin_id}")
    assert deleted.status_code == 204 and deleted.content == b""
    assert client.get(f"/api/checkins/{checkin_id}").status_code == 404
    assert client.delete(f"/api/checkins/{checkin_id}").status_code == 404

    # Deleting a habit removes its check-ins
    removed = client.delete(f"/api/habits/{habit_id}")
    assert removed.status_code == 204
    remaining = client.get("/api/checkins", params={"habit_id": habit_id})
    assert remaining.status_code == 200 and remaining.json() == []


def test_today_checkin_toggle_via_pages_reflected_in_api(client):
    register(client, follow_redirects=False)
    habit_id = client.post("/api/habits", json={"name": "Cross-check habit"}).json()["id"]

    client.post(f"/habits/{habit_id}/checkins/toggle", data={"date": iso(0)})
    stats = client.get(f"/api/habits/{habit_id}/stats").json()
    assert stats["done_today"] is True and stats["current_streak"] == 1

    client.post(f"/habits/{habit_id}/checkins/toggle", data={"date": iso(0)})
    stats = client.get(f"/api/habits/{habit_id}/stats").json()
    assert stats["done_today"] is False and stats["current_streak"] == 0
