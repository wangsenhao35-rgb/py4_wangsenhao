# Course "Python in Industrial Environment"
## Lab #4

**Author:** Wang Senhao
**Instructor:** Kiryl Atrokhau
**Topic:** Habits
**Level:** excellent
**Application:** https://py4-wangsenhao.onrender.com
**Repository:** https://github.com/wangsenhao35-rgb/py4_wangsenhao

## What is implemented
- A project split into application modules: `app/main.py` (routes and auth middleware), `app/auth.py` (password hashing, validation, session helpers), `app/api.py` (JSON API), `app/db.py` (SQLite access), `app/models.py` (tables and models), `app/templates/`, `app/static/`.
- Jinja2 pages built from templates: login, registration, habit list, single habit page, new and edit forms.
- CRUD: list, create, edit and delete habits through several route methods.
- SQLite with three related tables: `users`, `habits` and `checkins`. Each habit and check-in has a `user_id` foreign key to `users.id`, `habits.user_id` and `checkins.habit_id` use `ON DELETE CASCADE`, `(habit_id, date)` is unique, and `PRAGMA foreign_keys = ON` is executed on every connection. Tables are created at startup and data survives a restart.
- Accounts and authentication: registration, login and logout; passwords are stored only as salted PBKDF2-HMAC-SHA256 hashes; the session is a signed cookie managed by Starlette `SessionMiddleware` (see *Authentication and data isolation*).
- Data isolation: every page and API route works only with the current user's rows. Anonymous page requests are redirected to `/login`; anonymous `/api` requests receive `401`. Another user's habit or check-in is reported as `404`.
- Demo data: each newly registered account receives its own private copy of four demo habits and their check-in history, so demo records are never shared between users.
- Check-ins (D2): on the habit page you can toggle today's check-in, see and toggle any of the last 7 days, and see the current streak, best streak, check-ins in the last 7 days and total check-ins.
- List page (D2): shows today's status, last-7-days count and current streak for every habit; search by name or goal can be combined with a status filter (done today / not done today / active in the last 7 days / no check-ins in the last 7 days).
- JSON API (D3): `app/api.py` and Pydantic schemas in `app/schemas.py` expose CRUD for habits and check-ins plus statistics under `/api`. Interactive documentation is at `/docs`, the schema at `/openapi.json`. HTML pages and the API work side by side.
- Automated tests (D5): 22 pytest tests in `tests/` cover CRUD, check-in toggling and streaks, cascade delete, search and status filters, API status codes (200/201/204/401/404/409/422), registration/login/logout, PBKDF2 password hashing, login protection, data isolation between two users and legacy-schema migration. Tests use temporary SQLite files (never the working `app.db`).

## Authentication and data isolation (D4)

- **Tables:** `users (id, username UNIQUE COLLATE NOCASE, password_hash, created_at)`; `habits` and `checkins` each carry `user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE`.
- **Password storage:** `app/auth.py` hashes passwords with `hashlib.pbkdf2_hmac("sha256", password, random_16_byte_salt, 200000)` and stores `pbkdf2_sha256$200000$<salt_hex>$<hash_hex>`. Plain-text passwords are never stored. Login checks use `hmac.compare_digest` (constant time).
- **Sessions:** Starlette `SessionMiddleware` signs the session cookie (`habits_session`) with `itsdangerous`. The signing key is read from the `SECRET_KEY` environment variable. If `SECRET_KEY` is not set, a development fallback key is used and a warning is printed at startup — **in production `SECRET_KEY` must be set** (for example in Render → Environment). The cookie is `HttpOnly`, `SameSite=Lax`, valid for 14 days; set `SECRET_KEY` to a long random value.
- **Routes:** `GET/POST /register` (username 3–32 chars `[A-Za-z0-9_.-]`, password at least 8 chars, repeated password must match), `GET/POST /login`, `POST /logout`. After registering you are logged in and your account gets its own copy of the demo habits. Duplicate usernames (case-insensitive) are rejected with `422`.
- **Protection:** without a session, any HTML page redirects (`303`) to `/login?next=...`; after logging in you are sent back to the requested page. `POST /habits`, `POST /habits/{id}/edit`, `POST /habits/{id}/delete` and `POST /habits/{id}/checkins/toggle` also require a session. Only `/login`, `/register`, `/docs`, `/openapi.json`, `/redoc` and `/static/*` are public.
- **API:** all `/api/*` routes return `401 {"detail": "Not authenticated."}` without a session and otherwise act only on the logged-in user's data. `/api/me` returns the logged-in account. Resources belonging to another user return `404`.
- **Demo data / upgrade note:** demo habits and check-ins are copied to each user at registration (no shared demo account). A database created by milestones D1–D3 (without `user_id` columns, only shared demo rows) is detected at startup and recreated with the new schema; the old demo rows are discarded.

## JSON API (D3, protected by login in D4)

