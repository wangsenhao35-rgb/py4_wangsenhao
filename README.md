# Course "Python in Industrial Environment"
## Lab #4

**Author:** Wang Senhao
**Instructor:** Kiryl Atrokhau
**Topic:** Habits
**Level:** satisfactory
**Application:** https://py4-wangsenhao.onrender.com
**Repository:** https://github.com/wangsenhao35-rgb/py4_wangsenhao

## What is implemented
- A project split into application modules: `app/main.py` (routes), `app/db.py` (SQLite access), `app/models.py` (tables and models), `app/templates/`, `app/static/`.
- Jinja2 pages built from templates: habit list, single habit page, new and edit forms.
- CRUD: list, create, edit and delete habits through several route methods.
- SQLite with two related tables: `habits` and `checkins` (one habit has many check-ins). `checkins.habit_id` is a foreign key to `habits.id` with `ON DELETE CASCADE`, `(habit_id, date)` is unique, and `PRAGMA foreign_keys = ON` is executed on every connection. Tables are created at startup, demo records are inserted when the database is empty, and data survives a restart.
- Check-ins (D2): on the habit page you can toggle today's check-in, see and toggle any of the last 7 days, and see the current streak, best streak, check-ins in the last 7 days and total check-ins.
- List page (D2): shows today's status, last-7-days count and current streak for every habit; search by name or goal can be combined with a status filter (done today / not done today / active in the last 7 days / no check-ins in the last 7 days).
- JSON API (D3): `app/api.py` and Pydantic schemas in `app/schemas.py` expose CRUD for habits and check-ins plus statistics under `/api`. Interactive documentation is at `/docs`, the schema at `/openapi.json`. HTML pages and the API work side by side.

## JSON API (D3)

Base path `/api`. Request and response bodies are JSON. Errors use `{"detail": ...}`
and the status codes `404` (missing habit/check-in), `422` (validation error,
unknown filter value, future check-in date) and `409` (duplicate check-in for the
same habit and day, because `(habit_id, date)` is unique).

| Method | Path | Success | Notes |
| --- | --- | --- | --- |
| GET | `/api/habits?q=&status=` | 200 | `status` is one of `all`, `done_today`, `todo_today`, `active_week`, `inactive_week` |
| POST | `/api/habits` | 201 | Body: `{"name": "...", "goal": "..."}` (`goal` optional) |
| GET | `/api/habits/{id}` | 200 | |
| PUT | `/api/habits/{id}` | 200 | Replaces `name` and `goal` |
| PATCH | `/api/habits/{id}` | 200 | Updates only the fields sent (`name` and/or `goal`) |
| DELETE | `/api/habits/{id}` | 204 | Check-ins of the habit are removed by `ON DELETE CASCADE` |
| GET | `/api/habits/{id}/checkins?start=&end=` | 200 | Check-ins of one habit, optional date range |
| POST | `/api/habits/{id}/checkins` | 201 | Body: `{"date": "YYYY-MM-DD", "done": true}`; `date` defaults to today, future dates are rejected with 422 |
| GET | `/api/habits/{id}/stats` | 200 | Current streak, best streak, last 7 days, total and the 7-day strip |
| GET | `/api/checkins?habit_id=&start=&end=` | 200 | All check-ins, optional filters |
| GET | `/api/checkins/{id}` | 200 | |
| PUT | `/api/checkins/{id}` | 200 | Body: `{"date": "YYYY-MM-DD", "done": true}` |
| PATCH | `/api/checkins/{id}` | 200 | Updates only `date` and/or `done` |
| DELETE | `/api/checkins/{id}` | 204 | |

Example:

```bash
curl -X POST http://127.0.0.1:8000/api/habits -H "Content-Type: application/json" \
     -d '{"name": "Read 20 pages", "goal": "Every evening"}'
curl -X POST http://127.0.0.1:8000/api/habits/1/checkins \
     -H "Content-Type: application/json" -d '{"date": "2026-12-15", "done": true}'
```

## Running on your computer
Requirements: Python 3.12 or newer. Run all commands from the project root.

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Then open http://127.0.0.1:8000/.

With uv instead of venv:

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
.venv/Scripts/python.exe -m uvicorn app.main:app --reload
```

The database file is `app.db` in the project root. Set `PY4_DB_PATH` to use another location.
