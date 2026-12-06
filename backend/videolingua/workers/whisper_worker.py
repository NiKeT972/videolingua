"""Local speech-to-text with faster-whisper (CPU, int8).

input:  {"audio": path, "language": "hi" | null, "model": "small"}
output: {"language": "hi", "segments": [{"start", "end", "text", "no_speech_prob"}]}
        (the same shape as Groq's verbose_json, so one parser handles both)
"""

import json
import sys


def transcribe(audio: str, language: str | None, model_size: str) -> dict:
    from faster_whisper import WhisperModel

    model = WhisperModel(model_size, device="cpu", compute_type="int8")
    segments, info = model.transcribe(
        audio,
        language=language,
        vad_filter=True,
        beam_size=5,
        condition_on_previous_text=False,
    )
    return {
        "language": info.language,
        "segments": [
            {"start": s.start, "end": s.end, "text": s.text, "no_speech_prob": s.no_speech_prob}
            for s in segments
        ],
    }


def main(argv: list[str]) -> None:
    src, dst = argv[1], argv[2]
    with open(src, encoding="utf-8") as fh:
        job = json.load(fh)
    lang = job.get("language")
    result = transcribe(job["audio"], "or" if lang == "od" else lang, job.get("model", "small"))
    with open(dst, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv)
