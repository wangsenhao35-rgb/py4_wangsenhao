"""FastAPI application and HTML routes for the habit tracker."""

import datetime as dt
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from . import db
from .api import router as api_router

BASE_DIR = Path(__file__).resolve().parent

FILTER_OPTIONS = (
    ("all", "All habits"),
    ("done_today", "Done today"),
    ("todo_today", "Not done today"),
    ("active_week", "Active in last 7 days"),
    ("inactive_week", "No check-ins in last 7 days"),
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.init_db()
    yield


app = FastAPI(
    title="Habit tracker",
    version="0.3.0",
    description=(
        "Habit tracker with check-ins. HTML pages are served at `/`, "
        "the JSON API at `/api` and the interactive documentation at `/docs`."
    ),
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")
app.include_router(api_router)


def read_values(name: str, goal: str) -> dict:
    return {"name": name.strip(), "goal": goal.strip()}


# --- habit pages -----------------------------------------------------------


@app.get("/", response_class=HTMLResponse)
def index(request: Request, q: str = "", status: str = "all"):
    search = q.strip()
    active_status = status if status in db.HABIT_FILTERS else "all"
    summaries = db.list_habit_summaries(search=search, status=active_status)
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "summaries": summaries,
            "q": search,
            "status": active_status,
            "filter_options": FILTER_OPTIONS,
        },
    )


@app.get("/habits/new", response_class=HTMLResponse)
def new_habit_form(request: Request):
    return templates.TemplateResponse(
        request=request,
        name="habit_form.html",
        context={"habit": None, "error": None},
    )


@app.post("/habits")
def create_habit(
    request: Request,
    name: str = Form(""),
    goal: str = Form(""),
):
    values = read_values(name, goal)
    if not values["name"]:
        return templates.TemplateResponse(
            request=request,
            name="habit_form.html",
            context={"habit": values, "error": "Habit name is required."},
            status_code=422,
        )
    habit_id = db.create_habit(values)
    return RedirectResponse(url=f"/habits/{habit_id}", status_code=303)


@app.get("/habits/{habit_id:int}", response_class=HTMLResponse)
def habit_detail(request: Request, habit_id: int):
    habit = db.get_habit(habit_id)
    if habit is None:
        raise HTTPException(status_code=404, detail="Habit not found")
    stats = db.get_habit_stats(habit_id)
    return templates.TemplateResponse(
        request=request,
        name="habit_detail.html",
        context={"habit": habit, "stats": stats},
    )


@app.get("/habits/{habit_id:int}/edit", response_class=HTMLResponse)
def edit_habit_form(request: Request, habit_id: int):
    habit = db.get_habit(habit_id)
    if habit is None:
        raise HTTPException(status_code=404, detail="Habit not found")
    return templates.TemplateResponse(
        request=request,
        name="habit_form.html",
        context={"habit": habit, "error": None},
    )


@app.post("/habits/{habit_id:int}/edit")
def update_habit(
    request: Request,
    habit_id: int,
    name: str = Form(""),
    goal: str = Form(""),
):
    habit = db.get_habit(habit_id)
    if habit is None:
        raise HTTPException(status_code=404, detail="Habit not found")
    values = read_values(name, goal)
    if not values["name"]:
        return templates.TemplateResponse(
            request=request,
            name="habit_form.html",
            context={
                "habit": {"id": habit_id, **values},
                "error": "Habit name is required.",
            },
            status_code=422,
        )
    db.update_habit(habit_id, values)
    return RedirectResponse(url=f"/habits/{habit_id}", status_code=303)


@app.post("/habits/{habit_id:int}/delete")
def delete_habit(habit_id: int):
    if db.get_habit(habit_id) is None:
        raise HTTPException(status_code=404, detail="Habit not found")
    db.delete_habit(habit_id)
    return RedirectResponse(url="/", status_code=303)


# --- check-in actions ------------------------------------------------------


@app.post("/habits/{habit_id:int}/checkins/toggle")
def toggle_checkin(habit_id: int, date: str = Form("")):
    """Toggle the check-in of a habit for today or one of the previous 6 days."""
    if db.get_habit(habit_id) is None:
        raise HTTPException(status_code=404, detail="Habit not found")
    try:
        day = dt.date.fromisoformat(date.strip())
    except ValueError:
        raise HTTPException(
            status_code=422, detail="Date must be in YYYY-MM-DD format."
        )
    today = db.local_today()
    if day > today:
        raise HTTPException(
            status_code=422, detail="Check-ins cannot be made for a future date."
        )
    if (today - day).days > 6:
        raise HTTPException(
            status_code=422,
            detail="Check-ins are allowed only for today and the previous 6 days.",
        )
    db.toggle_checkin(habit_id, day.isoformat())
    return RedirectResponse(url=f"/habits/{habit_id}#checkins", status_code=303)
