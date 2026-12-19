"""Database module for TechMotion Studio V2"""
import sqlite3
from pathlib import Path
from contextlib import contextmanager
from .config import settings

DB_PATH = settings.DATA_DIR / "techmotion.db"


def get_db_path() -> Path:
    return DB_PATH


def init_db():
    """Initialize the database schema"""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        conn.row_factory = sqlite3.Row
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS projects (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'created',
                project_dir TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                type TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                progress REAL DEFAULT 0.0,
                current_stage TEXT,
                current_frame INTEGER,
                total_frames INTEGER,
                error TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                started_at TEXT,
                completed_at TEXT,
                FOREIGN KEY (project_id) REFERENCES projects (id)
            );

            CREATE TABLE IF NOT EXISTS job_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                stage TEXT NOT NULL,
                message TEXT,
                data TEXT,
                FOREIGN KEY (job_id) REFERENCES jobs (id)
            );

            CREATE TABLE IF NOT EXISTS models (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                type TEXT NOT NULL,
                size_bytes INTEGER,
                status TEXT NOT NULL DEFAULT 'not_downloaded',
                path TEXT,
                downloaded_at TEXT
            );

            CREATE INDEX IF NOT EXISTS idx_jobs_project ON jobs(project_id);
            CREATE INDEX IF NOT EXISTS idx_job_events_job ON job_events(job_id);
        """)


@contextmanager
def get_db():
    """Get a database connection"""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
    finally:
        conn.close()


def execute_query(query: str, params: tuple = ()):
    with get_db() as conn:
        cursor = conn.execute(query, params)
        conn.commit()
        return cursor


def fetch_one(query: str, params: tuple = ()):
    with get_db() as conn:
        return conn.execute(query, params).fetchone()


def fetch_all(query: str, params: tuple = ()):
    with get_db() as conn:
        return conn.execute(query, params).fetchall()
