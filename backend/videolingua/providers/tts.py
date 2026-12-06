"""Text-to-speech: free Microsoft Edge neural voices, or Sarvam Bulbul for Indian languages.

Neither provider clones the original speaker's voice; they produce a natural voice of
the selected gender in the target language.
"""

import asyncio
import base64
from pathlib import Path

from videolingua.config import Settings
from videolingua.languages import Language
from videolingua.providers import ProviderError
from videolingua.providers.http import request

SARVAM_TTS_URL = "https://api.sarvam.ai/text-to-speech"


class EdgeVoice:
    name = "edge-tts"

    def __init__(self, concurrency: int = 4):
        self.concurrency = concurrency

    @staticmethod
    def voice_for(target: Language, gender: str) -> str:
        voice = target.edge_female if gender == "female" else target.edge_male
        if not voice:
            raise ProviderError(f"No Edge voice for {target.name}; use Sarvam TTS instead.")
        return voice

    def synthesize(
        self, lines: dict[int, str], target: Language, gender: str, out_dir: Path
    ) -> dict[int, Path]:
        import edge_tts

        voice = self.voice_for(target, gender)

        async def run_all() -> dict[int, Path]:
            sem = asyncio.Semaphore(self.concurrency)

            async def one(seg_id: int, text: str) -> tuple[int, Path]:
                path = out_dir / f"raw_{seg_id:04d}.mp3"
                async with sem:
                    for attempt in range(3):
                        try:
                            await edge_tts.Communicate(text, voice).save(str(path))
                            return seg_id, path
                        except Exception as exc:  # network hiccups are common
                            if attempt == 2:
                                raise ProviderError(f"Edge TTS failed: {exc}") from exc
                            await asyncio.sleep(1.5 * (attempt + 1))
                raise AssertionError("unreachable")

            pairs = await asyncio.gather(*(one(i, t) for i, t in lines.items()))
            return dict(pairs)

        return asyncio.run(run_all())


class SarvamVoice:
    name = "sarvam-bulbul"

    def __init__(self, settings: Settings):
        if not settings.sarvam_api_key:
            raise ProviderError("SARVAM_API_KEY is not set.")
        self.settings = settings

    def _one(self, text: str, target: Language, speaker: str) -> bytes:
        resp = request(
            "POST",
            SARVAM_TTS_URL,
            service="Sarvam TTS",
            headers={"api-subscription-key": self.settings.sarvam_api_key},
            json={
                "text": text,
                "target_language_code": target.sarvam_code,
                "speaker": speaker,
                "model": self.settings.sarvam_tts_model,
                "speech_sample_rate": 24000,
            },
        )
        audios = resp.json().get("audios") or []
        if not audios:
            raise ProviderError("Sarvam TTS returned no audio.")
        return base64.b64decode(audios[0])

    def synthesize(
        self, lines: dict[int, str], target: Language, gender: str, out_dir: Path
    ) -> dict[int, Path]:
        from concurrent.futures import ThreadPoolExecutor

        speaker = (
            self.settings.sarvam_speaker_female if gender == "female" else self.settings.sarvam_speaker_male
        )

        def one(item: tuple[int, str]) -> tuple[int, Path]:
            seg_id, text = item
            path = out_dir / f"raw_{seg_id:04d}.wav"
            path.write_bytes(self._one(text, target, speaker))
            return seg_id, path

        with ThreadPoolExecutor(max_workers=4) as pool:
            return dict(pool.map(one, lines.items()))


def choose_voice(settings: Settings, target: Language, preference: str):
    if preference == "xtts" or (preference == "auto" and settings.xtts_enabled and target.xtts):
        if not target.xtts:
            raise ProviderError(f"XTTS voice cloning does not support {target.name}.")
        from videolingua.providers.local import XTTSVoice

        return XTTSVoice(settings)
    if preference == "sarvam":
        if not target.sarvam_code:
            raise ProviderError(f"Sarvam TTS does not support {target.name}.")
        return SarvamVoice(settings)
    if preference == "edge":
        EdgeVoice.voice_for(target, "female")
        return EdgeVoice()
    # auto: Sarvam for Indian languages when a key is present, else Edge, else Sarvam-only languages
    if target.indic and settings.sarvam_api_key:
        return SarvamVoice(settings)
    if target.edge_female:
        return EdgeVoice()
    if target.sarvam_code:
        return SarvamVoice(settings)
    raise ProviderError(f"No voice provider available for {target.name}.")
