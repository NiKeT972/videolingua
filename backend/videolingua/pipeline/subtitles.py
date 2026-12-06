"""SRT and WebVTT writers."""

from pathlib import Path


def _ts(seconds: float, sep: str) -> str:
    ms = int(round(max(seconds, 0.0) * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


Cue = tuple[float, float, str]


def to_srt(cues: list[Cue]) -> str:
    blocks = []
    for i, (start, end, text) in enumerate(c for c in cues if c[2].strip()):
        blocks.append(f"{i + 1}\n{_ts(start, ',')} --> {_ts(end, ',')}\n{text.strip()}\n")
    return "\n".join(blocks)


def to_vtt(cues: list[Cue]) -> str:
    body = "\n".join(
        f"{_ts(start, '.')} --> {_ts(end, '.')}\n{text.strip()}\n"
        for start, end, text in cues
        if text.strip()
    )
    return "WEBVTT\n\n" + body


def write_pair(cues: list[Cue], stem: Path) -> tuple[Path, Path]:
    srt = stem.with_suffix(".srt")
    vtt = stem.with_suffix(".vtt")
    srt.write_text(to_srt(cues), encoding="utf-8")
    vtt.write_text(to_vtt(cues), encoding="utf-8")
    return srt, vtt
