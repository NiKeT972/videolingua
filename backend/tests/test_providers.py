import base64
import json

import httpx
import pytest
import respx

from videolingua.config import Settings
from videolingua.languages import get_language
from videolingua.models import Segment
from videolingua.providers import ProviderError
from videolingua.providers.stt import GROQ_STT_URL, GroqTranscriber, parse_verbose_json
from videolingua.providers.translate import (
    GROQ_CHAT_URL,
    SARVAM_TRANSLATE_URL,
    GroqTranslator,
    SarvamTranslator,
    choose_translator,
    parse_llm_translations,
)
from videolingua.providers.tts import SARVAM_TTS_URL, EdgeVoice, SarvamVoice, choose_voice

EN, HI, KN, FR, PA = (get_language(c) for c in ("en", "hi", "kn", "fr", "pa"))


def cfg(**kw):
    return Settings(_env_file=None, **kw)


def test_parse_verbose_json_drops_silence_and_maps_language():
    segs, lang = parse_verbose_json(
        {
            "language": "english",
            "segments": [
                {"start": 0, "end": 1.2, "text": " Hi there ", "no_speech_prob": 0.01},
                {"start": 1.2, "end": 2, "text": " ", "no_speech_prob": 0.01},
                {"start": 2, "end": 3, "text": "noise", "no_speech_prob": 0.95},
            ],
        }
    )
    assert lang == "en" and [s.text for s in segs] == ["Hi there"]


def test_unknown_detected_language_needs_explicit_source():
    with pytest.raises(ProviderError, match="not supported"):
        parse_verbose_json({"language": "klingon", "segments": [{"start": 0, "end": 1, "text": "x"}]})


@respx.mock
def test_groq_transcriber_sends_model_and_language(tmp_path):
    audio = tmp_path / "a.flac"
    audio.write_bytes(b"fake")
    route = respx.post(GROQ_STT_URL).mock(
        return_value=httpx.Response(
            200, json={"language": "hi", "segments": [{"start": 0, "end": 1, "text": "नमस्ते"}]}
        )
    )
    segs, lang = GroqTranscriber("k", "whisper-large-v3-turbo").transcribe(audio, "hi")
    body = route.calls.last.request.content
    assert b"whisper-large-v3-turbo" in body and b"verbose_json" in body
    assert route.calls.last.request.headers["authorization"] == "Bearer k"
    assert lang == "hi" and segs[0].text == "नमस्ते"


@respx.mock
def test_sarvam_translate_request_shape():
    route = respx.post(SARVAM_TRANSLATE_URL).mock(
        return_value=httpx.Response(200, json={"translated_text": "ನಮಸ್ಕಾರ"})
    )
    out = SarvamTranslator("sk", "sarvam-translate:v1").translate(
        [Segment(id=7, start=0, end=1, text="Hello")], EN, KN, {}
    )
    sent = json.loads(route.calls.last.request.content)
    assert sent["source_language_code"] == "en-IN" and sent["target_language_code"] == "kn-IN"
    assert route.calls.last.request.headers["api-subscription-key"] == "sk"
    assert out == {7: "ನಮಸ್ಕಾರ"}


@respx.mock
def test_groq_translator_retries_missing_lines():
    replies = iter(
        [
            {"translations": [{"id": 0, "text": "Bonjour"}]},
            {"translations": [{"id": 1, "text": "Merci"}]},
        ]
    )
    respx.post(GROQ_CHAT_URL).mock(
        side_effect=lambda req: httpx.Response(
            200, json={"choices": [{"message": {"content": json.dumps(next(replies))}}]}
        )
    )
    segs = [Segment(id=0, start=0, end=1, text="Hello"), Segment(id=1, start=1, end=2, text="Thanks")]
    assert GroqTranslator("k", "m").translate(segs, EN, FR, {}) == {0: "Bonjour", 1: "Merci"}


def test_parse_llm_translations_rejects_bad_json():
    with pytest.raises(ProviderError):
        parse_llm_translations("not json")
    assert parse_llm_translations('{"translations": [{"id": "2", "text": " a "}, {"x": 1}]}') == {2: "a"}


def test_translation_routing():
    assert choose_translator(cfg(sarvam_api_key="s", groq_api_key="g"), EN, KN).name == "sarvam"
    assert choose_translator(cfg(sarvam_api_key="s", groq_api_key="g"), EN, FR).name == "groq-llm"
    assert choose_translator(cfg(groq_api_key="g"), EN, KN).name == "groq-llm"
    with pytest.raises(ProviderError):
        choose_translator(cfg(), EN, KN)


def test_voice_routing():
    assert choose_voice(cfg(), KN, "auto").name == "edge-tts"
    assert choose_voice(cfg(sarvam_api_key="s"), KN, "auto").name == "sarvam-bulbul"
    assert choose_voice(cfg(sarvam_api_key="s"), FR, "auto").name == "edge-tts"
    assert choose_voice(cfg(sarvam_api_key="s"), PA, "auto").name == "sarvam-bulbul"
    with pytest.raises(ProviderError):
        choose_voice(cfg(), PA, "auto")  # Punjabi needs Sarvam
    with pytest.raises(ProviderError):
        choose_voice(cfg(sarvam_api_key="s"), FR, "sarvam")
    assert EdgeVoice.voice_for(HI, "male") == "hi-IN-MadhurNeural"


@respx.mock
def test_sarvam_tts_decodes_audio(tmp_path):
    respx.post(SARVAM_TTS_URL).mock(
        return_value=httpx.Response(200, json={"audios": [base64.b64encode(b"RIFFdata").decode()]})
    )
    paths = SarvamVoice(cfg(sarvam_api_key="s")).synthesize({3: "ನಮಸ್ಕಾರ"}, KN, "male", tmp_path)
    assert paths[3].read_bytes() == b"RIFFdata"


@respx.mock
def test_http_retries_then_reports_error(monkeypatch):
    monkeypatch.setattr("time.sleep", lambda s: None)
    route = respx.post(SARVAM_TRANSLATE_URL).mock(return_value=httpx.Response(503, text="busy"))
    with pytest.raises(ProviderError, match="HTTP 503"):
        SarvamTranslator("k", "m")._one("hi", EN, KN)
    assert route.call_count == 3
