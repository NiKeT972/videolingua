"""Speech-to-text with Whisper on Groq."""

from pathlib import Path

from videolingua.languages import normalize_whisper_language
from videolingua.models import Segment
from videolingua.providers import ProviderError
from videolingua.providers.http import request

GROQ_STT_URL = "https://api.groq.com/openai/v1/audio/transcriptions"
MAX_UPLOAD_BYTES = 25 * 1024 * 1024  # Groq free-tier file limit


class GroqTranscriber:
    name = "groq-whisper"

    def __init__(self, api_key: str, model: str):
        if not api_key:
            raise ProviderError("GROQ_API_KEY is not set; it is required for transcription.")
        self.api_key = api_key
        self.model = model

    def transcribe(self, audio: Path, language: str | None = None) -> tuple[list[Segment], str]:
        if audio.stat().st_size > MAX_UPLOAD_BYTES:
            raise ProviderError("Audio is larger than 25 MB; use a shorter video.")
        data = {"model": self.model, "response_format": "verbose_json", "temperature": "0"}
        if language:
            data["language"] = "or" if language == "od" else language
        with audio.open("rb") as fh:
            resp = request(
                "POST",
                GROQ_STT_URL,
                service="Groq transcription",
                headers={"Authorization": f"Bearer {self.api_key}"},
                data=data,
                files={"file": (audio.name, fh, "audio/flac")},
                timeout=300,
            )
        return parse_verbose_json(resp.json(), fallback_language=language)


def parse_verbose_json(payload: dict, fallback_language: str | None = None) -> tuple[list[Segment], str]:
    segments: list[Segment] = []
    for raw in payload.get("segments") or []:
        text = (raw.get("text") or "").strip()
        if not text or raw.get("no_speech_prob", 0) > 0.85:
            continue
        segments.append(
            Segment(id=len(segments), start=float(raw["start"]), end=float(raw["end"]), text=text)
        )
    if not segments and (payload.get("text") or "").strip():
        raise ProviderError("Transcription returned no timestamps; cannot time the dub.")
    lang = normalize_whisper_language(payload.get("language")) or fallback_language
    if not lang:
        raise ProviderError(
            f"Detected language '{payload.get('language')}' is not supported; "
            "choose the source language explicitly."
        )
    return segments, lang
