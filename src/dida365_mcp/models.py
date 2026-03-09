"""Pydantic models for Dida365 API request/response payloads."""

from __future__ import annotations

from enum import IntEnum, StrEnum
from typing import Optional

from pydantic import BaseModel, Field


# --------------------------------------------------------------------------- #
#  Enums
# --------------------------------------------------------------------------- #


class TaskPriority(IntEnum):
    """Task priority levels in Dida365.

    0 = None, 1 = Low, 3 = Medium, 5 = High.
    """

    NONE = 0
    LOW = 1
    MEDIUM = 3
    HIGH = 5


class TaskStatus(IntEnum):
    """Task completion status."""

    INCOMPLETE = 0
    COMPLETED = 2


class ViewMode(StrEnum):
    """Project view modes."""

    LIST = "list"
    KANBAN = "kanban"
    TIMELINE = "timeline"


class ProjectKind(StrEnum):
    """Project kind."""

    TASK = "TASK"
    NOTE = "NOTE"


# --------------------------------------------------------------------------- #
#  Project models
# --------------------------------------------------------------------------- #


class Project(BaseModel):
    """A Dida365 project (list)."""

    id: str
    name: str
    color: Optional[str] = None
    sort_order: Optional[int] = Field(None, alias="sortOrder")
    view_mode: Optional[str] = Field(None, alias="viewMode")
    kind: Optional[str] = None
    closed: Optional[bool] = None
    group_id: Optional[str] = Field(None, alias="groupId")
    permission: Optional[str] = None

    model_config = {"populate_by_name": True}


class ProjectData(BaseModel):
    """A project with its tasks and columns.

    Note: ``tasks`` only includes **incomplete** tasks.
    """

    project: Project
    tasks: list[Task] = []
    columns: list[dict] = []


class ProjectCreate(BaseModel):
    """Payload for creating a project."""

    name: str
    color: Optional[str] = None
    view_mode: Optional[str] = Field(None, alias="viewMode")
    kind: Optional[str] = None

    model_config = {"populate_by_name": True}


class ProjectUpdate(BaseModel):
    """Payload for updating a project."""

    id: str
    name: Optional[str] = None
    color: Optional[str] = None
    view_mode: Optional[str] = Field(None, alias="viewMode")
    kind: Optional[str] = None

    model_config = {"populate_by_name": True}


# --------------------------------------------------------------------------- #
#  Task models
# --------------------------------------------------------------------------- #


class ChecklistItem(BaseModel):
    """A checklist sub-item within a task."""

    id: Optional[str] = None
    title: str
    status: int = TaskStatus.INCOMPLETE
    sort_order: Optional[int] = Field(None, alias="sortOrder")
    start_date: Optional[str] = Field(None, alias="startDate")
    is_all_day: Optional[bool] = Field(None, alias="isAllDay")
    time_zone: Optional[str] = Field(None, alias="timeZone")
    completed_time: Optional[str] = Field(None, alias="completedTime")

    model_config = {"populate_by_name": True}


class Task(BaseModel):
    """A Dida365 task."""

    id: str
    project_id: str = Field(alias="projectId")
    title: str
    content: Optional[str] = None
    desc: Optional[str] = None
    priority: int = TaskPriority.NONE
    status: int = TaskStatus.INCOMPLETE
    is_all_day: Optional[bool] = Field(None, alias="isAllDay")
    start_date: Optional[str] = Field(None, alias="startDate")
    due_date: Optional[str] = Field(None, alias="dueDate")
    time_zone: Optional[str] = Field(None, alias="timeZone")
    reminders: list[str] = []
    repeat_flag: Optional[str] = Field(None, alias="repeatFlag")
    completed_time: Optional[str] = Field(None, alias="completedTime")
    sort_order: Optional[int] = Field(None, alias="sortOrder")
    tags: list[str] = []
    items: list[ChecklistItem] = []

    model_config = {"populate_by_name": True}


class TaskCreate(BaseModel):
    """Payload for creating a task.

    Set ``project_id`` to ``""`` (empty string) to create in the Inbox.
    """

    title: str
    project_id: str = Field(default="", alias="projectId")
    content: Optional[str] = None
    desc: Optional[str] = None
    priority: int = TaskPriority.NONE
    is_all_day: Optional[bool] = Field(None, alias="isAllDay")
    start_date: Optional[str] = Field(None, alias="startDate")
    due_date: Optional[str] = Field(None, alias="dueDate")
    time_zone: Optional[str] = Field(None, alias="timeZone")
    reminders: Optional[list[str]] = None
    repeat_flag: Optional[str] = Field(None, alias="repeatFlag")
    sort_order: Optional[int] = Field(None, alias="sortOrder")
    tags: list[str] = []
    items: list[ChecklistItem] = []

    model_config = {"populate_by_name": True}


class TaskUpdate(BaseModel):
    """Payload for updating a task.

    Both ``id`` and ``project_id`` are required by the API.
    """

    id: str
    project_id: str = Field(alias="projectId")
    title: Optional[str] = None
    content: Optional[str] = None
    desc: Optional[str] = None
    priority: Optional[int] = None
    is_all_day: Optional[bool] = Field(None, alias="isAllDay")
    start_date: Optional[str] = Field(None, alias="startDate")
    due_date: Optional[str] = Field(None, alias="dueDate")
    time_zone: Optional[str] = Field(None, alias="timeZone")
    reminders: Optional[list[str]] = None
    repeat_flag: Optional[str] = Field(None, alias="repeatFlag")
    tags: Optional[list[str]] = None
    items: Optional[list[ChecklistItem]] = None

    model_config = {"populate_by_name": True}
