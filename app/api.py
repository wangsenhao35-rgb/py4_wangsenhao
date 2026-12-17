"""JSON API routes for habits, check-ins and statistics."""

from datetime import date as date_type
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Response

from . import db
from .models import Checkin, Habit
from .schemas import (
    CheckinCreate,
    CheckinRead,
    CheckinReplace,
    CheckinUpdate,
    DayStat,
    HabitCreate,
    HabitRead,
    HabitStatsRead,
    HabitUpdate,
)

router = APIRouter(prefix="/api", tags=["api"])

HabitStatus = Literal[
    "all", "done_today", "todo_today", "active_week", "inactive_week"
]


def _require_habit(habit_id: int) -> Habit:
    habit = db.get_habit(habit_id)
    if habit is None:
        raise HTTPException(status_code=404, detail="Habit not found")
    return habit


def _require_checkin(checkin_id: int) -> Checkin:
    checkin = db.get_checkin(checkin_id)
    if checkin is None:
        raise HTTPException(status_code=404, detail="Check-in not found")
    return checkin


def _checked_day(day: date_type) -> str:
    """Reject future dates and return the ISO string stored in SQLite."""
    if day > db.local_today():
        raise HTTPException(
            status_code=422, detail="Check-ins cannot be made for a future date."
        )
    return day.isoformat()


# --- habits ----------------------------------------------------------------


@router.get("/habits", response_model=list[HabitRead], summary="List habits")
def api_list_habits(
    q: str = Query(default="", description="Search by name or goal."),
    status: HabitStatus = Query(default="all", description="Check-in status filter."),
):
    summaries = db.list_habit_summaries(search=q.strip(), status=status)
    return [item.habit for item in summaries]


@router.post(
    "/habits",
    response_model=HabitRead,
    status_code=201,
    summary="Create a habit",
)
def api_create_habit(payload: HabitCreate):
    habit_id = db.create_habit(payload.model_dump())
    return db.get_habit(habit_id)


@router.get("/habits/{habit_id}", response_model=HabitRead, summary="Get a habit")
def api_get_habit(habit_id: int):
    return _require_habit(habit_id)


@router.put(
    "/habits/{habit_id}",
    response_model=HabitRead,
    summary="Replace a habit",
)
def api_replace_habit(habit_id: int, payload: HabitCreate):
    _require_habit(habit_id)
    db.update_habit(habit_id, payload.model_dump())
    return db.get_habit(habit_id)


@router.patch(
    "/habits/{habit_id}",
    response_model=HabitRead,
    summary="Update part of a habit",
)
def api_patch_habit(habit_id: int, payload: HabitUpdate):
    habit = _require_habit(habit_id)
    values = {
        "name": payload.name if payload.name is not None else habit.name,
        "goal": payload.goal if payload.goal is not None else habit.goal,
    }
    db.update_habit(habit_id, values)
    return db.get_habit(habit_id)


@router.delete(
    "/habits/{habit_id}",
    status_code=204,
    summary="Delete a habit and its check-ins",
)
def api_delete_habit(habit_id: int):
    _require_habit(habit_id)
    db.delete_habit(habit_id)
    return Response(status_code=204)


# --- check-ins of one habit ------------------------------------------------


@router.get(
    "/habits/{habit_id}/checkins",
    response_model=list[CheckinRead],
    summary="List check-ins of a habit",
)
def api_list_habit_checkins(
    habit_id: int,
    start: date_type | None = Query(default=None, description="Earliest day (inclusive)."),
    end: date_type | None = Query(default=None, description="Latest day (inclusive)."),
):
    _require_habit(habit_id)
    return db.list_checkins(
        habit_id=habit_id,
        start=start.isoformat() if start else None,
        end=end.isoformat() if end else None,
    )


@router.post(
    "/habits/{habit_id}/checkins",
    response_model=CheckinRead,
    status_code=201,
    responses={409: {"description": "A check-in for this habit and day already exists."}},
    summary="Create a check-in for a habit",
)
def api_create_checkin(habit_id: int, payload: CheckinCreate):
    _require_habit(habit_id)
    day = payload.date or db.local_today()
    day_iso = _checked_day(day)
    try:
        checkin_id = db.create_checkin(habit_id, day_iso, payload.done)
    except db.DuplicateCheckinError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return db.get_checkin(checkin_id)


@router.get(
    "/habits/{habit_id}/stats",
    response_model=HabitStatsRead,
    summary="Streak and last-7-days statistics of a habit",
)
def api_habit_stats(habit_id: int):
    stats = db.get_habit_stats(habit_id)
    if stats is None:
        raise HTTPException(status_code=404, detail="Habit not found")
    return {
        "habit_id": habit_id,
        **stats,
        "week": [
            DayStat(
                date=day.date,
                weekday=day.weekday,
                done=day.done,
                is_today=day.is_today,
            )
            for day in stats["week"]
        ],
    }


# --- check-ins -------------------------------------------------------------


@router.get("/checkins", response_model=list[CheckinRead], summary="List check-ins")
def api_list_checkins(
    habit_id: int | None = Query(default=None, description="Only check-ins of this habit."),
    start: date_type | None = Query(default=None, description="Earliest day (inclusive)."),
    end: date_type | None = Query(default=None, description="Latest day (inclusive)."),
):
    return db.list_checkins(
        habit_id=habit_id,
        start=start.isoformat() if start else None,
        end=end.isoformat() if end else None,
    )


@router.get(
    "/checkins/{checkin_id}", response_model=CheckinRead, summary="Get a check-in"
)
def api_get_checkin(checkin_id: int):
    return _require_checkin(checkin_id)


@router.put(
    "/checkins/{checkin_id}",
    response_model=CheckinRead,
    responses={409: {"description": "A check-in for this habit and day already exists."}},
    summary="Replace a check-in",
)
def api_replace_checkin(checkin_id: int, payload: CheckinReplace):
    _require_checkin(checkin_id)
    day_iso = _checked_day(payload.date)
    try:
        db.update_checkin(checkin_id, day_iso, payload.done)
    except db.DuplicateCheckinError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return db.get_checkin(checkin_id)


@router.patch(
    "/checkins/{checkin_id}",
    response_model=CheckinRead,
    responses={409: {"description": "A check-in for this habit and day already exists."}},
    summary="Update part of a check-in",
)
def api_patch_checkin(checkin_id: int, payload: CheckinUpdate):
    checkin = _require_checkin(checkin_id)
    day = payload.date if payload.date is not None else date_type.fromisoformat(checkin.date)
    done = payload.done if payload.done is not None else checkin.done
    day_iso = _checked_day(day)
    try:
        db.update_checkin(checkin_id, day_iso, done)
    except db.DuplicateCheckinError as exc:
        raise HTTPException(status_code=409, detail=str(exc))
    return db.get_checkin(checkin_id)


@router.delete(
    "/checkins/{checkin_id}", status_code=204, summary="Delete a check-in"
)
def api_delete_checkin(checkin_id: int):
    _require_checkin(checkin_id)
    db.delete_checkin(checkin_id)
    return Response(status_code=204)
