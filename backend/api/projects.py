"""Project management endpoints"""
from fastapi import APIRouter, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional, List
import uuid
import json
import shutil
from pathlib import Path
from datetime import datetime

from ..config import settings
from ..db import get_db, init_db

router = APIRouter()

VIDEO_EXTENSIONS = {".mp4", ".webm", ".mov", ".mkv", ".avi", ".m4v"}


def _project_path(value: str) -> Path:
    raw = Path(value)
    path = raw.resolve()
    if raw.is_symlink() or raw.is_junction() or path.parent != settings.PROJECTS_DIR.resolve():
        raise HTTPException(status_code=409, detail="Project is outside this V2 installation")
    return path


def _output_file(project_id: str, filename: str) -> Path:
    """Resolve one file inside this V2 project's output directory only."""
    if not filename or filename in {".", ".."} or any(c in filename for c in '/\\\x00:'):
        raise HTTPException(status_code=400, detail="Invalid output filename")
    with get_db() as conn:
        row = conn.execute("SELECT project_dir FROM projects WHERE id = ?", (project_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Project not found")
    project_dir = _project_path(row["project_dir"])
    output_dir = project_dir / "output"
    if output_dir.is_symlink() or output_dir.is_junction() or output_dir.resolve().parent != project_dir:
        raise HTTPException(status_code=400, detail="Invalid output directory")
    path = output_dir / filename
    if path.is_symlink() or path.resolve().parent != output_dir.resolve():
        raise HTTPException(status_code=400, detail="Invalid output path")
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Output file not found")
    return path

# Initialize DB on import
init_db()


class ProjectCreate(BaseModel):
    name: str
    description: Optional[str] = None


class ProjectResponse(BaseModel):
    id: str
    name: str
    description: Optional[str]
    created_at: str
    updated_at: str
    status: str


@router.post("/projects", response_model=ProjectResponse)
async def create_project(project: ProjectCreate):
    project_id = str(uuid.uuid4())[:8]
    now = datetime.utcnow().isoformat()

    project_dir = settings.PROJECTS_DIR / project_id
    project_dir.mkdir(parents=True, exist_ok=True)
    (project_dir / "input").mkdir(exist_ok=True)
    (project_dir / "audio").mkdir(exist_ok=True)
    (project_dir / "research").mkdir(exist_ok=True)
    (project_dir / "plans").mkdir(exist_ok=True)
    (project_dir / "previews").mkdir(exist_ok=True)
    (project_dir / "output").mkdir(exist_ok=True)

    with get_db() as conn:
        conn.execute(
            """INSERT INTO projects (id, name, description, created_at, updated_at, status, project_dir)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (project_id, project.name, project.description, now, now, "created", str(project_dir)),
        )
        conn.commit()

    return ProjectResponse(
        id=project_id,
        name=project.name,
        description=project.description,
        created_at=now,
        updated_at=now,
        status="created",
    )


@router.get("/projects", response_model=List[ProjectResponse])
async def list_projects():
    with get_db() as conn:
        rows = conn.execute(
            "SELECT id, name, description, created_at, updated_at, status FROM projects ORDER BY created_at DESC"
        ).fetchall()

    return [
        ProjectResponse(
            id=row["id"],
            name=row["name"],
            description=row["description"],
            created_at=row["created_at"],
            updated_at=row["updated_at"],
            status=row["status"],
        )
        for row in rows
    ]


@router.get("/projects/{project_id}", response_model=ProjectResponse)
async def get_project(project_id: str):
    with get_db() as conn:
        row = conn.execute(
            "SELECT id, name, description, created_at, updated_at, status FROM projects WHERE id = ?",
            (project_id,),
        ).fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Project not found")

    return ProjectResponse(
        id=row["id"],
        name=row["name"],
        description=row["description"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
        status=row["status"],
    )


@router.delete("/projects/{project_id}")
async def delete_project(project_id: str, confirm: bool = False):
    if not confirm:
        raise HTTPException(status_code=400, detail="Confirmation required")

    with get_db() as conn:
        row = conn.execute("SELECT project_dir FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Project not found")

        project_dir = _project_path(row["project_dir"])
        if project_dir.exists():
            shutil.rmtree(project_dir)

        conn.execute("DELETE FROM projects WHERE id = ?", (project_id,))
        conn.commit()

    return {"status": "deleted", "project_id": project_id}


@router.post("/projects/{project_id}/script")
async def upload_script(project_id: str, file: UploadFile = File(...)):
    with get_db() as conn:
        row = conn.execute("SELECT project_dir FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Project not found")

    project_dir = _project_path(row["project_dir"])
    script_path = project_dir / "input" / "script.txt"

    content = await file.read()
    script_path.write_bytes(content)

    return {"status": "uploaded", "path": str(script_path), "size": len(content)}


@router.post("/projects/{project_id}/voiceover")
async def upload_voiceover(project_id: str, file: UploadFile = File(...)):
    with get_db() as conn:
        row = conn.execute("SELECT project_dir FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Project not found")

    project_dir = _project_path(row["project_dir"])
    audio_dir = project_dir / "audio"
    audio_dir.mkdir(exist_ok=True)

    # Keep original filename/format in manifest
    original_name = file.filename or "voiceover"
    extension = Path(original_name).suffix.lower()
    if extension not in {".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg", ".webm"}:
        raise HTTPException(status_code=400, detail="Unsupported voiceover file format")
    safe_name = f"original_{uuid.uuid4().hex}{extension}"
    audio_path = audio_dir / safe_name

    content = await file.read()
    audio_path.write_bytes(content)

    # Create manifest
    import hashlib
    manifest = {
        "original_filename": original_name,
        "stored_filename": safe_name,
        "size": len(content),
        "sha256": hashlib.sha256(content).hexdigest(),
        "uploaded_at": datetime.utcnow().isoformat(),
    }
    (audio_dir / "manifest.json").write_text(json.dumps(manifest, indent=2))

    return {"status": "uploaded", "path": str(audio_path), "size": len(content), "manifest": manifest}


@router.post("/projects/{project_id}/media")
async def upload_media(project_id: str, file: UploadFile = File(...)):
    with get_db() as conn:
        row = conn.execute('SELECT project_dir FROM projects WHERE id = ?', (project_id,)).fetchone()
        active = conn.execute("SELECT id FROM jobs WHERE project_id = ? AND status IN ('pending','running','cancelling')", (project_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail='Project not found')
    if active:
        raise HTTPException(status_code=409, detail='Wait for generation to finish before changing media')
    suffix = Path(file.filename or '').suffix.lower()
    audio_suffixes = {'.wav','.mp3','.aac','.m4a','.flac','.ogg'}
    if suffix not in {'.mp4','.webm','.mov','.jpg','.jpeg','.png','.webp'} | audio_suffixes:
        raise HTTPException(status_code=400, detail='Use a supported video, image or audio format')
    directory = _project_path(row['project_dir'])/'media'
    directory.mkdir(exist_ok=True)
    if directory.is_symlink() or directory.is_junction():
        raise HTTPException(status_code=400, detail='Invalid media directory')
    target = directory/('upload-' + uuid.uuid4().hex + suffix)
    size = 0
    try:
        with target.open('wb') as output:
            while chunk := await file.read(1024*1024):
                size += len(chunk)
                if size > 150*1024*1024:
                    raise HTTPException(status_code=413, detail='Each background asset must be under 150 MB')
                output.write(chunk)
        import subprocess
        probe = subprocess.run([settings.FFPROBE_PATH, '-v','error','-show_streams','-of','json',str(target)],
                               capture_output=True, text=True, timeout=20)
        stream_type = 'audio' if suffix in audio_suffixes else 'video'
        if probe.returncode or not any(s.get('codec_type') == stream_type and (stream_type=='audio' or (s.get('width',0)>0 and s.get('height',0)>0)) for s in json.loads(probe.stdout).get('streams', [])):
            raise HTTPException(status_code=400, detail='This file is not a readable image or video')
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    return {'filename':target.name, 'original_filename':file.filename, 'size':size}


@router.post("/projects/{project_id}/generate")
async def generate_videos(project_id: str, settings: dict = None):
    from ..db import get_db
    from ..pipeline.orchestrator import create_generation_job
    from ..config import settings as app_settings

    with get_db() as conn:
        row = conn.execute("SELECT project_dir FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Project not found")

    project_dir = _project_path(row["project_dir"])

    # Load script
    script_path = project_dir / "input" / "script.txt"
    if not script_path.exists():
        raise HTTPException(status_code=400, detail="Script not uploaded")

    script = script_path.read_text(encoding="utf-8")

    # Load audio manifest
    manifest_path = project_dir / "audio" / "manifest.json"
    if not manifest_path.exists():
        raise HTTPException(status_code=400, detail="Voiceover not uploaded")

    import json
    manifest = json.loads(manifest_path.read_text())
    original_audio = project_dir / "audio" / manifest["stored_filename"]

    # Merge settings
    gen_settings = {
        "whisper_model": "base",
        "whisper_device": "cpu",
        "whisper_compute_type": "int8",
        "fps": 30,
        "orientations": ["landscape", "portrait"],
        "quality": "final",
        "enable_llm": False,
        "creative_direction": True,
        "enable_research": False,
        "enable_captions": True,
        "clean_audio": True,
        "noise_cancellation": True,
        "renderer": "hyperframes",
        "auto_media": True,
        "enable_music": True,
        "music_provider": "ace_step",
        "enable_sfx": True,
    }
    if settings:
        aliases = {"whisperModel": "whisper_model", "enableResearch": "enable_research",
                   "enableCaptions": "enable_captions", "enableSfx":"enable_sfx", "enableMusic":"enable_music"}
        settings = {aliases.get(key, key): value for key, value in settings.items()}
        gen_settings.update(settings)
    if gen_settings['renderer'] not in ('hyperframes', 'native'):
        raise HTTPException(status_code=400, detail='Unknown renderer')
    if gen_settings.get('language','en') != 'en':
        raise HTTPException(status_code=400, detail='Only English narration is supported')
    gen_settings['language']='en'
    if not isinstance(gen_settings.get('music_prompt',''),str) or len(gen_settings.get('music_prompt',''))>400:
        raise HTTPException(status_code=400,detail='Music direction must be text of at most 400 characters')
    if gen_settings.get('music_provider')=='procedural':gen_settings['music_provider']='ace_step'
    if gen_settings.get('music_provider') not in ('uploaded','ace_step'):
        raise HTTPException(status_code=400, detail='Unknown music provider')
    uploaded_music=any(p.suffix.lower() in ('.wav','.mp3','.aac','.m4a','.flac','.ogg')
        for p in (project_dir/'media').glob('upload-*'))
    if gen_settings.get('music_provider') == 'ace_step' and gen_settings.get('enable_music'):
        from ..audio.ace_step import readiness
        ready = readiness()
        if not ready['installed'] or not ready['models_present'] or not ready['verified']:
            raise HTTPException(status_code=409, detail='ACE-Step setup is incomplete. Finish local setup, upload music, or turn music off.')
    if gen_settings.get('music_provider')=='uploaded' and gen_settings.get('enable_music') and not uploaded_music:
        raise HTTPException(status_code=400,detail='Upload an instrumental music track, select ACE-Step, or turn music off.')

    with get_db() as conn:
        active = conn.execute("SELECT id FROM jobs WHERE status IN ('pending','running','cancelling') LIMIT 1").fetchone()
    if active:
        raise HTTPException(status_code=409, detail="Another generation is active. Wait or cancel it first")
    (project_dir / 'input/generation_settings.json').write_text(json.dumps(gen_settings), encoding='utf-8')

    job = create_generation_job(
        project_id=project_id,
        script=script,
        original_audio=original_audio,
        settings=gen_settings,
        project_dir=project_dir,
    )
    return {"job_id": job.id, "status": job.status.value}


@router.get("/projects/{project_id}/storyboard")
async def get_storyboard(project_id: str):
    with get_db() as conn:
        row = conn.execute("SELECT project_dir FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Project not found")

    plans = _project_path(row['project_dir'])/'plans'
    editorial = plans/'editorial-shots.json'
    if editorial.exists():
        shots = json.loads(editorial.read_text(encoding='utf-8'))
        return {'renderer':'hyperframes', 'total_frames':shots[-1]['end_frame'] if shots else 0,
                'shots':[dict(s,shot_id=s['id'],shot_type=s['kind'],
                    visual_intent={'primary_action':s['narration'],'key_entities':s['keywords'], 'relationship':s['graphic']},
                    continuity_group=s['camera'],transition_in='motion reveal',transition_out='editorial cut') for s in shots]}
    storyboard_path = plans / 'shot_list.json'
    if not storyboard_path.exists():
        raise HTTPException(status_code=404, detail="Storyboard not found")

    return json.loads(storyboard_path.read_text())


@router.get("/projects/{project_id}/sources")
async def get_sources(project_id: str):
    with get_db() as conn:
        row = conn.execute("SELECT project_dir FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Project not found")

    sources_path = _project_path(row["project_dir"]) / "research" / "sources.json"
    if not sources_path.exists():
        return {"sources": []}

    import json
    return json.loads(sources_path.read_text())


@router.get("/projects/{project_id}/subtitles")
async def get_subtitles(project_id: str, format: str = "srt"):
    if format not in {"srt", "vtt"}:
        raise HTTPException(status_code=400, detail="Subtitle format must be srt or vtt")
    with get_db() as conn:
        row = conn.execute("SELECT project_dir FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Project not found")

    subs_path = _project_path(row["project_dir"]) / "output" / f"captions.{format}"
    if not subs_path.exists():
        raise HTTPException(status_code=404, detail="Subtitles not found")

    return FileResponse(subs_path, media_type="text/plain", filename=f"captions.{format}")


@router.get("/projects/{project_id}/outputs")
async def get_outputs(project_id: str):
    with get_db() as conn:
        row = conn.execute("SELECT project_dir FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Project not found")

    output_dir = _project_path(row["project_dir"]) / "output"
    files = []
    if output_dir.exists():
        for f in output_dir.iterdir():
            if f.is_file() and not f.name.startswith('.'):
                stat = f.stat()
                files.append({
                    "name": f.name,
                    "size": stat.st_size,
                    "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                })

    return {"files": files}


@router.get("/projects/{project_id}/quality")
async def get_quality_report(project_id: str):
    with get_db() as conn:
        row = conn.execute("SELECT project_dir FROM projects WHERE id = ?", (project_id,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Project not found")

    report_path = _project_path(row["project_dir"]) / "output" / "quality_report.json"
    if not report_path.exists():
        raise HTTPException(status_code=404, detail="Quality report not found")

    import json
    return json.loads(report_path.read_text())


@router.get("/projects/{project_id}/outputs/{filename}")
async def download_output(project_id: str, filename: str):
    path = _output_file(project_id, filename)
    return FileResponse(path, filename=path.name, content_disposition_type="inline")


@router.delete("/projects/{project_id}/outputs/{filename}")
def delete_output(project_id: str, filename: str, confirm: bool = False):
    if not confirm:
        raise HTTPException(status_code=400, detail="Permanent deletion requires confirmation")
    path = _output_file(project_id, filename)
    if path.suffix.lower() not in VIDEO_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Only saved video files can be deleted here")
    with get_db() as conn:
        active = conn.execute(
            "SELECT id FROM jobs WHERE project_id = ? AND status IN ('pending', 'running', 'cancelling') LIMIT 1",
            (project_id,),
        ).fetchone()
    if active:
        raise HTTPException(status_code=409, detail="Wait for generation to finish or cancel it before deleting videos")
    try:
        path.unlink()  # Permanent deletion; deliberately bypasses the Recycle Bin.
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="Output file not found")
    except PermissionError:
        raise HTTPException(status_code=409, detail="Video is in use. Close other players and try again")
    return {"status": "deleted", "filename": filename, "permanent": True}
