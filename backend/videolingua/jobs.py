"""File-backed job store: one folder per job with a job.json state file."""

import json
import re
import threading
import time
import uuid
from pathlib import Path

from videolingua.models import STAGES, Job, JobOptions, StageState

JOB_ID_RE = re.compile(r"^[0-9a-f]{32}$")


class JobNotFound(KeyError):
    pass


class JobStore:
    def __init__(self, root: Path):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def job_dir(self, job_id: str) -> Path:
        if not JOB_ID_RE.match(job_id):
            raise JobNotFound(job_id)
        return self.root / job_id

    def paths(self, job_id: str) -> dict[str, Path]:
        base = self.job_dir(job_id)
        return {name: base / name for name in ("input", "work", "results")}

    def create(self, filename: str, options: JobOptions) -> Job:
        now = time.time()
        job = Job(
            id=uuid.uuid4().hex,
            created_at=now,
            updated_at=now,
            filename=filename,
            options=options,
            stages=[StageState(key=k, label=label) for k, label in STAGES],
        )
        for p in self.paths(job.id).values():
            p.mkdir(parents=True, exist_ok=True)
        self.save(job)
        return job

    def save(self, job: Job) -> None:
        job.updated_at = time.time()
        target = self.job_dir(job.id) / "job.json"
        tmp = target.with_suffix(".tmp")
        with self._lock:
            tmp.write_text(job.model_dump_json(indent=2), encoding="utf-8")
            tmp.replace(target)

    def get(self, job_id: str) -> Job:
        path = self.job_dir(job_id) / "job.json"
        if not path.exists():
            raise JobNotFound(job_id)
        with self._lock:
            return Job.model_validate(json.loads(path.read_text(encoding="utf-8")))

    def list(self, limit: int = 20) -> list[Job]:
        jobs = []
        for path in self.root.glob("*/job.json"):
            try:
                jobs.append(Job.model_validate_json(path.read_text(encoding="utf-8")))
            except ValueError:
                continue
        jobs.sort(key=lambda j: j.created_at, reverse=True)
        return jobs[:limit]

    def result_file(self, job_id: str, name: str) -> Path:
        """Only files the job registered as artifacts can be served."""
        job = self.get(job_id)
        if name not in job.artifacts.values():
            raise JobNotFound(name)
        path = self.paths(job_id)["results"] / name
        if not path.is_file():
            raise JobNotFound(name)
        return path
