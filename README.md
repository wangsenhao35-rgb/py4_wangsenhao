# Course "Python in Industrial Environment"
## Lab #4

**Author:** Wang Senhao
**Instructor:** Kiryl Atrokhau
**Topic:** Habits
**Level:** satisfactory
**Application:** https://py4-wangsenhao.onrender.com
**Repository:** https://github.com/wangsenhao35-rgb/py4_wangsenhao

## What is implemented
- A project split into application modules: `app/main.py` (routes), `app/db.py` (SQLite access), `app/models.py` (table and model), `app/templates/`, `app/static/`.
- Jinja2 pages built from templates: habit list, single habit page, new and edit forms.
- CRUD: list, create, edit and delete habits through several route methods.
- Search by habit name or goal on the list page.
- SQLite with one table (`habits`): the table is created by the application at startup, demo records are inserted when the database is empty, and data survives a restart.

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
