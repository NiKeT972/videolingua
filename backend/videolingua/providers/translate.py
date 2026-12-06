"""Segment translation: Sarvam for Indian-language pairs, a Groq-hosted LLM otherwise.

Routing is explicit. The chosen provider is recorded on the job, and if it fails the
job fails with that provider's error instead of silently switching to another one.
"""

import json
from concurrent.futures import ThreadPoolExecutor

from videolingua.config import Settings
from videolingua.languages import Language
from videolingua.models import Segment
from videolingua.providers import ProviderError
from videolingua.providers.http import request

SARVAM_TRANSLATE_URL = "https://api.sarvam.ai/translate"
GROQ_CHAT_URL = "https://api.groq.com/openai/v1/chat/completions"
BATCH_SIZE = 30
CONTEXT_LINES = 3


class SarvamTranslator:
    name = "sarvam"

    def __init__(self, api_key: str, model: str):
        self.api_key = api_key
        self.model = model

    def _one(self, text: str, source: Language, target: Language) -> str:
        resp = request(
            "POST",
            SARVAM_TRANSLATE_URL,
            service="Sarvam translate",
            headers={"api-subscription-key": self.api_key},
            json={
                "input": text,
                "source_language_code": source.sarvam_code,
                "target_language_code": target.sarvam_code,
                "model": self.model,
                "numerals_format": "international",
            },
        )
        return (resp.json().get("translated_text") or "").strip()

    def translate(
        self, segments: list[Segment], source: Language, target: Language, glossary: dict[str, str]
    ) -> dict[int, str]:
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = pool.map(lambda s: (s.id, self._one(s.text, source, target)), segments)
            return dict(results)


class GroqTranslator:
    name = "groq-llm"

    def __init__(self, api_key: str, model: str):
        self.api_key = api_key
        self.model = model

    def _prompt(self, source: Language, target: Language, glossary: dict[str, str]) -> str:
        rules = [
            f"Translate spoken {source.name} subtitles into natural spoken {target.name}.",
            "This text will be dubbed, so keep each line about as long to say as the original.",
            f"Write {target.name} in {target.script} script. Keep numbers as digits.",
            "Keep names, brands and product names unchanged unless the glossary says otherwise.",
            "Translate every line separately; never merge or split lines.",
            'Return JSON: {"translations": [{"id": <id>, "text": "<translation>"}]}.',
        ]
        if glossary:
            pairs = "; ".join(f'"{k}" -> "{v}"' for k, v in glossary.items())
            rules.append(f"Glossary (must use): {pairs}.")
        return "\n".join(rules)

    def _batch(self, batch: list[Segment], context: list[Segment], system: str) -> dict[int, str]:
        user = {
            "context_before": [s.text for s in context],
            "lines": [{"id": s.id, "text": s.text} for s in batch],
        }
        resp = request(
            "POST",
            GROQ_CHAT_URL,
            service="Groq translation",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={
                "model": self.model,
                "temperature": 0.2,
                "reasoning_effort": "low",
                "response_format": {"type": "json_object"},
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": json.dumps(user, ensure_ascii=False)},
                ],
            },
        )
        return parse_llm_translations(resp.json()["choices"][0]["message"]["content"])

    def translate(
        self, segments: list[Segment], source: Language, target: Language, glossary: dict[str, str]
    ) -> dict[int, str]:
        system = self._prompt(source, target, glossary)
        out: dict[int, str] = {}
        for i in range(0, len(segments), BATCH_SIZE):
            batch = segments[i : i + BATCH_SIZE]
            context = segments[max(0, i - CONTEXT_LINES) : i]
            got = self._batch(batch, context, system)
            missing = [s for s in batch if not got.get(s.id)]
            if missing:  # one targeted retry for lines the model skipped
                got.update(self._batch(missing, context, system))
            out.update(got)
        return out


def parse_llm_translations(content: str) -> dict[int, str]:
    try:
        data = json.loads(content)
    except json.JSONDecodeError as exc:
        raise ProviderError(f"Translation model returned invalid JSON: {exc}") from exc
    items = data.get("translations") if isinstance(data, dict) else None
    if not isinstance(items, list):
        raise ProviderError("Translation model response has no 'translations' list.")
    result: dict[int, str] = {}
    for item in items:
        try:
            result[int(item["id"])] = str(item["text"]).strip()
        except (KeyError, TypeError, ValueError):
            continue
    return result


def choose_translator(settings: Settings, source: Language, target: Language):
    if settings.translate_engine == "local":
        if source.flores and target.flores:
            from videolingua.providers.local import LocalIndicTrans2

            return LocalIndicTrans2(settings)
        if settings.groq_api_key:  # IndicTrans2 only covers Indian languages + English
            return GroqTranslator(settings.groq_api_key, settings.groq_llm_model)
        raise ProviderError(
            f"Local translation covers Indian languages and English only; {source.name} -> "
            f"{target.name} needs GROQ_API_KEY."
        )
    if source.sarvam_code and target.sarvam_code and settings.sarvam_api_key:
        return SarvamTranslator(settings.sarvam_api_key, settings.sarvam_translate_model)
    if settings.groq_api_key:
        return GroqTranslator(settings.groq_api_key, settings.groq_llm_model)
    raise ProviderError("No translation provider configured (set GROQ_API_KEY or SARVAM_API_KEY).")
