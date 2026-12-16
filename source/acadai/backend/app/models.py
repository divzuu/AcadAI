"""Pydantic models shared by the routers and the deterministic rules engine."""
from __future__ import annotations

from datetime import date as Date
from datetime import datetime, time
from typing import Literal
from uuid import UUID
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    computed_field,
    field_validator,
    model_validator,
)

Category = Literal["assignment", "project", "quiz", "exam", "other"]
TaskType = Literal["exam", "quiz", "project_submission", "presentation", "lab", "assignment", "discussion", "reading", "other"]
Urgency = Literal["low", "medium", "high", "critical"]
Status = Literal["todo", "in_progress", "done"]
Severity = Literal["low", "medium", "high"]
Semester = Literal["1st", "2nd", "mid_year"]


# --------------------------------------------------------------------------- profile
class Profile(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: UUID
    full_name: str = ""
    program: str | None = None
    year_level: int | None = None
    timezone: str = "Asia/Manila"
    study_start: time = time(16, 0)
    study_end: time = time(22, 0)
    daily_study_hours: float = 3.0

    @property
    def tz(self) -> ZoneInfo:
        try:
            return ZoneInfo(self.timezone)
        except ZoneInfoNotFoundError:
            return ZoneInfo("UTC")


class ProfileUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    full_name: str | None = Field(None, max_length=120)
    program: str | None = Field(None, max_length=120)
    year_level: int | None = Field(None, ge=1, le=10)
    timezone: str | None = None
    study_start: time | None = None
    study_end: time | None = None
    daily_study_hours: float | None = Field(None, ge=0.5, le=16)

    @field_validator("timezone")
    @classmethod
    def _valid_timezone(cls, value: str | None) -> str | None:
        if value is None:
            return value
        try:
            ZoneInfo(value)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError("Unknown timezone") from exc
        return value

    @model_validator(mode="after")
    def _window_order(self) -> ProfileUpdate:
        if self.study_start and self.study_end and self.study_end <= self.study_start:
            raise ValueError("study_end must be after study_start")
        return self


# --------------------------------------------------------------------------- classes
class ClassCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=120)
    course_code: str | None = Field(None, max_length=30)
    day_of_week: int = Field(ge=0, le=6, description="0 = Monday ... 6 = Sunday")
    start_time: time
    end_time: time
    location: str | None = Field(None, max_length=120)
    semester: Semester
    year_level: int = Field(ge=1, le=10)

    @field_validator("semester", mode="before")
    @classmethod
    def _normalize_semester(cls, value):
        if isinstance(value, str) and value.strip().casefold() == "mid year":
            return "mid_year"
        return value

    @model_validator(mode="after")
    def _order(self) -> ClassCreate:
        if self.end_time <= self.start_time:
            raise ValueError("end_time must be after start_time")
        return self


