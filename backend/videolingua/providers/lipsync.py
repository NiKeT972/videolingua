"""Optional lip-sync through a hosted model on fal.ai (Sync Lipsync 2.0 by default).

Lip-sync needs a GPU, so it runs remotely. It costs money per minute of video, which is
why it is off unless the user turns it on and FAL_KEY is set.
"""

from pathlib import Path

import httpx

from videolingua.providers import ProviderError


class FalLipsync:
    name = "fal-sync-lipsync"

    def __init__(self, api_key: str, model: str):
        if not api_key:
            raise ProviderError("Lip-sync needs FAL_KEY in the backend .env file.")
        try:
            import fal_client
        except ImportError as exc:
            raise ProviderError("Install lip-sync support: pip install -e .[lipsync]") from exc
        self.client = fal_client.SyncClient(key=api_key, default_timeout=900)
        self.model = model

    def run(self, video: Path, audio: Path, out: Path) -> Path:
        try:
            video_url = self.client.upload_file(video)
            audio_url = self.client.upload_file(audio)
            result = self.client.subscribe(
                self.model,
                arguments={"video_url": video_url, "audio_url": audio_url, "sync_mode": "cut_off"},
                client_timeout=900,
            )
        except Exception as exc:
            raise ProviderError(f"Lip-sync request failed: {exc}") from exc
        url = (result or {}).get("video", {}).get("url")
        if not url:
            raise ProviderError("Lip-sync finished without a video URL.")
        with httpx.stream("GET", url, timeout=300, follow_redirects=True) as resp:
            resp.raise_for_status()
            with out.open("wb") as fh:
                for chunk in resp.iter_bytes():
                    fh.write(chunk)
        return out
