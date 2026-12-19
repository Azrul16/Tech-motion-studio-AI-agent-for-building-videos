"""TechMotion Studio V2 - Backend API Entry Point"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
from datetime import datetime, timezone
import uvicorn

from .config import settings
from .db import get_db
from .api import health, projects, jobs, models, settings as settings_api


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    settings.PROJECTS_DIR.mkdir(parents=True, exist_ok=True)
    settings.OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    settings.TEMP_DIR.mkdir(parents=True, exist_ok=True)
    settings.LOGS_DIR.mkdir(parents=True, exist_ok=True)
    # A closed console may terminate workers before they can update their rows.
    # The launcher permits only one owner for this workspace.
    now = datetime.now(timezone.utc).isoformat()
    with get_db() as conn:
        conn.execute(
            "UPDATE jobs SET status='interrupted', error=?, completed_at=?, updated_at=? "
            "WHERE status IN ('pending', 'running', 'cancelling')",
            ('The previous V2 session ended before this job completed', now, now),
        )
        conn.commit()
    yield
    # Shutdown
    pass


app = FastAPI(
    title="TechMotion Studio V2 API",
    version="0.1.0",
    lifespan=lifespan,
)

# CORS - localhost only
app.add_middleware(
    CORSMiddleware,
    allow_origins=[f"http://127.0.0.1:{settings.PORT}", f"http://localhost:{settings.PORT}"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["*"],
)

# API Routes
app.include_router(health.router, prefix="/api/v1")
app.include_router(projects.router, prefix="/api/v1")
app.include_router(jobs.router, prefix="/api/v1")
app.include_router(models.router, prefix="/api/v1")
app.include_router(settings_api.router, prefix="/api/v1")

# Serve web UI
app.mount("/", StaticFiles(directory=settings.PROJECT_ROOT / "web", html=True), name="web")


if __name__ == "__main__":
    uvicorn.run(
        "backend.main:app",
        host=settings.HOST,
        port=settings.PORT,
        reload=False,
    )
