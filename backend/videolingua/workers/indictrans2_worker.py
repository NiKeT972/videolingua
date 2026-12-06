"""Local translation with IndicTrans2 distilled models (CPU).

input:  {"lines": {"0": "text", ...}, "source": "eng_Latn", "target": "kan_Knda",
         "batch_size": 8}
output: {"lines": {"0": "translation", ...}, "model": "ai4bharat/..."}

The models are gated on Hugging Face: accept the terms on the model page and log in once
with `hf auth login` before the first run.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

MODELS = {
    ("en", "indic"): "ai4bharat/indictrans2-en-indic-dist-200M",
    ("indic", "en"): "ai4bharat/indictrans2-indic-en-dist-200M",
    ("indic", "indic"): "ai4bharat/indictrans2-indic-indic-dist-320M",
}


def model_for(source: str, target: str) -> str:
    side = lambda code: "en" if code == "eng_Latn" else "indic"  # noqa: E731
    key = (side(source), side(target))
    if key not in MODELS:
        raise ValueError(f"IndicTrans2 does not translate {source} -> {target}")
    return MODELS[key]


def translate(lines: dict[str, str], source: str, target: str, batch_size: int = 8) -> dict:
    import torch
    from indic_processor import IndicProcessor
    from transformers import AutoModelForSeq2SeqLM, AutoTokenizer

    name = model_for(source, target)
    tokenizer = AutoTokenizer.from_pretrained(name, trust_remote_code=True)
    model = AutoModelForSeq2SeqLM.from_pretrained(name, trust_remote_code=True).eval()
    processor = IndicProcessor()
    torch.set_num_threads(max(1, (os.cpu_count() or 2) - 1))

    ids = list(lines)
    out: dict[str, str] = {}
    for i in range(0, len(ids), batch_size):
        chunk = ids[i : i + batch_size]
        batch, maps = processor.preprocess([lines[k] for k in chunk], source, target)
        inputs = tokenizer(
            batch, truncation=True, padding="longest", return_tensors="pt", return_attention_mask=True
        )
        with torch.inference_mode():
            generated = model.generate(
                **inputs, use_cache=True, min_length=0, max_length=256, num_beams=4, num_return_sequences=1
            )
        decoded = tokenizer.batch_decode(
            generated, skip_special_tokens=True, clean_up_tokenization_spaces=True
        )
        for key, text in zip(chunk, processor.postprocess(decoded, target, maps), strict=True):
            out[key] = text
    return {"lines": out, "model": name}


def main(argv: list[str]) -> None:
    with open(argv[1], encoding="utf-8") as fh:
        job = json.load(fh)
    result = translate(job["lines"], job["source"], job["target"], job.get("batch_size", 8))
    with open(argv[2], "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False)


if __name__ == "__main__":
    main(sys.argv)
