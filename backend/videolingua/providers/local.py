"""Local engines that run on a CPU laptop: faster-whisper, IndicTrans2 and XTTS v2.

Each one runs its worker script in a subprocess (see ``videolingua/workers``). That keeps
heavy ML libraries out of the API process, frees model memory after every stage, and lets
IndicTrans2 use its own virtual environment.
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

from videolingua.config import Settings
from videolingua.languages import Language
from videolingua.models import Segment
from videolingua.providers import ProviderError
from videolingua.providers.stt import parse_verbose_json

WORKERS = Path(__file__).resolve().parent.parent / "workers"


def run_worker(
    script: str,
    payload: dict,
    *,
    python: str = "",
    timeout: int = 3600,
    env: dict[str, str] | None = None,
) -> dict:
    """Run ``workers/<script>`` with a JSON payload and return its JSON result."""
    interpreter = python or sys.executable
    if not Path(interpreter).exists():
        raise ProviderError(f"Python for {script} not found: {interpreter}")
    with tempfile.TemporaryDirectory(prefix="vl-worker-") as tmp:
        src, dst = Path(tmp) / "in.json", Path(tmp) / "out.json"
        src.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
        try:
            proc = subprocess.run(
                [interpreter, str(WORKERS / script), str(src), str(dst)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
                env={**os.environ, "PYTHONIOENCODING": "utf-8", **(env or {})},
            )
        except subprocess.TimeoutExpired as exc:
            raise ProviderError(f"{script} timed out after {timeout}s") from exc
        if proc.returncode != 0 or not dst.exists():
            tail = "\n".join((proc.stderr or proc.stdout).strip().splitlines()[-12:])
            raise ProviderError(f"{script} failed:\n{tail}")
        return json.loads(dst.read_text(encoding="utf-8"))


class LocalWhisper:
    name = "local-whisper"

    def __init__(self, settings: Settings):
        self.settings = settings

    def transcribe(self, audio: Path, language: str | None = None) -> tuple[list[Segment], str]:
        result = run_worker(
            "whisper_worker.py",
            {"audio": str(audio), "language": language, "model": self.settings.whisper_model},
            python=self.settings.local_python,
            timeout=self.settings.worker_timeout_seconds,
        )
        return parse_verbose_json(result, fallback_language=language)


class LocalIndicTrans2:
    name = "local-indictrans2"

    def __init__(self, settings: Settings):
        self.settings = settings

    def translate(
        self, segments: list[Segment], source: Language, target: Language, glossary: dict[str, str]
    ) -> dict[int, str]:
        if not (source.flores and target.flores):
            raise ProviderError(f"IndicTrans2 cannot translate {source.name} -> {target.name}.")
        lines = {str(s.id): _apply_glossary_hint(s.text, glossary) for s in segments}
        result = run_worker(
            "indictrans2_worker.py",
            {"lines": lines, "source": source.flores, "target": target.flores},
            python=self.settings.indictrans2_python,
            timeout=self.settings.worker_timeout_seconds,
        )
        self.model = result.get("model", "")
        return {int(k): v for k, v in result["lines"].items()}


def _apply_glossary_hint(text: str, glossary: dict[str, str]) -> str:
    """IndicTrans2 has no glossary input; swap source terms for their required renderings."""
    for term, required in glossary.items():
        if term and term.casefold() in text.casefold():
            start = text.casefold().index(term.casefold())
            text = text[:start] + required + text[start + len(term) :]
    return text


class XTTSVoice:
    name = "local-xtts-clone"
    needs_reference = True

    def __init__(self, settings: Settings):
        if not settings.xtts_enabled:
            raise ProviderError("XTTS is not enabled (set XTTS_ENABLED=true in backend/.env).")
        if not settings.coqui_tos_agreed:
            raise ProviderError(
                "XTTS v2 uses the non-commercial Coqui Public Model License. Read "
                "https://coqui.ai/cpml and set COQUI_TOS_AGREED=true in backend/.env."
            )
        self.settings = settings

    def synthesize(
        self,
        lines: dict[int, str],
        target: Language,
        gender: str,
        out_dir: Path,
        reference: Path | None = None,
    ) -> dict[int, Path]:
        if not reference or not reference.exists():
            raise ProviderError("XTTS needs a reference clip of the original speaker.")
        result = run_worker(
            "xtts_worker.py",
            {
                "reference": str(reference),
                "language": target.code,
                "lines": {str(k): v for k, v in lines.items()},
                "out_dir": str(out_dir),
            },
            python=self.settings.local_python,
            timeout=self.settings.worker_timeout_seconds,
            env={"COQUI_TOS_AGREED": "1"},
        )
        return {int(k): Path(v) for k, v in result["files"].items()}
