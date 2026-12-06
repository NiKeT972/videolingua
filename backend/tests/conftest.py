"""Shared fixtures: a tiny generated video and fake providers (no network, no API keys)."""

import math
import struct
import subprocess
import wave
from pathlib import Path

import pytest

from videolingua.config import Settings
from videolingua.models import Segment
from videolingua.pipeline.runner import Providers

SEGMENTS = [
    (0.3, 2.0, "Welcome to the demo."),
    (2.4, 4.2, "It costs 3,000 rupees today."),
    (4.6, 5.8, "Thank you."),
]


@pytest.fixture(scope="session")
def sample_video(tmp_path_factory) -> Path:
    out = tmp_path_factory.mktemp("media") / "sample.mp4"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            "testsrc=size=320x240:rate=25:duration=6",
            "-f",
            "lavfi",
            "-i",
            "sine=frequency=330:duration=6",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            "-shortest",
            str(out),
        ],
        check=True,
        capture_output=True,
    )
    return out


def write_tone(path: Path, seconds: float, rate: int = 24000) -> Path:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        frames = b"".join(
            struct.pack("<h", int(8000 * math.sin(2 * math.pi * 440 * i / rate)))
            for i in range(int(seconds * rate))
        )
        w.writeframes(frames)
    return path


class FakeTranscriber:
    name = "fake-stt"

    def transcribe(self, audio, language=None):
        assert audio.exists() and audio.stat().st_size > 0
        segs = [Segment(id=i, start=s, end=e, text=t) for i, (s, e, t) in enumerate(SEGMENTS)]
        return segs, language or "en"


class FakeTranslator:
    name = "fake-translate"
    table = {
        "Welcome to the demo.": "Bienvenue dans la démo.",
        "It costs 3,000 rupees today.": "Cela coûte 3000 roupies aujourd'hui.",
        "Thank you.": "",  # deliberately empty to exercise QA
    }

    def translate(self, segments, source, target, glossary):
        return {s.id: self.table.get(s.text, s.text) for s in segments}


class FakeVoice:
    name = "fake-voice"

    def synthesize(self, lines, target, gender, out_dir, reference=None):
        self.reference = reference
        # Make the second line too long for its slot so timing has to speed it up.
        return {i: write_tone(out_dir / f"raw_{i:04d}.wav", 2.3 if i == 1 else 1.0) for i in lines}


class FakeLipsync:
    name = "fake-lipsync"

    def run(self, video, audio, out):
        out.write_bytes(video.read_bytes())
        return out


@pytest.fixture
def fake_providers() -> Providers:
    return Providers(
        transcriber=FakeTranscriber,
        translator_for=lambda s, t: FakeTranslator(),
        voice_for=lambda t, pref: FakeVoice(),
        lipsync=FakeLipsync,
    )


@pytest.fixture
def settings(tmp_path) -> Settings:
    return Settings(_env_file=None, data_dir=tmp_path / "data", groq_api_key="test", fal_key="test-fal")
