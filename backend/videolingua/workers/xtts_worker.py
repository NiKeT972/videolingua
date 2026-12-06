"""Local voice cloning with Coqui XTTS v2 (CPU).

input:  {"reference": "speaker.wav", "language": "fr", "lines": {"0": "text", ...},
         "out_dir": "dir"}
output: {"files": {"0": "dir/raw_0000.wav", ...}, "sample_rate": 24000}

The speaker's voice is computed once from the reference clip, then reused for every line,
which is much faster on CPU than cloning per line. XTTS v2 is released under the Coqui
Public Model License (non-commercial); set COQUI_TOS_AGREED=1 to accept it.
"""

import json
import os
import sys

MODEL = "tts_models/multilingual/multi-dataset/xtts_v2"
LANGS = {
    "en",
    "es",
    "fr",
    "de",
    "it",
    "pt",
    "pl",
    "tr",
    "ru",
    "nl",
    "cs",
    "ar",
    "zh-cn",
    "ja",
    "hu",
    "ko",
    "hi",
}


def synthesize(reference: str, language: str, lines: dict[str, str], out_dir: str) -> dict:
    if language not in LANGS:
        raise ValueError(f"XTTS cannot speak '{language}'")
    if os.environ.get("COQUI_TOS_AGREED") != "1":
        raise SystemExit(
            "XTTS v2 is under the non-commercial Coqui Public Model License "
            "(https://coqui.ai/cpml). Read it, then set COQUI_TOS_AGREED=1 in backend/.env."
        )
    import soundfile as sf
    import torch
    from TTS.api import TTS

    torch.set_num_threads(max(1, (os.cpu_count() or 2) - 1))
    tts = TTS(MODEL).to("cpu")
    model = tts.synthesizer.tts_model
    gpt_latent, speaker_embedding = model.get_conditioning_latents(audio_path=[reference])
    rate = getattr(model.config.audio, "output_sample_rate", 24000)

    files: dict[str, str] = {}
    for key, text in lines.items():
        out = model.inference(
            text, language, gpt_latent, speaker_embedding, temperature=0.7, enable_text_splitting=True
        )
        path = os.path.join(out_dir, f"raw_{int(key):04d}.wav")
        sf.write(path, out["wav"], rate)
        files[key] = path
        print(f"xtts line {key} done", flush=True)
    return {"files": files, "sample_rate": rate}


def main(argv: list[str]) -> None:
    with open(argv[1], encoding="utf-8") as fh:
        job = json.load(fh)
    result = synthesize(job["reference"], job["language"], job["lines"], job["out_dir"])
    with open(argv[2], "w", encoding="utf-8") as fh:
        json.dump(result, fh)


if __name__ == "__main__":
    main(sys.argv)
