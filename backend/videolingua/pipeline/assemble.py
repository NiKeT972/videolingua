"""Place fitted clips on a silent timeline and write one WAV track."""

import wave
from pathlib import Path

from videolingua.pipeline.timing import Placement


def build_track(
    placements: list[Placement],
    clips: dict[int, Path],
    total_duration: float,
    out: Path,
    rate: int,
) -> Path:
    """All clips must already be mono 16-bit PCM at ``rate``."""
    end = max([total_duration] + [p.start + p.duration for p in placements])
    n_samples = int(round(end * rate))
    buf = bytearray(n_samples * 2)

    for p in placements:
        with wave.open(str(clips[p.segment_id]), "rb") as w:
            if w.getframerate() != rate or w.getnchannels() != 1 or w.getsampwidth() != 2:
                raise ValueError(f"Clip {p.segment_id} is not mono 16-bit {rate} Hz")
            frames = w.readframes(w.getnframes())
        offset = int(round(p.start * rate)) * 2
        stop = min(offset + len(frames), len(buf))
        # Later clips overwrite overlaps; the timing plan keeps overlaps out.
        buf[offset:stop] = frames[: stop - offset]

    with wave.open(str(out), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(buf))
    return out
