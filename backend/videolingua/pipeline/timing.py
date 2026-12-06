"""Fit each dubbed line into the time the original speaker used.

Translated speech is usually longer or shorter than the source. For each segment we
take the window from its start until the next segment starts (so natural pauses can be
borrowed), then speed the clip up just enough to fit, capped at ``max_speedup``. If a
clip still does not fit, it overflows and the next line starts a little late; the drift
is recorded so the report can show how faithful the timing is.
"""

from dataclasses import dataclass

from videolingua.models import Segment

GAP = 0.05  # seconds of breathing room between consecutive lines


@dataclass
class Placement:
    segment_id: int
    start: float  # where the clip is placed in the output track
    tempo: float  # playback speed factor applied (1.0 = unchanged)
    duration: float  # clip length after tempo
    drift: float  # start - original start (>= 0)


def plan(
    segments: list[Segment],
    clip_durations: dict[int, float],
    total_duration: float,
    max_speedup: float = 1.35,
) -> list[Placement]:
    ordered = sorted(segments, key=lambda s: s.start)
    placements: list[Placement] = []
    cursor = 0.0
    for i, seg in enumerate(ordered):
        clip = clip_durations.get(seg.id, 0.0)
        if clip <= 0:
            continue
        window_end = ordered[i + 1].start if i + 1 < len(ordered) else total_duration
        start = max(seg.start, cursor)
        available = max(window_end - start - GAP, 0.1)
        tempo = min(max(clip / available, 1.0), max_speedup)
        placed = clip / tempo
        placements.append(
            Placement(seg.id, round(start, 3), round(tempo, 3), round(placed, 3), round(start - seg.start, 3))
        )
        cursor = start + placed + GAP
    return placements


def summarize(placements: list[Placement], total_duration: float) -> dict[str, float]:
    if not placements:
        return {"segments": 0}
    tempos = [p.tempo for p in placements]
    end = max(p.start + p.duration for p in placements)
    return {
        "segments": len(placements),
        "sped_up": sum(1 for t in tempos if t > 1.001),
        "mean_tempo": round(sum(tempos) / len(tempos), 3),
        "max_tempo": round(max(tempos), 3),
        "max_drift_seconds": round(max(p.drift for p in placements), 3),
        "late_lines": sum(1 for p in placements if p.drift > 0.25),
        "overrun_seconds": round(max(0.0, end - total_duration), 3),
    }
