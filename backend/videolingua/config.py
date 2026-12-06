"""Runtime settings, read from environment variables or a .env file."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Provider keys. Only GROQ_API_KEY is required for a basic run.
    groq_api_key: str = ""
    sarvam_api_key: str = ""
    fal_key: str = ""

    # Models
    groq_stt_model: str = "whisper-large-v3-turbo"
    groq_llm_model: str = "openai/gpt-oss-120b"
    sarvam_translate_model: str = "sarvam-translate:v1"
    sarvam_tts_model: str = "bulbul:v3"
    sarvam_speaker_female: str = "priya"
    sarvam_speaker_male: str = "shubh"
    fal_lipsync_model: str = "fal-ai/sync-lipsync/v2"

    # Local engines (laptop mode). See README "Local mode".
    stt_engine: Literal["groq", "local"] = "groq"
    whisper_model: str = "small"
    translate_engine: Literal["api", "local"] = "api"
    xtts_enabled: bool = False
    coqui_tos_agreed: bool = False
    # Python interpreters for the workers; empty = the interpreter running the API.
    local_python: str = ""
    indictrans2_python: str = ""
    worker_timeout_seconds: int = 3600

    # Storage and limits
    data_dir: Path = Path("data")
    max_upload_mb: int = 200
    max_video_seconds: int = 600
    max_workers: int = 2

    # Timing: how much faster than normal a dubbed line may be played to fit its slot.
    max_speedup: float = 1.35

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"
    # Optional regex for extra allowed origins, e.g. Vercel preview URLs.
    cors_origin_regex: str = ""

    # If set, creating a job requires this code in the X-Access-Code header.
    access_code: str = ""

    @property
    def jobs_dir(self) -> Path:
        return self.data_dir / "jobs"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
