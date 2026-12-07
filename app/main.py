"""FastAPI application and routes for the task tracker."""

from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import db
from .models import PRIORITIES, STATUSES

BASE_DIR = Path(__file__).resolve().parent


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(title="Task tracker", version="0.1.0", lifespan=lifespan)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")


def read_form(
    title: str, description: str, status: str, priority: str, deadline: str
) -> dict:
    return {
        "title": title.strip(),
        "description": description.strip(),
        "status": status if status in STATUSES else "todo",
        "priority": priority if priority in PRIORITIES else "medium",
        "deadline": deadline or None,
    }


@app.get("/", response_class=HTMLResponse)
def index(request: Request, q: str = "", status: str = ""):
    tasks = db.list_tasks(search=q, status=status)
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "tasks": tasks,
            "statuses": STATUSES,
            "q": q,
            "status": status,
        },
    )


@app.get("/tasks/new", response_class=HTMLResponse)
def new_task_form(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="task_form.html",
        context={
            "task": None,
            "statuses": STATUSES,
            "priorities": PRIORITIES,
        },
    )


@app.post("/tasks")
def create_task(
    title: str = Form(...),
    description: str = Form(""),
    status: str = Form("todo"),
    priority: str = Form("medium"),
    deadline: str = Form(""),
):
    values = read_form(title, description, status, priority, deadline)
    if not values["title"]:
        raise HTTPException(status_code=422, detail="Title is required")
    db.create_task(values)
    return RedirectResponse(url="/", status_code=303)


@app.get("/tasks/{task_id:int}", response_class=HTMLResponse)
def task_detail(request: Request, task_id: int):
    task = db.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return templates.TemplateResponse(
        request=request, name="task_detail.html", context={"task": task}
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
            "statuses": STATUSES,
            "priorities": PRIORITIES,
        },
    )


@app.post("/tasks/{task_id:int}/edit")
def update_task(
    task_id: int,
    title: str = Form(...),
    description: str = Form(""),
    status: str = Form("todo"),
    priority: str = Form("medium"),
    deadline: str = Form(""),
):
    if db.get_task(task_id) is None:
        raise HTTPException(status_code=404, detail="Task not found")
    values = read_form(title, description, status, priority, deadline)
    if not values["title"]:
        raise HTTPException(status_code=422, detail="Title is required")
    db.update_task(task_id, values)
    return RedirectResponse(url=f"/tasks/{task_id}", status_code=303)


@app.post("/tasks/{task_id:int}/delete")
def delete_task(task_id: int):
    if db.get_task(task_id) is None:
        raise HTTPException(status_code=404, detail="Task not found")
    db.delete_task(task_id)
    return RedirectResponse(url="/", status_code=303)
