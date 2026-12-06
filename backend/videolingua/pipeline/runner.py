"""Runs one dubbing job stage by stage, saving progress after every step."""

import json
import logging
import time
import wave
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from videolingua import media
from videolingua.config import Settings
from videolingua.jobs import JobStore
from videolingua.languages import get_language
from videolingua.media import MediaError
from videolingua.models import Job
from videolingua.pipeline import qa as qa_module
from videolingua.pipeline import subtitles, timing
from videolingua.pipeline.assemble import build_track
from videolingua.pipeline.reference import build_reference
from videolingua.providers import ProviderError
from videolingua.providers.lipsync import FalLipsync
from videolingua.providers.stt import GroqTranscriber
from videolingua.providers.translate import choose_translator
from videolingua.providers.tts import choose_voice

log = logging.getLogger(__name__)
SAMPLE_RATE = 24000


class PipelineError(RuntimeError):
    pass


@dataclass
class Providers:
    """Factories, so tests can swap in fakes without touching the network."""

    transcriber: object
    translator_for: object  # (source, target) -> translator
    voice_for: object  # (target, preference) -> voice
    lipsync: object | None  # () -> lipsync provider


def default_providers(settings: Settings) -> Providers:
    def transcriber():
        if settings.stt_engine == "local":
            from videolingua.providers.local import LocalWhisper

            return LocalWhisper(settings)
        return GroqTranscriber(settings.groq_api_key, settings.groq_stt_model)

    return Providers(
        transcriber=transcriber,
        translator_for=lambda s, t: choose_translator(settings, s, t),
        voice_for=lambda t, pref: choose_voice(settings, t, pref),
        lipsync=lambda: FalLipsync(settings.fal_key, settings.fal_lipsync_model),
    )


