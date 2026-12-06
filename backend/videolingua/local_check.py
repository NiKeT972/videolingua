"""Download and smoke-test the local engines: python -m videolingua.local_check

Runs each enabled engine once on a tiny input, so model downloads happen here (a few GB the
first time) instead of during your first dub, and any setup problem shows up with a clear
message.
"""

import argparse
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from videolingua import media
from videolingua.config import get_settings
from videolingua.languages import get_language
from videolingua.models import Segment
from videolingua.providers import ProviderError
from videolingua.providers.local import LocalIndicTrans2, LocalWhisper, XTTSVoice


def _timed(label: str, fn):
    print(f"\n== {label}", flush=True)
    t0 = time.perf_counter()
    try:
        result = fn()
    except (ProviderError, media.MediaError) as exc:
        print(f"   FAILED: {exc}")
        return False
    print(f"   ok in {time.perf_counter() - t0:.1f}s -> {result}")
    return True


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--voice-sample", type=Path, help="A few seconds of someone speaking (WAV/MP3) to test XTTS cloning"
    )
    parser.add_argument("--target", default="hi", help="Language to translate into (default hi)")
    args = parser.parse_args()
    s = get_settings()
    results = []

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        tone = tmp / "tone.wav"
        subprocess.run(
            [
                media._bin("ffmpeg"),
                "-y",
                "-f",
                "lavfi",
                "-i",
                "sine=frequency=220:duration=3",
                "-ac",
                "1",
                "-ar",
                "22050",
                str(tone),
            ],
            check=True,
            capture_output=True,
        )

        if s.stt_engine == "local":
            results.append(
                _timed(
                    f"faster-whisper ({s.whisper_model})",
                    lambda: f"{len(LocalWhisper(s).transcribe(tone, 'en')[0])} segments (a tone has none)",
                )
            )
        if s.translate_engine == "local":
            seg = [Segment(id=0, start=0, end=1, text="Hello, how are you today?")]
            target = get_language(args.target)
            results.append(
                _timed(
                    f"IndicTrans2 en -> {target.name}",
                    lambda: LocalIndicTrans2(s).translate(seg, get_language("en"), target, {})[0],
                )
            )
        if s.xtts_enabled:
            ref = args.voice_sample or tone
            results.append(
                _timed(
                    "XTTS v2 voice clone",
                    lambda: XTTSVoice(s).synthesize(
                        {0: "Hello, this is a voice cloning test."},
                        get_language("en"),
                        "female",
                        tmp,
                        reference=ref,
                    )[0],
                )
            )

    if not results:
        print(
            "No local engines enabled. Set STT_ENGINE=local, TRANSLATE_ENGINE=local and/or "
            "XTTS_ENABLED=true in backend/.env."
        )
        return 1
    print("\nAll local engines work." if all(results) else "\nSome engines failed; see above.")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
