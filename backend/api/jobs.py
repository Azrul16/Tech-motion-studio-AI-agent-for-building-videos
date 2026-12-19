"""Job management endpoints"""
from fastapi import APIRouter, HTTPException, Query
from fastapi.responses import StreamingResponse
from typing import Optional
import json
import asyncio
from datetime import datetime

from ..jobs import job_manager, JobStatus, JobType
from ..config import settings

router = APIRouter()


@router.get("/jobs/{job_id}")
async def get_job(job_id: str):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job.to_dict()


@router.get("/jobs/{job_id}/events")
async def get_job_events(job_id: str):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    events = job_manager.get_events(job_id)
    return {"events": events}


@router.post("/jobs/{job_id}/cancel")
async def cancel_job(job_id: str):
    success = job_manager.cancel_job(job_id)
    if not success:
        raise HTTPException(status_code=400, detail="Cannot cancel job")
    return {"status": "cancelling", "job_id": job_id}


@router.post("/jobs/{job_id}/retry")
async def retry_job(job_id: str):
    previous = job_manager.get_job(job_id)
    if not previous or previous.status not in (JobStatus.FAILED, JobStatus.CANCELLED, JobStatus.INTERRUPTED, JobStatus.NEEDS_REVIEW):
        raise HTTPException(status_code=400, detail="Cannot retry job")
    from .projects import generate_videos
    from pathlib import Path
    config = settings.PROJECTS_DIR / previous.project_id / 'input/generation_settings.json'
    options = json.loads(config.read_text(encoding='utf-8')) if config.exists() else None
    return await generate_videos(previous.project_id, options)


@router.get("/projects/{project_id}/jobs")
async def get_project_jobs(project_id: str):
    jobs = job_manager.get_jobs_for_project(project_id)
    return {"jobs": [job.to_dict() for job in jobs]}


# SSE endpoint for real-time job updates
@router.get("/jobs/{job_id}/stream")
async def stream_job_events(job_id: str):
    job = job_manager.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")

    async def event_generator():
        last_event_id = 0
        while True:
            events = job_manager.get_events(job_id)
            new_events = events[last_event_id:]

            for event in new_events:
                yield f"data: {json.dumps(event)}\n\n"

            last_event_id = len(events)

            # Check if job is complete
            current_job = job_manager.get_job(job_id)
            if current_job and current_job.status in (
                JobStatus.COMPLETED,
                JobStatus.FAILED,
                JobStatus.CANCELLED,
                JobStatus.NEEDS_REVIEW,
            ):
                yield f"data: {json.dumps({'type': 'complete', 'status': current_job.status.value})}\n\n"
                break

            await asyncio.sleep(0.5)

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
