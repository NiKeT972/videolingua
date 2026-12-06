"""Build a clean reference clip of the original speaker for voice cloning.

XTTS learns a voice from a few seconds of speech. We take the longest transcribed speech
segments (so silence, music and short noises are left out), keep them in their original
order, and join them with short pauses until there are 8-15 seconds of speech.
"""

import wave
from pathlib import Path

from videolingua.models import Segment

MIN_SEGMENT = 1.0
TARGET_SECONDS = 12.0
MAX_SECONDS = 15.0
PAUSE = 0.15


def pick_segments(
    segments: list[Segment], target: float = TARGET_SECONDS, limit: float = MAX_SECONDS
) -> list[Segment]:
    candidates = sorted(
        (s for s in segments if s.duration >= MIN_SEGMENT), key=lambda s: s.duration, reverse=True
    )
    chosen, total = [], 0.0
    for seg in candidates:
        if total >= target:
            break
        take = min(seg.duration, limit - total)
        if take < MIN_SEGMENT:
            continue
        chosen.append(Segment(id=seg.id, start=seg.start, end=seg.start + take, text=seg.text))
        total += take
    if not chosen and segments:  # very short clips: use whatever speech exists
        chosen = [max(segments, key=lambda s: s.duration)]
    return sorted(chosen, key=lambda s: s.start)


def build_reference(source_wav: Path, segments: list[Segment], out: Path) -> Path:
    """``source_wav`` must be mono 16-bit PCM (any rate)."""
    picked = pick_segments(segments)
    with wave.open(str(source_wav), "rb") as w:
        rate, width = w.getframerate(), w.getsampwidth()
        frames = w.readframes(w.getnframes())
    pause = b"\x00" * int(PAUSE * rate) * width
    parts = []
    for seg in picked:
        a, b = int(seg.start * rate) * width, int(seg.end * rate) * width
        parts.append(frames[a:b])
    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(width)
        w.setframerate(rate)
        w.writeframes(pause.join(parts))
    return out
