"""End-to-end with real FFmpeg and fake providers."""

import io
import time

from fastapi.testclient import TestClient

from videolingua import media
from videolingua.api import create_app
from videolingua.jobs import JobStore
from videolingua.models import JobOptions
from videolingua.pipeline.runner import Runner


def make_job(settings, sample_video, **opts):
    store = JobStore(settings.jobs_dir)
    job = store.create("sample.mp4", JobOptions(target_language="fr", **opts))
    (store.paths(job.id)["input"] / "source.mp4").write_bytes(sample_video.read_bytes())
    return store, job


def test_full_pipeline(settings, sample_video, fake_providers):
    store, job = make_job(settings, sample_video, lipsync=True)
    done = Runner(store, settings, fake_providers).run(job.id)

    assert done.status == "completed", done.error
    assert done.detected_language == "en"
    assert [s.status for s in done.stages] == ["done"] * 8
    assert done.providers == {
        "transcribe": "fake-stt",
        "translate": "fake-translate",
        "voice": "fake-voice",
        "lipsync": "fake-lipsync",
    }

    # QA caught the empty third line; numbers survived.
    assert done.qa.counts["error"] == 1 and not done.qa.passed
    # The 2.3 s clip had to be sped up to fit its slot.
    assert len(done.placements) == 2 and {"start", "tempo"} <= done.placements[0].keys()
    assert done.timing["sped_up"] >= 1 and done.timing["max_tempo"] <= settings.max_speedup

    results = store.paths(job.id)["results"]
    out = results / done.artifacts["Dubbed video"]
    streams = {s["codec_type"] for s in media.probe(out)["streams"]}
    assert streams == {"video", "audio", "subtitle"}
    assert abs(media.duration(out) - 6.0) < 0.3
    assert "Bienvenue" in (results / "subtitles_fr.srt").read_text(encoding="utf-8")
    assert (results / done.artifacts["Lip-synced video"]).exists()


def test_pipeline_fails_cleanly_when_already_in_target(settings, sample_video, fake_providers):
    store = JobStore(settings.jobs_dir)
    job = store.create("s.mp4", JobOptions(target_language="en"))
    (store.paths(job.id)["input"] / "source.mp4").write_bytes(sample_video.read_bytes())
    done = Runner(store, settings, fake_providers).run(job.id)
    assert done.status == "failed" and "already in English" in done.error


def test_api_flow(settings, sample_video, fake_providers):
    client = TestClient(create_app(settings, fake_providers))
    assert client.get("/api/health").json()["ffmpeg"] is True
    langs = {lang["code"]: lang for lang in client.get("/api/languages").json()}
    assert langs["kn"]["available_as_target"] and not langs["pa"]["available_as_target"]

    bad = client.post(
        "/api/jobs",
        data={"target_language": "fr"},
        files={"video": ("x.txt", io.BytesIO(b"x"), "text/plain")},
    )
    assert bad.status_code == 400

    resp = client.post(
        "/api/jobs",
        data={"target_language": "fr", "glossary": "demo = démo"},
        files={"video": ("my clip.mp4", sample_video.read_bytes(), "video/mp4")},
    )
    assert resp.status_code == 201, resp.text
    job_id = resp.json()["id"]
    assert resp.json()["options"]["glossary"] == {"demo": "démo"}

    for _ in range(120):
        job = client.get(f"/api/jobs/{job_id}").json()
        if job["status"] in ("completed", "failed"):
            break
        time.sleep(0.25)
    assert job["status"] == "completed", job["error"]
    assert job["stages"][-1]["status"] == "skipped"  # lip-sync off by default

    video = client.get(f"/api/jobs/{job_id}/files/{job['artifacts']['Dubbed video']}")
    assert video.status_code == 200 and len(video.content) > 1000
    assert client.get(f"/api/jobs/{job_id}/files/job.json").status_code == 404
    assert client.get(f"/api/jobs/{job_id}/files/..%2Fjob.json").status_code == 404
    assert client.get("/api/jobs/not-a-job").status_code == 404
    assert client.get("/api/jobs").json()[0]["id"] == job_id