Base path `/api`. All routes require the session cookie obtained from `POST /login`.
Without it every route returns `401`. Request and response bodies are JSON. Errors use
`{"detail": ...}` and the status codes `401` (not logged in), `404` (missing or
not owned by the current user), `422` (validation error, unknown filter value,
future check-in date) and `409` (duplicate check-in for the same habit and day,
because `(habit_id, date)` is unique).

| Method | Path | Success | Notes |
| --- | --- | --- | --- |
| GET | `/api/me` | 200 | Logged-in user (`id`, `username`, `created_at`) |
| GET | `/api/habits?q=&status=` | 200 | `status` is one of `all`, `done_today`, `todo_today`, `active_week`, `inactive_week` |
| POST | `/api/habits` | 201 | Body: `{"name": "...", "goal": "..."}` (`goal` optional) |
| GET | `/api/habits/{id}` | 200 | |
| PUT | `/api/habits/{id}` | 200 | Replaces `name` and `goal` |
| PATCH | `/api/habits/{id}` | 200 | Updates only the fields sent (`name` and/or `goal`) |
| DELETE | `/api/habits/{id}` | 204 | Check-ins of the habit are removed by `ON DELETE CASCADE` |
| GET | `/api/habits/{id}/checkins?start=&end=` | 200 | Check-ins of one habit, optional date range |
| POST | `/api/habits/{id}/checkins` | 201 | Body: `{"date": "YYYY-MM-DD", "done": true}`; `date` defaults to today, future dates are rejected with 422 |
| GET | `/api/habits/{id}/stats` | 200 | Current streak, best streak, last 7 days, total and the 7-day strip |
| GET | `/api/checkins?habit_id=&start=&end=` | 200 | All check-ins of the current user, optional filters |
| GET | `/api/checkins/{id}` | 200 | |
| PUT | `/api/checkins/{id}` | 200 | Body: `{"date": "YYYY-MM-DD", "done": true}` |
| PATCH | `/api/checkins/{id}` | 200 | Updates only `date` and/or `done` |
| DELETE | `/api/checkins/{id}` | 204 | |

Example with a logged-in session cookie (register/login through the HTML forms):

```bash
curl -c cookies.txt -X POST http://127.0.0.1:8000/login \
     -d "username=alice&password=password123"
curl -b cookies.txt http://127.0.0.1:8000/api/me
curl -b cookies.txt -X POST http://127.0.0.1:8000/api/habits \
     -H "Content-Type: application/json" \
     -d '{"name": "Read 20 pages", "goal": "Every evening"}'
curl -b cookies.txt -X POST http://127.0.0.1:8000/api/habits/5/checkins \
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

Environment variables:

- `PY4_DB_PATH` — optional path of the SQLite file (default: `app.db` in the project root). Tests point it to a temporary file so they never touch the working database.
- `SECRET_KEY` — secret used to sign the session cookie. Optional locally (a development fallback with a startup warning is used), **required in production**: set it to a long random string in the hosting environment.

## Tests

Run the whole suite from the project root:

```bash
# with the project virtual environment
.venv/Scripts/python.exe -m pytest

# or, after activating the virtual environment / installing requirements
pytest -q
```

Expected result: `22 passed`.

- `tests/conftest.py` sets `PY4_DB_PATH` to a fresh temporary SQLite file for every test before the app starts, so the working database `app.db` is never created or modified (a session fixture fails the run if it is).
- `tests/test_habits.py` — habit CRUD pages, form validation, search and status filters, check-in toggle, 7-day strip, streak and week statistics, cascade delete and per-user demo copies.
- `tests/test_api.py` — JSON API CRUD and status codes (`200`, `201`, `204`, `401`, `404`, `409`, `422`), filters, statistics and HTML/API interplay.
- `tests/test_auth.py` — anonymous redirects, API `401`, registration validation, PBKDF2 hash storage, login/logout, `next` redirect safety, HTML + API isolation between two users, forged session rejection, public `/docs`, persistence across restart.
- `tests/test_db.py` — password helper functions, foreign keys and unique constraints, migration of the legacy D1–D3 single-user schema.

## Deployment (Render)

The application is deployed as a free Render Web Service and updates automatically on every push to `main`:

- **URL:** https://py4-wangsenhao.onrender.com
- **Service:** `py4-wangsenhao` (Render Web Service, Free plan, Ohio, branch `main`, Auto-Deploy On Commit)
- **Build command:** `pip install -r requirements.txt`
- **Start command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- **Python version:** `3.12` (pinned by `.python-version`; `requirements.txt` includes `itsdangerous` for signed session cookies)
- **Environment variables:** set `SECRET_KEY` to a long random string in Render → *Environment* (recommended for production; without it the app runs with a documented development fallback key and logs a warning at startup). `PY4_DB_PATH` is optional — if unset, the SQLite file is `app.db` in the service directory.
- **Notes on the free plan:** the service sleeps after inactivity, so the first request after a while can take 30–60 seconds; the SQLite file lives on the ephemeral instance disk, so accounts/data created on the live site survive restarts during the same instance lifetime but are reset when Render redeploys or replaces the instance (tables are recreated at startup and demo data is copied again on each new registration).
