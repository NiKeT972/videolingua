"""Thin wrappers around ffmpeg / ffprobe."""

import json
import shutil
import subprocess
from pathlib import Path


class MediaError(RuntimeError):
    pass


def _bin(name: str) -> str:
    path = shutil.which(name)
    if not path:
        raise MediaError(f"{name} was not found on PATH. Install FFmpeg and try again.")
    return path


def run(args: list[str]) -> subprocess.CompletedProcess:
    proc = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        tail = "\n".join(proc.stderr.strip().splitlines()[-8:])
        raise MediaError(f"{Path(args[0]).name} failed:\n{tail}")
    return proc


def probe(path: Path) -> dict:
    proc = run(
        [
            _bin("ffprobe"),
            "-v",
            "error",
            "-print_format",
            "json",
            "-show_format",
            "-show_streams",
            str(path),
        ]
    )
    return json.loads(proc.stdout)


def duration(path: Path) -> float:
    info = probe(path)
    value = info.get("format", {}).get("duration")
    if value is None:
        raise MediaError(f"Could not read duration of {path.name}")
    return float(value)


def has_stream(path: Path, kind: str) -> bool:
    return any(s.get("codec_type") == kind for s in probe(path).get("streams", []))


def extract_speech_audio(video: Path, out: Path) -> Path:
    """16 kHz mono FLAC: small enough for the STT upload limit, lossless for accuracy."""
    run([_bin("ffmpeg"), "-y", "-i", str(video), "-vn", "-ac", "1", "-ar", "16000", "-c:a", "flac", str(out)])
    return out


def extract_wav(video: Path, out: Path, rate: int = 22050) -> Path:
    """Mono 16-bit WAV of the original audio (used for the voice-clone reference)."""
    run(
        [
            _bin("ffmpeg"),
            "-y",
            "-i",
            str(video),
            "-vn",
            "-ac",
            "1",
            "-ar",
            str(rate),
            "-c:a",
            "pcm_s16le",
            str(out),
        ]
    )
    return out


TRIM_SILENCE = (
    "silenceremove=start_periods=1:start_threshold=-45dB,"
    "areverse,silenceremove=start_periods=1:start_threshold=-45dB,areverse"
)


def normalize_clip(src: Path, out: Path, rate: int, tempo: float = 1.0) -> Path:
    """Convert a TTS clip to mono PCM WAV, trim edge silence, optionally speed it up."""
    filters = [TRIM_SILENCE]
    if abs(tempo - 1.0) > 1e-3:
        filters.append(f"atempo={tempo:.4f}")
    run(
        [
            _bin("ffmpeg"),
            "-y",
            "-i",
            str(src),
            "-af",
            ",".join(filters),
            "-ac",
            "1",
            "-ar",
            str(rate),
            "-c:a",
            "pcm_s16le",
            str(out),
        ]
    )
    return out


def mux(
    video: Path,
    dub_audio: Path,
    out: Path,
    *,
    original_volume: float = 0.0,
    subtitles: Path | None = None,
    subtitle_language: str | None = None,
) -> Path:
    """Replace (or duck under) the original audio with the dub, optionally add soft subtitles."""
    args = [_bin("ffmpeg"), "-y", "-i", str(video), "-i", str(dub_audio)]
    if subtitles:
        args += ["-i", str(subtitles)]

    keep_original = original_volume > 0 and has_stream(video, "audio")
    if keep_original:
        args += [
            "-filter_complex",
            f"[0:a]volume={original_volume:.2f}[bg];[1:a][bg]amix=inputs=2:duration=first:normalize=0[aout]",
            "-map",
            "0:v:0",
            "-map",
            "[aout]",
        ]
    else:
        args += ["-map", "0:v:0", "-map", "1:a:0"]

    args += ["-c:v", "copy", "-c:a", "aac", "-b:a", "192k"]
    if subtitles:
        args += ["-map", "2:s:0", "-c:s", "mov_text"]
        if subtitle_language:
            args += ["-metadata:s:s:0", f"language={subtitle_language}"]
    args += ["-movflags", "+faststart", str(out)]
    run(args)
    return out