class ClassRow(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: UUID
    title: str
    course_code: str | None = None
    day_of_week: int
    start_time: time
    end_time: time
    location: str | None = None
    semester: Semester = "1st"
    year_level: int = 1

    @field_validator("semester", mode="before")
    @classmethod
    def _normalize_semester(cls, value):
        if isinstance(value, str) and value.strip().casefold() == "mid year":
            return "mid_year"
        return value


# --------------------------------------------------------------------------- tasks
class Subtask(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: UUID
    task_id: UUID | None = None
    title: str
    is_done: bool = False
    position: int = 0
    estimated_hours: float | None = None


class SubtaskIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    estimated_hours: float | None = Field(None, gt=0, le=100)


class SubtasksCreate(BaseModel):
    items: list[SubtaskIn] = Field(min_length=1, max_length=20)


class SubtaskUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(None, min_length=1, max_length=200)
    is_done: bool | None = None


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str = Field(min_length=1, max_length=200)
    description: str | None = Field(None, max_length=5000)
    category: Category = "assignment"
    task_type: TaskType = "other"
    grade_weight: float | None = Field(None, ge=0, le=100)
    urgency: Urgency = "medium"
    course: str | None = Field(None, max_length=60)
    semester: Semester | None = None
    year_level: int | None = Field(None, ge=1, le=10)
    due_at: AwareDatetime
    estimated_hours: float = Field(2.0, gt=0, le=200)

    @field_validator("semester", mode="before")
    @classmethod
    def _normalize_semester(cls, value):
        if isinstance(value, str) and value.strip().casefold() == "mid year":
            return "mid_year"
        return value


class TaskUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = Field(None, max_length=5000)
    category: Category | None = None
    task_type: TaskType | None = None
    grade_weight: float | None = Field(None, ge=0, le=100)
    urgency: Urgency | None = None
    course: str | None = Field(None, max_length=60)
    semester: Semester | None = None
    year_level: int | None = Field(None, ge=1, le=10)
    due_at: AwareDatetime | None = None
    estimated_hours: float | None = Field(None, gt=0, le=200)
    status: Status | None = None

    @field_validator("semester", mode="before")
    @classmethod
    def _normalize_semester(cls, value):
        if isinstance(value, str) and value.strip().casefold() == "mid year":
            return "mid_year"
        return value


class TaskRow(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: UUID
    title: str
    description: str | None = None
    category: Category = "assignment"
    task_type: TaskType = "other"
    grade_weight: float | None = None
    urgency: Urgency = "medium"
    course: str | None = None
    semester: Semester | None = None
    year_level: int | None = None
    due_at: AwareDatetime
    estimated_hours: float = 2.0
    status: Status = "todo"
    completed_at: AwareDatetime | None = None
    created_at: AwareDatetime | None = None
    updated_at: AwareDatetime | None = None
    subtasks: list[Subtask] = Field(default_factory=list)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def remaining_hours(self) -> float:
        """Estimated hours left, reduced by the share of subtasks already done."""
        if self.status == "done":
            return 0.0
        total = len(self.subtasks)
        if total:
            done = sum(1 for s in self.subtasks if s.is_done)
            return round(self.estimated_hours * (1 - done / total), 2)
        return self.estimated_hours


class PriorityResult(BaseModel):
    score: float
    label: Literal["critical", "high", "medium", "low", "done"]
    reasons: list[str] = Field(default_factory=list)
    is_overdue: bool = False
    hours_left: float = 0.0


class TaskOut(TaskRow):
    priority_score: float = 0.0
    priority_label: str = "low"
    priority_reasons: list[str] = Field(default_factory=list)
    is_overdue: bool = False


# --------------------------------------------------------------------------- schedule
class ScheduleEvent(BaseModel):
    """A class meeting, an exam/quiz (timed) or an assignment/project deadline (point in time).

    `start`/`end` are naive datetimes in the student's local timezone.
    """

    id: str
    kind: Literal["class", "exam", "deadline"]
    title: str
    start: datetime
    end: datetime
    course: str | None = None
    location: str | None = None
    task_id: str | None = None
    category: Category | None = None
    urgency: Urgency | None = None
    status: Status | None = None
    semester: Semester | None = None
    year_level: int | None = None

    @computed_field  # type: ignore[prop-decorator]
    @property
    def date(self) -> Date:
        return self.start.date()

    @computed_field  # type: ignore[prop-decorator]
    @property
    def start_time(self) -> str:
        return self.start.strftime("%H:%M")

    @computed_field  # type: ignore[prop-decorator]
    @property
    def end_time(self) -> str:
        return self.end.strftime("%H:%M")


class Conflict(BaseModel):
    type: Literal["class_overlap", "exam_overlap", "tight_turnaround", "overloaded_day"]
    severity: Severity
    date: Date
    message: str
    event_ids: list[str] = Field(default_factory=list)


class DailyLoad(BaseModel):
    date: Date
    planned_hours: float
    capacity_hours: float
    utilization: float  # planned / capacity (9.99 when there is work but no free time)


class HeavyWeek(BaseModel):
    week_start: Date
    week_end: Date
    planned_hours: float
    capacity_hours: float
    deadline_count: int
    severity: Severity
    reason: str


class ScheduleOut(BaseModel):
    today: Date
    timezone: str
    study_start: str
    study_end: str
    events: list[ScheduleEvent]
    conflicts: list[Conflict]
    daily_load: list[DailyLoad]
    heavy_weeks: list[HeavyWeek]


# --------------------------------------------------------------------------- dashboard
class Metrics(BaseModel):
    total_tasks: int
    completed_tasks: int
    open_tasks: int
    overdue_tasks: int
    due_next_7_days: int
    completion_rate: float  # percent
    on_time_rate: float  # percent of completed tasks finished by their deadline
    hours_completed: float
    hours_remaining: float


class SeriesPoint(BaseModel):
    date: Date
    completed: int
    due: int


class CategoryStat(BaseModel):
    category: Category
    total: int
    completed: int


# --------------------------------------------------------------------------- AI outputs
class AISubtask(BaseModel):
    title: str
    estimated_hours: float


class AIBreakdown(BaseModel):
    """Schema Ollama must follow for project breakdowns."""

    subtasks: list[AISubtask]
    tip: str


class PriorityItem(BaseModel):
    task_id: str
    title: str
    rank: int
    score: float
    label: str
    reason: str


class StudyBlockOut(BaseModel):
    task_id: str
    task_title: str
    date: Date
    start: str
    end: str
    focus: str
    break_before_minutes: int = 0


class RecommendationsOut(BaseModel):
    source: Literal["ollama", "rules"]
    summary: str
    priorities: list[PriorityItem]
    study_blocks: list[StudyBlockOut]
    warnings: list[str]
    advice: str | None = None
    advice_status: Literal["timeout", "unavailable"] | None = None


class DashboardOut(BaseModel):
    today: Date
    timezone: str
    metrics: Metrics
    priorities: list[TaskOut]
    upcoming: list[TaskOut]
    conflicts: list[Conflict]
    heavy_weeks: list[HeavyWeek]
    daily_load: list[DailyLoad]
    completion_series: list[SeriesPoint]
    by_category: list[CategoryStat]
    study_plan: RecommendationsOut


class BreakdownIn(BaseModel):
    task_id: UUID
    save: bool = False


class BreakdownOut(BaseModel):
    task_id: UUID
    subtasks: list[AISubtask]
    tip: str
    saved: bool


class ChatIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class ChatReference(BaseModel):
    number: int
    title: str
    url: str


class ChatOut(BaseModel):
    reply: str
    references: list[ChatReference] = Field(default_factory=list)


class ChatMessage(BaseModel):
    model_config = ConfigDict(extra="ignore")

    id: UUID
    role: Literal["user", "assistant"]
    content: str
    created_at: AwareDatetime
    references: list[ChatReference] = Field(default_factory=list)
