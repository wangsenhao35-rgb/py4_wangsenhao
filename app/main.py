"""FastAPI application, session authentication and HTML routes."""

import datetime as dt
from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.middleware.sessions import SessionMiddleware

from . import db
from .api import router as api_router
from .auth import (
    get_secret_key,
    hash_password,
    safe_next_url,
    using_default_secret_key,
    validate_password,
    validate_username,
    verify_password,
)

BASE_DIR = Path(__file__).resolve().parent

FILTER_OPTIONS = (
    ("all", "All habits"),
    ("done_today", "Done today"),
    ("todo_today", "Not done today"),
    ("active_week", "Active in last 7 days"),
    ("inactive_week", "No check-ins in last 7 days"),
)

# Pages that are reachable without a session. Everything else (HTML pages and
# the JSON API except these) requires login.
PUBLIC_PATHS = {
    "/login",
    "/register",
    "/docs",
    "/openapi.json",
    "/redoc",
    "/favicon.ico",
}
PUBLIC_PREFIXES = ("/static/",)


@asynccontextmanager
async def lifespan(app: FastAPI):
    if using_default_secret_key():
        print(
            "WARNING: SECRET_KEY is not set; using the development default. "
            "Set the SECRET_KEY environment variable in production."
        )
    db.init_db()
    yield


app = FastAPI(
    title="Habit tracker",
    version="0.4.0",
    description=(
        "Multi-user habit tracker with check-ins. HTML pages are served at `/`, "
        "the JSON API at `/api` and the interactive documentation at `/docs`. "
        "Register or log in at `/register` and `/login`; the API and pages "
        "require the session cookie created by logging in."
    ),
    lifespan=lifespan,
)
app.mount("/static", StaticFiles(directory=BASE_DIR / "static"), name="static")
templates = Jinja2Templates(directory=BASE_DIR / "templates")
app.include_router(api_router)


@app.middleware("http")
async def auth_middleware(request: Request, call_next):
    """Load the logged-in user, protect pages and return 401 for anonymous API calls."""
    path = request.url.path
    if path.startswith(PUBLIC_PREFIXES) or path == "/favicon.ico":
        return await call_next(request)

    user_id = request.session.get("user_id")
    user = db.get_user(user_id) if isinstance(user_id, int) else None
    if user_id is not None and user is None:
        request.session.clear()
    request.state.user = user

    if path == "/api" or path.startswith("/api/"):
        if user is None:
            return JSONResponse(status_code=401, content={"detail": "Not authenticated."})
    elif path not in PUBLIC_PATHS:
        if user is None:
            target = path
            if request.url.query:
                target += "?" + request.url.query
            return RedirectResponse(
                url="/login?next=" + quote(target, safe="/"),
                status_code=303,
            )
    return await call_next(request)


# Session cookies are signed with SECRET_KEY (development fallback documented
# in README). Added after the auth middleware so the session is available to it.
app.add_middleware(
    SessionMiddleware,
    secret_key=get_secret_key(),
    session_cookie="habits_session",
    max_age=14 * 24 * 60 * 60,
    same_site="lax",
    https_only=False,
)


def read_values(name: str, goal: str) -> dict:
    return {"name": name.strip(), "goal": goal.strip()}


# --- authentication --------------------------------------------------------


@app.get("/register", response_class=HTMLResponse)
def register_form(request: Request):
    if request.state.user is not None:
        return RedirectResponse(url="/", status_code=303)
    return templates.TemplateResponse(
        request=request,
        name="register.html",
        context={"error": None, "username": ""},
    )


@app.post("/register", response_class=HTMLResponse)
def register(
    request: Request,
    username: str = Form(""),
    password: str = Form(""),
    password_confirm: str = Form(""),
):
    if request.state.user is not None:
        return RedirectResponse(url="/", status_code=303)
    username_clean = username.strip()
    error = validate_username(username_clean) or validate_password(password)
    if error is None and password != password_confirm:
        error = "Passwords do not match."
    if error is not None:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={"error": error, "username": username_clean},
            status_code=422,
        )
    try:
        user_id = db.create_user(username_clean, hash_password(password))
    except db.DuplicateUsernameError:
        return templates.TemplateResponse(
            request=request,
            name="register.html",
            context={"error": "That username is already taken.", "username": username_clean},
            status_code=422,
        )
    db.seed_demo_data(user_id)
    request.session.clear()
    request.session["user_id"] = user_id
    return RedirectResponse(url="/", status_code=303)


