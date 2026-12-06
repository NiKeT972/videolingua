"""Local-mode plumbing, tested without the real models (fakes mirror the library APIs)."""

import importlib.util
import sys
import types
import wave
from pathlib import Path

import pytest

from videolingua.config import Settings
from videolingua.jobs import JobStore
from videolingua.languages import get_language
from videolingua.models import JobOptions, Segment
from videolingua.pipeline.reference import build_reference, pick_segments
from videolingua.pipeline.runner import Providers, Runner
from videolingua.providers import ProviderError, local
from videolingua.providers.translate import choose_translator
from videolingua.providers.tts import choose_voice
from videolingua.workers.indic_processor import IndicProcessor

from .conftest import FakeTranscriber, FakeTranslator, write_tone

EN, KN, HI, FR, DE = (get_language(c) for c in ("en", "kn", "hi", "fr", "de"))
WORKERS = Path(local.__file__).resolve().parent.parent / "workers"


def cfg(**kw):
    return Settings(_env_file=None, **kw)


def load_worker(name):
    spec = importlib.util.spec_from_file_location(name, WORKERS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


# ---- IndicTrans2 processor (pure-Python port) --------------------------------------------
def test_indic_processor_english_to_kannada_round_trip():
    ip = IndicProcessor()
    batch, maps = ip.preprocess(["Mail me at a.b@x.com today."], "eng_Latn", "kan_Knda")
    # Moses tokenisation turns "<ID1>" into "< ID1 >", exactly as in IndicTransToolkit.
    assert batch[0] == "eng_Latn kan_Knda Mail me at < ID1 > today ."
    # The model writes Indic output in Devanagari; postprocess restores the target script
    # and the placeholder, in whichever spacing the model produced.
    (text,) = ip.postprocess(["नमस्कार < ID1 > ."], "kan_Knda", maps)
    assert text == "ನಮಸ್ಕಾರ a.b@x.com."


def test_indic_processor_transliterates_indic_source_to_devanagari():
    ip = IndicProcessor()
    batch, _ = ip.preprocess(["ನಮಸ್ಕಾರ ೧೨"], "kan_Knda", "eng_Latn")
    assert batch[0].startswith("kan_Knda eng_Latn ")
    assert "नमस्कार" in batch[0] and "12" in batch[0]


def test_indictrans2_model_selection():
    w = load_worker("indictrans2_worker")
    assert w.model_for("eng_Latn", "kan_Knda").endswith("en-indic-dist-200M")
    assert w.model_for("hin_Deva", "eng_Latn").endswith("indic-en-dist-200M")
    assert w.model_for("hin_Deva", "tam_Taml").endswith("indic-indic-dist-320M")


# ---- workers with fake model libraries ---------------------------------------------------
def test_whisper_worker_shapes_output(monkeypatch):
    class FakeModel:
        def __init__(self, size, device, compute_type):
            assert (size, device, compute_type) == ("small", "cpu", "int8")

        def transcribe(self, audio, **kw):
            seg = types.SimpleNamespace(start=0.0, end=1.5, text=" Hello", no_speech_prob=0.02)
            return iter([seg]), types.SimpleNamespace(language="en")

    monkeypatch.setitem(sys.modules, "faster_whisper", types.SimpleNamespace(WhisperModel=FakeModel))
    out = load_worker("whisper_worker").transcribe("a.wav", None, "small")
    assert out == {
        "language": "en",
        "segments": [{"start": 0.0, "end": 1.5, "text": " Hello", "no_speech_prob": 0.02}],
    }


def test_xtts_worker_clones_once_and_writes_each_line(monkeypatch, tmp_path):
    calls = {"latents": 0, "lines": []}

    class FakeXtts:
        config = types.SimpleNamespace(audio=types.SimpleNamespace(output_sample_rate=24000))

        def get_conditioning_latents(self, audio_path):
            calls["latents"] += 1
            return "gpt", "spk"

        def inference(self, text, language, gpt, spk, **kw):
            calls["lines"].append((text, language, gpt, spk))
            return {"wav": [0.0] * 10}

    class FakeTTS:
        def __init__(self, name):
            self.synthesizer = types.SimpleNamespace(tts_model=FakeXtts())

        def to(self, device):
            return self

    written = []
    monkeypatch.setitem(sys.modules, "TTS", types.ModuleType("TTS"))
    monkeypatch.setitem(sys.modules, "TTS.api", types.SimpleNamespace(TTS=FakeTTS))
    monkeypatch.setitem(sys.modules, "torch", types.SimpleNamespace(set_num_threads=lambda n: None))
    monkeypatch.setitem(
        sys.modules, "soundfile", types.SimpleNamespace(write=lambda p, d, r: written.append((p, r)))
    )
    monkeypatch.setenv("COQUI_TOS_AGREED", "1")

    out = load_worker("xtts_worker").synthesize(
        "ref.wav", "fr", {"0": "Bonjour", "3": "Merci"}, str(tmp_path)
    )
    assert calls["latents"] == 1
    assert [c[0] for c in calls["lines"]] == ["Bonjour", "Merci"]
    assert out["files"]["3"].endswith("raw_0003.wav") and written[0][1] == 24000


def test_xtts_worker_requires_license_acceptance(monkeypatch):
    monkeypatch.delenv("COQUI_TOS_AGREED", raising=False)
    with pytest.raises(SystemExit, match="Coqui Public Model License"):
        load_worker("xtts_worker").synthesize("r.wav", "fr", {}, ".")


# ---- subprocess runner -------------------------------------------------------------------
def test_run_worker_round_trip_and_errors(tmp_path, monkeypatch):
    (tmp_path / "ok.py").write_text(
        "import json,sys\nd=json.load(open(sys.argv[1],encoding='utf-8'))\n"
        "json.dump({'echo': d['x']}, open(sys.argv[2],'w',encoding='utf-8'))\n"
    )
    (tmp_path / "bad.py").write_text(
        "import sys\nprint('model download failed', file=sys.stderr)\nsys.exit(3)\n"
    )
    monkeypatch.setattr(local, "WORKERS", tmp_path)
    assert local.run_worker("ok.py", {"x": "ನಮಸ್ಕಾರ"}) == {"echo": "ನಮಸ್ಕಾರ"}
    with pytest.raises(ProviderError, match="model download failed"):
        local.run_worker("bad.py", {})
    with pytest.raises(ProviderError, match="not found"):
        local.run_worker("ok.py", {}, python=str(tmp_path / "nope.exe"))


def test_local_providers_send_expected_payloads(monkeypatch, tmp_path):
    sent = {}

    def fake_run(script, payload, **kw):
        sent[script] = (payload, kw)
        if script == "whisper_worker.py":
            return {"language": "en", "segments": [{"start": 0, "end": 1, "text": "Hi"}]}
        if script == "indictrans2_worker.py":
            return {"lines": {"0": "ನಮಸ್ಕಾರ"}, "model": "m"}
        return {"files": {"0": str(tmp_path / "raw_0000.wav")}}

    monkeypatch.setattr(local, "run_worker", fake_run)
    s = cfg(whisper_model="small", indictrans2_python="/py/it2", xtts_enabled=True, coqui_tos_agreed=True)

    segs, lang = local.LocalWhisper(s).transcribe(tmp_path / "a.flac")
    assert lang == "en" and segs[0].text == "Hi"

    out = local.LocalIndicTrans2(s).translate(
        [Segment(id=0, start=0, end=1, text="Open VideoLingua")], EN, KN, {"VideoLingua": "VL"}
    )
    payload, kw = sent["indictrans2_worker.py"]
    assert payload["source"] == "eng_Latn" and payload["target"] == "kan_Knda"
    assert payload["lines"]["0"] == "Open VL" and kw["python"] == "/py/it2"
    assert out == {0: "ನಮಸ್ಕಾರ"}

    ref = write_tone(tmp_path / "ref.wav", 1.0)
    files = local.XTTSVoice(s).synthesize({0: "Bonjour"}, FR, "female", tmp_path, reference=ref)
    assert sent["xtts_worker.py"][1]["env"] == {"COQUI_TOS_AGREED": "1"}
    assert files[0].name == "raw_0000.wav"
    with pytest.raises(ProviderError, match="reference"):
        local.XTTSVoice(s).synthesize({0: "x"}, FR, "female", tmp_path, reference=None)


def test_local_routing():
    local_cfg = cfg(translate_engine="local", xtts_enabled=True, coqui_tos_agreed=True)
    assert choose_translator(local_cfg, EN, KN).name == "local-indictrans2"
    with pytest.raises(ProviderError, match="GROQ_API_KEY"):
        choose_translator(local_cfg, EN, FR)
    assert choose_translator(cfg(translate_engine="local", groq_api_key="g"), EN, FR).name == "groq-llm"

    assert choose_voice(local_cfg, FR, "auto").name == "local-xtts-clone"
    assert choose_voice(local_cfg, KN, "auto").name == "edge-tts"  # XTTS has no Kannada
    with pytest.raises(ProviderError, match="does not support Kannada"):
        choose_voice(local_cfg, KN, "xtts")
    with pytest.raises(ProviderError, match="COQUI_TOS_AGREED"):
        choose_voice(cfg(xtts_enabled=True), DE, "xtts")


# ---- speaker reference -------------------------------------------------------------------
def test_reference_uses_longest_speech_in_order(tmp_path):
    segs = [
        Segment(id=i, start=s, end=e, text="x")
        for i, (s, e) in enumerate([(0, 0.5), (1, 6), (7, 9), (10, 18), (20, 21.5)])
    ]
    picked = pick_segments(segs)
    assert [p.id for p in picked] == [1, 3]  # 5 s + 8 s >= 12 s target; skips the 0.5 s blip
    src = write_tone(tmp_path / "src.wav", 22.0, rate=22050)
    out = build_reference(src, segs, tmp_path / "ref.wav")
    with wave.open(str(out)) as w:
        seconds = w.getnframes() / w.getframerate()
    assert 12.9 < seconds < 13.3  # 13 s of speech + one 0.15 s pause


def test_runner_builds_reference_for_cloning_voices(settings, sample_video):
    class CloneVoice:
        name = "fake-clone"
        needs_reference = True

        def synthesize(self, lines, target, gender, out_dir, reference=None):
            assert reference is not None and reference.exists()
            return {i: write_tone(out_dir / f"raw_{i:04d}.wav", 0.8) for i in lines}

    store = JobStore(settings.jobs_dir)
    job = store.create("s.mp4", JobOptions(target_language="fr", tts_provider="xtts"))
    (store.paths(job.id)["input"] / "source.mp4").write_bytes(sample_video.read_bytes())
    providers = Providers(FakeTranscriber, lambda s, t: FakeTranslator(), lambda t, p: CloneVoice(), None)
    done = Runner(store, settings, providers).run(job.id)
    assert done.status == "completed", done.error
    assert done.artifacts["Speaker reference (voice clone)"] == "speaker_reference.wav"
