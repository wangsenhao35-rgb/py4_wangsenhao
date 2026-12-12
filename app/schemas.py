"""Pydantic schemas for the JSON API."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Status = Literal["todo", "in_progress", "done"]
Priority = Literal["low", "medium", "high"]


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    created_at: str | None = None


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1)
    description: str = ""


class ProjectUpdate(BaseModel):
    name: str = Field(min_length=1)
    description: str = ""


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    project_id: int
    title: str
    description: str
    status: str
    priority: str
    deadline: str | None = None
    created_at: str | None = None


class TaskCreate(BaseModel):
    project_id: int
    title: str = Field(min_length=1)
    description: str = ""
    status: Status = "todo"
    priority: Priority = "medium"
    deadline: str | None = None


class TaskUpdate(BaseModel):
    project_id: int
    title: str = Field(min_length=1)
    description: str = ""
    status: Status = "todo"
    priority: Priority = "medium"
    deadline: str | None = None
