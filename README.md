# Course "Python in Industrial Environment"
## Lab #4

**Author:** Wang Senhao
**Instructor:** Kiryl Atrokhau
**Topic:** Task tracker
**Level:** satisfactory
**Application:** not deployed yet
**Repository:** to be added after the GitHub repository is created

## What is implemented
- A project split into application modules: `app/main.py` (routes), `app/db.py` (SQLite access), `app/models.py` (table and model), `app/templates/`, `app/static/`.
- Jinja2 pages: task list, single task page, new and edit forms, all built from templates.
- CRUD: list, create, edit and delete tasks through several route methods.
- Search by title/description and filtering by status on the list page.
- SQLite with two related tables: `projects` and `tasks` (one-to-many). Tables are created by the application at startup, demo records are inserted when the database is empty, and data survives a restart. Foreign keys are enabled on every connection, so deleting a project removes its tasks (`ON DELETE CASCADE`) and never leaves orphans.
- Project pages: list, detail with its tasks, create, edit and delete; tasks can be filtered by project on the list page.
- `/api` JSON API (`app/api.py`, `app/schemas.py`): `GET /api/tasks`, `GET /api/tasks/{id}`, `POST /api/tasks`, `PUT /api/tasks/{id}`, `DELETE /api/tasks/{id}` and the same set for `/api/projects`. The task list supports `search`, `status` and `project_id` query parameters. Pydantic schemas validate request bodies and produce 422 for invalid data; the endpoints return 200, 201, 204, 404 and 422 where appropriate.
- `/docs` (FastAPI auto-generated API documentation), where every `/api` endpoint can be executed with the "Try it out" button.

## Running on your computer
Requirements: Python 3.12 or newer. Run all commands from the project root.

```bash
python -m venv .venv
.venv\Scripts\activate        # Windows; on macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Then open http://127.0.0.1:8000/, http://127.0.0.1:8000/docs and http://127.0.0.1:8000/api/tasks.

With uv instead of venv:

```bash
uv venv --python 3.12 .venv
uv pip install --python .venv/Scripts/python.exe -r requirements.txt
.venv/Scripts/python.exe -m uvicorn app.main:app --reload
```

The database file is `app.db` in the project root. Set `PY4_DB_PATH` to use another location. It is ignored by git and is recreated with demo data at startup.

## Deployment
Not deployed yet at the "satisfactory" level. Planned free hosting: Render.

- Build Command: `pip install -r requirements.txt`
- Start Command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Known limitations of the free plan: the service sleeps after 15 minutes of inactivity, and the SQLite file is reset on restart. The application creates tables and demo data at startup, so this is expected behavior.
