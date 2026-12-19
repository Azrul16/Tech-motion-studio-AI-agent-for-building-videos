"""Job management and background worker for TechMotion Studio V2"""
import uuid
import json
import threading
import time
from datetime import datetime
from dataclasses import dataclass, asdict
from typing import Optional, Callable
from enum import Enum
from pathlib import Path
import subprocess
import sys

from .db import get_db, execute_query, fetch_one, fetch_all
from .config import settings


class JobStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    CANCELLING = "cancelling"
    CANCELLED = "cancelled"
    FAILED = "failed"
    INTERRUPTED = "interrupted"
    NEEDS_REVIEW = "needs_review"
    COMPLETED = "completed"


class JobType(str, Enum):
    GENERATE = "generate"
    PREVIEW = "preview"
    DOWNLOAD_MODEL = "download_model"
    ASR = "asr"
    RENDER = "render"


@dataclass
class Job:
    id: str
    project_id: str
    type: JobType
    status: JobStatus
    progress: float = 0.0
    current_stage: str = ""
    current_frame: int = 0
    total_frames: int = 0
    error: Optional[str] = None
    created_at: str = ""
    updated_at: str = ""
    started_at: Optional[str] = None
    completed_at: Optional[str] = None

    def to_dict(self):
        return asdict(self)


