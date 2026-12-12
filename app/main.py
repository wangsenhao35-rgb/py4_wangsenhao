"""FastAPI application and routes for the task tracker."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import db
from .api import router as api_router
from .models import PRIORITIES, STATUSES

BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="Task tracker", version="0.3.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
app.include_router(api_router)
templates = Jinja2Templates(directory=BASE_DIR / "templates")


def read_form(
    project_id: int,
    title: str,
    description: str,
    status: str,
    priority: str,
    deadline: str,
) -> dict:
    return {
        "project_id": project_id,
        "title": title.strip(),
        "description": description.strip(),
        "status": status if status in STATUSES else "todo",
        "priority": priority if priority in PRIORITIES else "medium",
        "deadline": deadline or None,
    }


def project_values(name: str, description: str) -> dict:
    return {"name": name.strip(), "description": description.strip()}


# --- task pages ------------------------------------------------------------


@app.get("/", response_class=HTMLResponse)
def index(request: Request, q: str = "", status: str = "", project_id: str = ""):
    selected_project = int(project_id) if project_id.isdigit() else None
    tasks = db.list_tasks(search=q, status=status, project_id=selected_project)
    projects = db.list_projects()
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "tasks": tasks,
            "statuses": STATUSES,
            "projects": projects,
            "project_names": {p.id: p.name for p in projects},
            "q": q,
            "status": status,
            "project_id": selected_project,
        },
    )


@app.get("/tasks/new", response_class=HTMLResponse)
def new_task_form(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="task_form.html",
        context={
            "task": None,
            "projects": db.list_projects(),
            "statuses": STATUSES,
            "priorities": PRIORITIES,
        },
    )


@app.post("/tasks")
def create_task(
    project_id: int = Form(...),
    title: str = Form(...),
    description: str = Form(""),
    status: str = Form("todo"),
    priority: str = Form("medium"),
    deadline: str = Form(""),
):
    values = read_form(project_id, title, description, status, priority, deadline)
    if not values["title"]:
        raise HTTPException(status_code=422, detail="Title is required")
    if db.get_project(values["project_id"]) is None:
        raise HTTPException(status_code=422, detail="Unknown project")
    db.create_task(values)
    return RedirectResponse(url="/", status_code=303)


@app.get("/tasks/{task_id:int}", response_class=HTMLResponse)
def task_detail(request: Request, task_id: int):
    task = db.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return templates.TemplateResponse(
        request=request,
        name="task_detail.html",
        context={"task": task, "project": db.get_project(task.project_id)},
    )


@app.get("/tasks/{task_id:int}/edit", response_class=HTMLResponse)
def edit_task_form(request: Request, task_id: int):
    task = db.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return templates.TemplateResponse(
        request=request,
        name="task_form.html",
        context={
            "task": task,
            "projects": db.list_projects(),
            "statuses": STATUSES,
            "priorities": PRIORITIES,
        },
    )


@app.post("/tasks/{task_id:int}/edit")
def update_task(
    task_id: int,
    project_id: int = Form(...),
    title: str = Form(...),
    description: str = Form(""),
    status: str = Form("todo"),
    priority: str = Form("medium"),
    deadline: str = Form(""),
):
    if db.get_task(task_id) is None:
        raise HTTPException(status_code=404, detail="Task not found")
    values = read_form(project_id, title, description, status, priority, deadline)
    if not values["title"]:
        raise HTTPException(status_code=422, detail="Title is required")
    if db.get_project(values["project_id"]) is None:
        raise HTTPException(status_code=422, detail="Unknown project")
    db.update_task(task_id, values)
    return RedirectResponse(url=f"/tasks/{task_id}", status_code=303)


@app.post("/tasks/{task_id:int}/delete")
def delete_task(task_id: int):
    if db.get_task(task_id) is None:
        raise HTTPException(status_code=404, detail="Task not found")
    db.delete_task(task_id)
    return RedirectResponse(url="/", status_code=303)


# --- project pages ---------------------------------------------------------


@app.get("/projects", response_class=HTMLResponse)
def projects_index(request: Request):
    projects = db.list_projects()
    counts = {p.id: len(db.list_tasks(project_id=p.id)) for p in projects}
    return templates.TemplateResponse(
        request=request,
        name="projects.html",
        context={"projects": projects, "counts": counts},
    )


@app.get("/projects/new", response_class=HTMLResponse)
def new_project_form(request: Request):
    return templates.TemplateResponse(
        request=request, name="project_form.html", context={"project": None}
    )


@app.post("/projects")
def create_project(name: str = Form(...), description: str = Form("")):
    values = project_values(name, description)
    if not values["name"]:
        raise HTTPException(status_code=422, detail="Name is required")
    db.create_project(values)
    return RedirectResponse(url="/projects", status_code=303)


@app.get("/projects/{project_id:int}", response_class=HTMLResponse)
def project_detail(request: Request, project_id: int):
    project = db.get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return templates.TemplateResponse(
        request=request,
        name="project_detail.html",
        context={"project": project, "tasks": db.list_tasks(project_id=project_id)},
    )


@app.get("/projects/{project_id:int}/edit", response_class=HTMLResponse)
def edit_project_form(request: Request, project_id: int):
    project = db.get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return templates.TemplateResponse(
        request=request, name="project_form.html", context={"project": project}
    )


@app.post("/projects/{project_id:int}/edit")
def update_project(
    project_id: int,
    name: str = Form(...),
    description: str = Form(""),
):
    if db.get_project(project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    values = project_values(name, description)
    if not values["name"]:
        raise HTTPException(status_code=422, detail="Name is required")
    db.update_project(project_id, values)
    return RedirectResponse(url=f"/projects/{project_id}", status_code=303)


@app.post("/projects/{project_id:int}/delete")
def delete_project(project_id: int):
    if db.get_project(project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    db.delete_project(project_id)
    return RedirectResponse(url="/projects", status_code=303)
