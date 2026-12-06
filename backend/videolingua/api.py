"""HTTP API: upload a video, poll its job, download results."""

import hmac
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import ValidationError

from videolingua import __version__, media
from videolingua.config import Settings, get_settings
from videolingua.jobs import JobNotFound, JobStore
from videolingua.languages import LANGUAGES
from videolingua.models import Job, JobOptions
from videolingua.pipeline.runner import Providers, Runner

ALLOWED_SUFFIXES = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi"}
CHUNK = 1024 * 1024


def create_app(settings: Settings | None = None, providers: Providers | None = None) -> FastAPI:
    settings = settings or get_settings()
    store = JobStore(settings.jobs_dir)
    runner = Runner(store, settings, providers)
    executor = ThreadPoolExecutor(max_workers=settings.max_workers)

    app = FastAPI(title="VideoLingua API", version=__version__)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_origin_regex=settings.cors_origin_regex or None,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type", "X-Access-Code"],
    )
    app.state.store, app.state.runner, app.state.executor = store, runner, executor

    @app.get("/api/health")
    def health() -> dict:
        try:
            media._bin("ffmpeg")
            ffmpeg_ok = True
        except media.MediaError:
            ffmpeg_ok = False
        return {
            "status": "ok",
            "version": __version__,
            "ffmpeg": ffmpeg_ok,
            "access_code_required": bool(settings.access_code),
            "engines": {
                "transcribe": "local-whisper" if settings.stt_engine == "local" else "groq-whisper",
                "translate": "local-indictrans2" if settings.translate_engine == "local" else "api",
                "voice_clone": settings.xtts_enabled,
            },
            "providers": {
                "groq": bool(settings.groq_api_key),
                "sarvam": bool(settings.sarvam_api_key),
                "lipsync": bool(settings.fal_key),
                "edge_tts": True,
            },
        }

    @app.get("/api/languages")
    def languages() -> list[dict]:
        out = []
        for lang in LANGUAGES.values():
            voices = []
            if lang.edge_female:
                voices.append("edge")
            if lang.sarvam_code and settings.sarvam_api_key:
                voices.append("sarvam")
            if lang.xtts and settings.xtts_enabled:
                voices.append("xtts")
            out.append(
                {
                    "code": lang.code,
                    "name": lang.name,
                    "indic": lang.indic,
                    "voices": voices,
                    "available_as_target": bool(voices),
                }
            )
        return out

    @app.get("/api/jobs")
    def list_jobs() -> list[dict]:
        return [
            {
                "id": j.id,
                "filename": j.filename,
                "status": j.status,
                "progress": j.progress,
                "target_language": j.options.target_language,
                "created_at": j.created_at,
            }
            for j in store.list()
        ]

    @app.post("/api/jobs", status_code=201)
    async def create_job(
        video: UploadFile = File(...),
        target_language: str = Form(...),
        source_language: str = Form("auto"),
        voice_gender: str = Form("female"),
        tts_provider: str = Form("auto"),
        subtitles: bool = Form(True),
        lipsync: bool = Form(False),
        original_audio_volume: float = Form(0.0),
        glossary: str = Form(""),
        x_access_code: str = Header(""),
    ) -> Job:
        if settings.access_code and not hmac.compare_digest(
            x_access_code.encode(), settings.access_code.encode()
        ):
            raise HTTPException(401, "A valid access code is required to start a dub.")
        suffix = Path(video.filename or "").suffix.lower()
        if suffix not in ALLOWED_SUFFIXES:
            raise HTTPException(400, f"Unsupported file type '{suffix or '?'}'.")
        if target_language not in LANGUAGES:
            raise HTTPException(400, f"Unsupported target language '{target_language}'.")
        if source_language != "auto" and source_language not in LANGUAGES:
            raise HTTPException(400, f"Unsupported source language '{source_language}'.")
        if source_language == target_language:
            raise HTTPException(400, "Source and target language are the same.")
        if lipsync and not settings.fal_key:
            raise HTTPException(400, "Lip-sync is not configured on this server (FAL_KEY).")
        try:
            options = JobOptions(
                target_language=target_language,
                source_language=source_language,
                voice_gender=voice_gender,
                tts_provider=tts_provider,
                subtitles=subtitles,
                lipsync=lipsync,
                original_audio_volume=original_audio_volume,
                glossary=_parse_glossary(glossary),
            )
        except (ValidationError, ValueError) as exc:
            raise HTTPException(400, f"Invalid options: {exc}") from exc

        job = store.create(_safe_name(video.filename or f"video{suffix}"), options)
        dest = store.paths(job.id)["input"] / f"source{suffix}"
        limit = settings.max_upload_mb * CHUNK
        written = 0
        with dest.open("wb") as fh:
            while chunk := await video.read(CHUNK):
                written += len(chunk)
                if written > limit:
                    fh.close()
                    dest.unlink(missing_ok=True)
                    job.status, job.error = "failed", "Upload too large."
                    store.save(job)
                    raise HTTPException(413, f"File is larger than {settings.max_upload_mb} MB.")
                fh.write(chunk)
        executor.submit(runner.run, job.id)
        return job

    @app.get("/api/jobs/{job_id}")
    def get_job(job_id: str) -> Job:
        try:
            return store.get(job_id)
        except JobNotFound as exc:
            raise HTTPException(404, "Job not found.") from exc

    @app.get("/api/jobs/{job_id}/files/{name}")
    def get_file(job_id: str, name: str) -> FileResponse:
        try:
            path = store.result_file(job_id, name)
        except JobNotFound as exc:
            raise HTTPException(404, "File not found.") from exc
        media_type = {".vtt": "text/vtt; charset=utf-8", ".srt": "application/x-subrip"}.get(path.suffix)
        return FileResponse(path, filename=path.name, media_type=media_type)

    return app


def _safe_name(name: str) -> str:
    return re.sub(r"[^\w.\- ]", "_", Path(name).name)[:120]


def _parse_glossary(raw: str) -> dict[str, str]:
    """Accepts JSON ({"term": "translation"}) or lines like 'term = translation'."""
    raw = raw.strip()
    if not raw:
        return {}
    if raw.startswith("{"):
        data = json.loads(raw)
        return {str(k).strip(): str(v).strip() for k, v in data.items() if str(k).strip()}
    out = {}
    for line in raw.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            if k.strip() and v.strip():
                out[k.strip()] = v.strip()
    return out