class JobManager:
    def __init__(self):
        self._lock = threading.Lock()
        self._workers: dict[str, threading.Thread] = {}
        self._cancel_flags: dict[str, bool] = {}

    def create_job(self, project_id: str, job_type: JobType) -> Job:
        job_id = str(uuid.uuid4())[:12]
        now = datetime.utcnow().isoformat()

        job = Job(
            id=job_id,
            project_id=project_id,
            type=job_type,
            status=JobStatus.PENDING,
            created_at=now,
            updated_at=now,
        )

        execute_query(
            """INSERT INTO jobs (id, project_id, type, status, progress, current_stage,
               current_frame, total_frames, error, created_at, updated_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                job.id,
                job.project_id,
                job.type.value,
                job.status.value,
                job.progress,
                job.current_stage,
                job.current_frame,
                job.total_frames,
                job.error,
                job.created_at,
                job.updated_at,
            ),
        )

        self._log_event(job_id, "created", f"Job {job_type.value} created")
        return job

    def start_job(self, job_id: str, worker_fn: Callable[[Job, Callable[[float, str], None]], None]):
        """Start a job in a background thread"""
        with self._lock:
            if job_id in self._workers:
                return False

            job = self.get_job(job_id)
            if not job or job.status != JobStatus.PENDING:
                return False

            self._cancel_flags[job_id] = False

            def run_job():
                self._run_job(job_id, worker_fn)

            thread = threading.Thread(target=run_job, daemon=True)
            self._workers[job_id] = thread
            thread.start()
            return True

    def _run_job(self, job_id: str, worker_fn: Callable):
        job = self.get_job(job_id)
        if not job:
            return

        self._update_job(job_id, status=JobStatus.RUNNING, started_at=datetime.utcnow().isoformat())
        self._log_event(job_id, "started", f"Job started")

        def progress_callback(progress: float, stage: str):
            if self._cancel_flags.get(job_id, False):
                raise InterruptedError("Job cancelled")
            self._update_job(job_id, progress=progress, current_stage=stage)
            self._log_event(job_id, stage, stage, {"progress": progress})

        try:
            result = worker_fn(job, progress_callback)

            if self._cancel_flags.get(job_id, False):
                self._update_job(job_id, status=JobStatus.CANCELLED, completed_at=datetime.utcnow().isoformat())
                self._log_event(job_id, "cancelled", "Job cancelled")
            elif isinstance(result, dict) and result.get('status') == 'needs_review':
                self._update_job(job_id, status=JobStatus.NEEDS_REVIEW, progress=1.0, completed_at=datetime.utcnow().isoformat())
                self._log_event(job_id, 'needs_review', 'Export validated. Review the video and factual claims.')
            else:
                self._update_job(job_id, status=JobStatus.COMPLETED, progress=1.0, completed_at=datetime.utcnow().isoformat())
                self._log_event(job_id, "completed", "Job completed successfully")

        except InterruptedError:
            self._update_job(job_id, status=JobStatus.CANCELLED, completed_at=datetime.utcnow().isoformat())
            self._log_event(job_id, "cancelled", "Job cancelled")
        except Exception as e:
            self._update_job(job_id, status=JobStatus.FAILED, error=str(e), completed_at=datetime.utcnow().isoformat())
            self._log_event(job_id, "failed", f"Job failed: {e}")
        finally:
            with self._lock:
                self._workers.pop(job_id, None)
                self._cancel_flags.pop(job_id, None)

    def cancel_job(self, job_id: str) -> bool:
        with self._lock:
            if job_id not in self._workers:
                job = self.get_job(job_id)
                if job and job.status in (JobStatus.PENDING, JobStatus.RUNNING):
                    self._update_job(job_id, status=JobStatus.CANCELLED, completed_at=datetime.utcnow().isoformat())
                    self._log_event(job_id, "cancelled", "Job cancelled before start")
                    return True
                return False

            self._cancel_flags[job_id] = True
            self._update_job(job_id, status=JobStatus.CANCELLING)
            self._log_event(job_id, "cancelling", "Cancellation requested")
            return True

    def retry_job(self, job_id: str) -> Optional[Job]:
        job = self.get_job(job_id)
        if not job:
            return None

        if job.status not in (JobStatus.FAILED, JobStatus.CANCELLED, JobStatus.INTERRUPTED, JobStatus.NEEDS_REVIEW):
            return None

        new_job = self.create_job(job.project_id, job.type)
        return new_job

    def get_job(self, job_id: str) -> Optional[Job]:
        row = fetch_one("SELECT * FROM jobs WHERE id = ?", (job_id,))
        if not row:
            return None
        return Job(
            id=row["id"],
            project_id=row["project_id"],
            type=JobType(row["type"]),
            status=JobStatus(row["status"]),
            progress=row["progress"],
            current_stage=row["current_stage"],
            current_frame=row["current_frame"],
            total_frames=row["total_frames"],
            error=row["error"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            started_at=row["started_at"],
            completed_at=row["completed_at"],
        )

    def get_jobs_for_project(self, project_id: str) -> list[Job]:
        rows = fetch_all("SELECT * FROM jobs WHERE project_id = ? ORDER BY created_at DESC", (project_id,))
        return [
            Job(
                id=row["id"],
                project_id=row["project_id"],
                type=JobType(row["type"]),
                status=JobStatus(row["status"]),
                progress=row["progress"],
                current_stage=row["current_stage"],
                current_frame=row["current_frame"],
                total_frames=row["total_frames"],
                error=row["error"],
                created_at=row["created_at"],
                updated_at=row["updated_at"],
                started_at=row["started_at"],
                completed_at=row["completed_at"],
            )
            for row in rows
        ]

    def _update_job(self, job_id: str, **kwargs):
        job = self.get_job(job_id)
        if not job:
            return

        allowed = {"status", "progress", "current_stage", "current_frame", "total_frames", "error", "started_at", "completed_at"}
        updates = {k: v for k, v in kwargs.items() if k in allowed}

        if not updates:
            return

        updates["updated_at"] = datetime.utcnow().isoformat()

        set_clause = ", ".join(f"{k} = ?" for k in updates)
        values = list(updates.values()) + [job_id]

        execute_query(f"UPDATE jobs SET {set_clause} WHERE id = ?", tuple(values))

    def _log_event(self, job_id: str, stage: str, message: str, data: dict = None):
        execute_query(
            "INSERT INTO job_events (job_id, timestamp, stage, message, data) VALUES (?, ?, ?, ?, ?)",
            (job_id, datetime.utcnow().isoformat(), stage, message, json.dumps(data) if data else None),
        )

    def get_events(self, job_id: str) -> list[dict]:
        rows = fetch_all(
            "SELECT * FROM job_events WHERE job_id = ? ORDER BY timestamp",
            (job_id,),
        )
        return [dict(row) for row in rows]


# Global job manager instance
job_manager = JobManager()


async def create_generation_job(project_id: str) -> Job:
    """Create a full video generation job"""
    return job_manager.create_job(project_id, JobType.GENERATE)