@app.get("/login", response_class=HTMLResponse)
def login_form(request: Request, next: str = ""):
    if request.state.user is not None:
        return RedirectResponse(url="/", status_code=303)
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={"error": None, "username": "", "next": safe_next_url(next)},
    )


@app.post("/login", response_class=HTMLResponse)
def login(
    request: Request,
    username: str = Form(""),
    password: str = Form(""),
    next: str = Form(""),
):
    if request.state.user is not None:
        return RedirectResponse(url="/", status_code=303)
    username_clean = username.strip()
    record = db.get_user_credentials(username_clean) if username_clean else None
    if record is None or not verify_password(password, record[1]):
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={
                "error": "Invalid username or password.",
                "username": username_clean,
                "next": safe_next_url(next),
            },
            status_code=401,
        )
    user, _ = record
    request.session.clear()
    request.session["user_id"] = user.id
    return RedirectResponse(url=safe_next_url(next), status_code=303)


@app.post("/logout")
def logout(request: Request):
    request.session.clear()
    return RedirectResponse(url="/login", status_code=303)


# --- habit pages -----------------------------------------------------------


@app.get("/", response_class=HTMLResponse)
def index(request: Request, q: str = "", status: str = "all"):
    user = request.state.user
    search = q.strip()
    active_status = status if status in db.HABIT_FILTERS else "all"
    summaries = db.list_habit_summaries(user.id, search=search, status=active_status)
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
    user = request.state.user
    values = read_values(name, goal)
    if not values["name"]:
        return templates.TemplateResponse(
            request=request,
            name="habit_form.html",
            context={"habit": values, "error": "Habit name is required."},
            status_code=422,
        )
    habit_id = db.create_habit(user.id, values)
    return RedirectResponse(url=f"/habits/{habit_id}", status_code=303)


@app.get("/habits/{habit_id:int}", response_class=HTMLResponse)
def habit_detail(request: Request, habit_id: int):
    user = request.state.user
    habit = db.get_habit(user.id, habit_id)
    if habit is None:
        raise HTTPException(status_code=404, detail="Habit not found")
    stats = db.get_habit_stats(user.id, habit_id)
    return templates.TemplateResponse(
        request=request,
        name="habit_detail.html",
        context={"habit": habit, "stats": stats},
    )


@app.get("/habits/{habit_id:int}/edit", response_class=HTMLResponse)
def edit_habit_form(request: Request, habit_id: int):
    user = request.state.user
    habit = db.get_habit(user.id, habit_id)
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
    user = request.state.user
    habit = db.get_habit(user.id, habit_id)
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
    db.update_habit(user.id, habit_id, values)
    return RedirectResponse(url=f"/habits/{habit_id}", status_code=303)


@app.post("/habits/{habit_id:int}/delete")
def delete_habit(request: Request, habit_id: int):
    user = request.state.user
    if db.get_habit(user.id, habit_id) is None:
        raise HTTPException(status_code=404, detail="Habit not found")
    db.delete_habit(user.id, habit_id)
    return RedirectResponse(url="/", status_code=303)


# --- check-in actions ------------------------------------------------------


@app.post("/habits/{habit_id:int}/checkins/toggle")
def toggle_checkin(request: Request, habit_id: int, date: str = Form("")):
    """Toggle the check-in of a habit for today or one of the previous 6 days."""
    user = request.state.user
    if db.get_habit(user.id, habit_id) is None:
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
    db.toggle_checkin(user.id, habit_id, day.isoformat())
    return RedirectResponse(url=f"/habits/{habit_id}#checkins", status_code=303)
