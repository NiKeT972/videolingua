from videolingua.models import Segment
from videolingua.pipeline import subtitles, timing


def segs(*spans):
    return [Segment(id=i, start=s, end=e, text="x") for i, (s, e) in enumerate(spans)]


def test_clip_that_fits_is_not_sped_up():
    plan = timing.plan(segs((0, 2), (3, 5)), {0: 1.5, 1: 1.0}, total_duration=6)
    assert [p.tempo for p in plan] == [1.0, 1.0]
    assert [p.start for p in plan] == [0, 3]


def test_long_clip_uses_following_pause_then_speeds_up():
    # Window for line 0 is 0..3 (until next line), minus the gap.
    plan = timing.plan(segs((0, 2), (3, 5)), {0: 3.5, 1: 1.0}, total_duration=6)
    assert 1.0 < plan[0].tempo <= 1.35
    assert plan[0].duration <= 3.0


def test_speedup_is_capped_and_drift_is_recorded():
    plan = timing.plan(segs((0, 1), (1.2, 2)), {0: 4.0, 1: 0.5}, total_duration=5, max_speedup=1.25)
    assert plan[0].tempo == 1.25
    assert plan[1].drift > 0
    summary = timing.summarize(plan, 5)
    assert summary["late_lines"] == 1
    assert summary["max_tempo"] == 1.25


def test_missing_clips_are_skipped():
    assert timing.plan(segs((0, 1)), {}, total_duration=2) == []
    assert timing.summarize([], 2) == {"segments": 0}


def test_srt_and_vtt_format():
    cues = [(0.0, 1.5, "Hello"), (61.25, 62.0, "World"), (63, 64, "  ")]
    srt = subtitles.to_srt(cues)
    assert srt.startswith("1\n00:00:00,000 --> 00:00:01,500\nHello\n")
    assert "2\n00:01:01,250 --> 00:01:02,000\nWorld" in srt
    assert "3\n" not in srt  # blank cue dropped
    vtt = subtitles.to_vtt(cues)
    assert vtt.startswith("WEBVTT\n\n00:00:00.000 --> 00:00:01.500")