class Runner:
    def __init__(self, store: JobStore, settings: Settings, providers: Providers | None = None):
        self.store = store
        self.settings = settings
        self.providers = providers or default_providers(settings)

    # ---- bookkeeping -------------------------------------------------------------
    @contextmanager
    def stage(self, job: Job, key: str, detail: str = "") -> Iterator[None]:
        st = next(s for s in job.stages if s.key == key)
        st.status, st.detail = "running", detail
        self.store.save(job)
        t0 = time.perf_counter()
        try:
            yield
        except Exception:
            st.status = "failed"
            st.seconds = round(time.perf_counter() - t0, 2)
            raise
        st.status = "done"
        st.seconds = round(time.perf_counter() - t0, 2)
        finished = sum(1 for s in job.stages if s.status in ("done", "skipped"))
        job.progress = round(finished / len(job.stages), 3)
        self.store.save(job)

    def skip(self, job: Job, key: str, detail: str) -> None:
        st = next(s for s in job.stages if s.key == key)
        st.status, st.detail = "skipped", detail
        finished = sum(1 for s in job.stages if s.status in ("done", "skipped"))
        job.progress = round(finished / len(job.stages), 3)
        self.store.save(job)

    # ---- main entry --------------------------------------------------------------
    def run(self, job_id: str) -> Job:
        job = self.store.get(job_id)
        job.status = "running"
        self.store.save(job)
        try:
            self._run(job)
            job.status, job.progress = "completed", 1.0
        except (ProviderError, MediaError, PipelineError, ValueError) as exc:
            job.status, job.error = "failed", str(exc)
        except Exception as exc:  # keep the API alive and record what happened
            log.exception("Job %s crashed", job.id)
            job.status, job.error = "failed", f"Unexpected error: {exc}"
        self.store.save(job)
        return job

    def _run(self, job: Job) -> None:
        paths = self.store.paths(job.id)
        work, results = paths["work"], paths["results"]
        video = next(paths["input"].iterdir())
        opts = job.options
        target = get_language(opts.target_language)

        # 1. Extract audio
        with self.stage(job, "extract"):
            job.duration_seconds = round(media.duration(video), 2)
            if job.duration_seconds > self.settings.max_video_seconds:
                raise PipelineError(
                    f"Video is {job.duration_seconds:.0f}s; the limit is {self.settings.max_video_seconds}s."
                )
            if not media.has_stream(video, "audio"):
                raise PipelineError("The video has no audio track to translate.")
            speech = media.extract_speech_audio(video, work / "speech.flac")

        # 2. Transcribe
        with self.stage(job, "transcribe"):
            stt = self.providers.transcriber()
            hint = None if opts.source_language == "auto" else opts.source_language
            segments, detected = stt.transcribe(speech, hint)
            if not segments:
                raise PipelineError("No speech was found in the video.")
            job.detected_language = detected
            job.providers["transcribe"] = stt.name
            job.segments = segments
        source = get_language(job.detected_language)
        if source.code == target.code:
            raise PipelineError(f"The video is already in {target.name}.")

        # 3. Translate
        with self.stage(job, "translate", f"{source.name} -> {target.name}"):
            translator = self.providers.translator_for(source, target)
            job.providers["translate"] = translator.name
            translated = translator.translate(job.segments, source, target, opts.glossary)
            for seg in job.segments:
                seg.translation = translated.get(seg.id, "")

        # 4. QA
        with self.stage(job, "qa"):
            job.qa = qa_module.run_qa(job.segments, source, target, opts.glossary)
            self._write_json(results / "qa_report.json", job.qa.model_dump())
            self._write_json(results / "transcript.json", [s.model_dump() for s in job.segments])
            job.artifacts["QA report"] = "qa_report.json"
            job.artifacts["Transcript + translation"] = "transcript.json"

        # 5. Voice
        tts_dir = work / "tts"
        tts_dir.mkdir(exist_ok=True)
        lines = {s.id: s.translation for s in job.segments if s.translation.strip()}
        if not lines:
            raise PipelineError("Nothing to voice: every translated line is empty.")
        with self.stage(job, "voice"):
            voice = self.providers.voice_for(target, opts.tts_provider)
            job.providers["voice"] = voice.name
            reference = None
            if getattr(voice, "needs_reference", False):
                reference = build_reference(
                    media.extract_wav(video, work / "source_22k.wav"),
                    job.segments,
                    results / "speaker_reference.wav",
                )
                job.artifacts["Speaker reference (voice clone)"] = reference.name
            raw = voice.synthesize(lines, target, opts.voice_gender, tts_dir, reference=reference)
            clean = {
                i: media.normalize_clip(p, tts_dir / f"clip_{i:04d}.wav", SAMPLE_RATE) for i, p in raw.items()
            }
            durations = {i: _wav_seconds(p) for i, p in clean.items()}

        # 6. Fit timing and assemble the dub track
        with self.stage(job, "assemble"):
            placements = timing.plan(job.segments, durations, job.duration_seconds, self.settings.max_speedup)
            fitted: dict[int, Path] = {}
            for p in placements:
                if p.tempo > 1.001:
                    fitted[p.segment_id] = media.normalize_clip(
                        raw[p.segment_id], tts_dir / f"fit_{p.segment_id:04d}.wav", SAMPLE_RATE, tempo=p.tempo
                    )
                else:
                    fitted[p.segment_id] = clean[p.segment_id]
            build_track(placements, fitted, job.duration_seconds, results / "dub_audio.wav", SAMPLE_RATE)
            job.artifacts["Dubbed audio"] = "dub_audio.wav"
            job.timing = timing.summarize(placements, job.duration_seconds)
            job.placements = [vars(p) for p in placements]

            if opts.subtitles:
                by_id = {s.id: s for s in job.segments}
                src_cues = [(s.start, s.end, s.text) for s in job.segments]
                tgt_cues = [
                    (p.start, p.start + p.duration, by_id[p.segment_id].translation) for p in placements
                ]
                subtitles.write_pair(src_cues, results / f"subtitles_{source.code}")
                subtitles.write_pair(tgt_cues, results / f"subtitles_{target.code}")
                for code in (source.code, target.code):
                    job.artifacts[f"Subtitles {code} (SRT)"] = f"subtitles_{code}.srt"
                    job.artifacts[f"Subtitles {code} (VTT)"] = f"subtitles_{code}.vtt"

        # 7. Mux
        with self.stage(job, "mux"):
            out = results / f"dubbed_{target.code}.mp4"
            media.mux(
                video,
                results / "dub_audio.wav",
                out,
                original_volume=opts.original_audio_volume,
                subtitles=results / f"subtitles_{target.code}.srt" if opts.subtitles else None,
                subtitle_language=target.code,
            )
            job.artifacts["Dubbed video"] = out.name

        # 8. Lip-sync (optional, remote)
        if not opts.lipsync:
            self.skip(job, "lipsync", "Off")
            return
        with self.stage(job, "lipsync"):
            provider = self.providers.lipsync()
            job.providers["lipsync"] = provider.name
            ls_out = results / f"dubbed_{target.code}_lipsync.mp4"
            provider.run(out, results / "dub_audio.wav", ls_out)
            job.artifacts["Lip-synced video"] = ls_out.name

    @staticmethod
    def _write_json(path: Path, data) -> None:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _wav_seconds(path: Path) -> float:
    with wave.open(str(path), "rb") as w:
        return w.getnframes() / float(w.getframerate())
