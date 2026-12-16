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
