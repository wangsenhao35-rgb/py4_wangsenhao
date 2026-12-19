"""Pydantic schemas for the JSON API."""

from datetime import date as date_type

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

NAME_MAX = 100
GOAL_MAX = 300


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    created_at: str


class HabitBase(BaseModel):
    name: str = Field(
        min_length=1,
        max_length=NAME_MAX,
        description="Habit name.",
        examples=["Read 20 pages"],
    )
    goal: str = Field(
        default="",
        max_length=GOAL_MAX,
        description="What doing the habit means.",
        examples=["Read every day for at least 20 pages."],
    )

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Habit name must not be blank.")
        return value

    @field_validator("goal")
    @classmethod
    def strip_goal(cls, value: str) -> str:
        return value.strip()


class HabitCreate(HabitBase):
    """Body for POST /api/habits and PUT /api/habits/{id}."""


class HabitUpdate(BaseModel):
    """Body for PATCH /api/habits/{id}: at least one field is required."""

    name: str | None = Field(default=None, min_length=1, max_length=NAME_MAX)
    goal: str | None = Field(default=None, max_length=GOAL_MAX)

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("Habit name must not be blank.")
        return value

    @field_validator("goal")
    @classmethod
    def strip_goal(cls, value: str | None) -> str | None:
        return value.strip() if value is not None else None

    @model_validator(mode="after")
    def require_any_field(self) -> "HabitUpdate":
        if self.name is None and self.goal is None:
            raise ValueError("Provide at least one of 'name' or 'goal'.")
        return self


class HabitRead(HabitBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: str


class CheckinCreate(BaseModel):
    """Body for POST /api/habits/{id}/checkins."""

    date: date_type | None = Field(
        default=None, description="Check-in day; defaults to today.", examples=["2026-12-15"]
    )
    done: bool = Field(default=True, description="Whether the habit was done.")


class CheckinReplace(BaseModel):
    """Body for PUT /api/checkins/{id}."""

    date: date_type = Field(description="Check-in day.", examples=["2026-12-15"])
    done: bool = Field(default=True)


class CheckinUpdate(BaseModel):
    """Body for PATCH /api/checkins/{id}: at least one field is required."""

    date: date_type | None = None
    done: bool | None = None

    @model_validator(mode="after")
    def require_any_field(self) -> "CheckinUpdate":
        if self.date is None and self.done is None:
            raise ValueError("Provide at least one of 'date' or 'done'.")
        return self


class CheckinRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    habit_id: int
    date: date_type
    done: bool
    created_at: str


class DayStat(BaseModel):
    date: date_type
    weekday: str
    done: bool
    is_today: bool


class HabitStatsRead(BaseModel):
    habit_id: int
    today: date_type
    done_today: bool
    current_streak: int
    best_streak: int
    completed_last_7: int
    total_done: int
    week: list[DayStat]
