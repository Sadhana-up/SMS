from enum import Enum
from time import time
from typing import Any

from pydantic import BaseModel, Field, field_validator


class VisualType(str, Enum):
    title = "title"
    bullets = "bullets"
    diagram = "diagram"
    equation = "equation"


class VisualComponent(str, Enum):
    title = "TitleScene"
    bullets = "BulletListScene"
    diagram = "DiagramScene"
    equation = "EquationScene"


class Visual(BaseModel):
    type: VisualType
    component: VisualComponent
    instructions: str = ""
    elements: list[str] = Field(default_factory=list)
    bullets: list[str] = Field(default_factory=list)
    props: dict[str, Any] = Field(default_factory=dict)
    cache_key: str | None = None


class Scene(BaseModel):
    id: str
    heading: str
    description: str = ""
    narration: str
    keywords: list[str] = Field(default_factory=list)
    visual: Visual
    duration_sec: float | None = Field(
        default=None,
        description="Estimated spoken duration of this scene's narration in seconds.",
    )
    start_sec: float | None = Field(
        default=None,
        description="Scene start time on the lesson timeline in seconds.",
    )
    end_sec: float | None = Field(
        default=None,
        description="Scene end time on the lesson timeline in seconds.",
    )
    audio_url: str | None = None
    audio_duration_sec: float | None = None
    start_frame: int | None = None
    duration_in_frames: int | None = None


class Lesson(BaseModel):
    schema_version: str = "1.0"
    question: str | None = None
    title: str
    subject: str = "General"
    summary: str = ""
    language: str = "en"
    fps: int = 30
    width: int = 1920
    height: int = 1080
    total_duration_sec: float | None = None
    scenes: list[Scene] = Field(default_factory=list)


class JobStatus(str, Enum):
    queued = "queued"
    scripting = "scripting"
    storyboard_ready = "storyboard_ready"
    done = "done"
    error = "error"


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)

    @field_validator("question", mode="before")
    @classmethod
    def _strip_question(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class Job(BaseModel):
    id: str
    question: str
    user_id: str | None = Field(default=None, exclude=True)
    created_at: float = Field(default_factory=time, exclude=True)
    status: JobStatus = JobStatus.queued
    progress: int = 0
    message: str = ""
    research: str | None = None
    lesson: Lesson | None = None
    lesson_file: str | None = Field(default=None, exclude=True)
    error: str | None = None
