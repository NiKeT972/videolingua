"""Data shapes shared by the pipeline, the job store and the API."""

from typing import Literal

from pydantic import BaseModel, Field

Severity = Literal["error", "warning", "info"]
JobStatus = Literal["queued", "running", "completed", "failed"]

STAGES: list[tuple[str, str]] = [
    ("extract", "Extract audio"),
    ("transcribe", "Transcribe"),
    ("translate", "Translate"),
    ("qa", "Translation QA"),
    ("voice", "Generate voice"),
    ("assemble", "Fit timing and mix"),
    ("mux", "Build video"),
    ("lipsync", "Lip-sync"),
]


class Segment(BaseModel):
    id: int
    start: float
    end: float
    text: str
    translation: str = ""

    @property
    def duration(self) -> float:
        return max(0.0, self.end - self.start)


class QAIssue(BaseModel):
    segment_id: int | None
    check: str
    severity: Severity
    message: str


class QAReport(BaseModel):
    score: float  # 0-100
    passed: bool
    counts: dict[str, int]
    issues: list[QAIssue]


class JobOptions(BaseModel):
    target_language: str
    source_language: str = "auto"
    voice_gender: Literal["female", "male"] = "female"
    tts_provider: Literal["auto", "edge", "sarvam", "xtts"] = "auto"
    subtitles: bool = True
    lipsync: bool = False
    original_audio_volume: float = Field(0.0, ge=0.0, le=0.5)
    glossary: dict[str, str] = Field(default_factory=dict)


class StageState(BaseModel):
    key: str
    label: str
    status: Literal["pending", "running", "done", "skipped", "failed"] = "pending"
    detail: str = ""
    seconds: float | None = None


class Job(BaseModel):
    id: str
    created_at: float
    updated_at: float
    status: JobStatus = "queued"
    filename: str
    options: JobOptions
    stages: list[StageState]
    progress: float = 0.0
    error: str | None = None
    detected_language: str | None = None
    providers: dict[str, str] = Field(default_factory=dict)
    duration_seconds: float | None = None
    artifacts: dict[str, str] = Field(default_factory=dict)  # label -> filename in results/
    qa: QAReport | None = None
    timing: dict[str, float] = Field(default_factory=dict)  # summary of timing fit
    segments: list[Segment] = Field(default_factory=list)
    # Where each dubbed line was placed: {"segment_id", "start", "duration", "tempo", "drift"}
    placements: list[dict] = Field(default_factory=list)
