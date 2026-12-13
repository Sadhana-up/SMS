from enum import Enum

from pydantic import BaseModel, Field


class VisualType(str, Enum):
    title = "title"
    bullets = "bullets"
    diagram = "diagram"
    equation = "equation"


class Visual(BaseModel):
    type: VisualType
    elements: list[str] = Field(default_factory=list)
    bullets: list[str] = Field(default_factory=list)


class Scene(BaseModel):
    id: str
    heading: str
    narration: str
    visual: Visual
    audio_url: str | None = None
    audio_duration_sec: float | None = None
    duration_in_frames: int | None = None


class Lesson(BaseModel):
    title: str
    fps: int = 30
    width: int = 1920
    height: int = 1080
    scenes: list[Scene] = Field(default_factory=list)


class JobStatus(str, Enum):
    queued = "queued"
    scripting = "scripting"
    storyboard_ready = "storyboard_ready"
    done = "done"
    error = "error"


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class Job(BaseModel):
    id: str
    question: str
    status: JobStatus = JobStatus.queued
    progress: int = 0
    message: str = ""
    research: str | None = None
    lesson: Lesson | None = None
    error: str | None = None
