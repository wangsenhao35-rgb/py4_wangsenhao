"""JSON API under /api, documented in the Swagger UI at /docs."""

from fastapi import APIRouter, HTTPException, Query, Response

from . import db
from .schemas import (
    ProjectCreate,
    ProjectOut,
    ProjectUpdate,
    TaskCreate,
    TaskOut,
    TaskUpdate,
)

router = APIRouter(prefix="/api", tags=["api"])


def task_values(payload: TaskCreate | TaskUpdate) -> dict:
    """Convert a validated payload into the dict expected by db.create_task."""
    data = payload.model_dump()
    data["title"] = data["title"].strip()
    data["description"] = data["description"].strip()
    return data


def project_values(payload: ProjectCreate | ProjectUpdate) -> dict:
    data = payload.model_dump()
    data["name"] = data["name"].strip()
    data["description"] = data["description"].strip()
    return data


# --- tasks -----------------------------------------------------------------


@router.get("/tasks", response_model=list[TaskOut])
def api_list_tasks(
    search: str = Query(default=""),
    status: str = Query(default=""),
    project_id: int | None = Query(default=None),
):
    return db.list_tasks(search=search, status=status, project_id=project_id)


@router.get("/tasks/{task_id}", response_model=TaskOut)
def api_get_task(task_id: int):
    task = db.get_task(task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return task


@router.post("/tasks", response_model=TaskOut, status_code=201)
def api_create_task(payload: TaskCreate):
    values = task_values(payload)
    if not values["title"]:
        raise HTTPException(status_code=422, detail="Title is required")
    if db.get_project(values["project_id"]) is None:
        raise HTTPException(status_code=422, detail="Unknown project")
    return db.get_task(db.create_task(values))


@router.put("/tasks/{task_id}", response_model=TaskOut)
def api_update_task(task_id: int, payload: TaskUpdate):
    if db.get_task(task_id) is None:
        raise HTTPException(status_code=404, detail="Task not found")
    values = task_values(payload)
    if not values["title"]:
        raise HTTPException(status_code=422, detail="Title is required")
    if db.get_project(values["project_id"]) is None:
        raise HTTPException(status_code=422, detail="Unknown project")
    db.update_task(task_id, values)
    return db.get_task(task_id)


@router.delete("/tasks/{task_id}", status_code=204)
def api_delete_task(task_id: int):
    if db.get_task(task_id) is None:
        raise HTTPException(status_code=404, detail="Task not found")
    db.delete_task(task_id)
    return Response(status_code=204)


# --- projects --------------------------------------------------------------


@router.get("/projects", response_model=list[ProjectOut])
def api_list_projects():
    return db.list_projects()


@router.get("/projects/{project_id}", response_model=ProjectOut)
def api_get_project(project_id: int):
    project = db.get_project(project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return project


@router.post("/projects", response_model=ProjectOut, status_code=201)
def api_create_project(payload: ProjectCreate):
    values = project_values(payload)
    if not values["name"]:
        raise HTTPException(status_code=422, detail="Name is required")
    return db.get_project(db.create_project(values))


@router.put("/projects/{project_id}", response_model=ProjectOut)
def api_update_project(project_id: int, payload: ProjectUpdate):
    if db.get_project(project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    values = project_values(payload)
    if not values["name"]:
        raise HTTPException(status_code=422, detail="Name is required")
    db.update_project(project_id, values)
    return db.get_project(project_id)


@router.delete("/projects/{project_id}", status_code=204)
def api_delete_project(project_id: int):
    if db.get_project(project_id) is None:
        raise HTTPException(status_code=404, detail="Project not found")
    db.delete_project(project_id)
    return Response(status_code=204)
