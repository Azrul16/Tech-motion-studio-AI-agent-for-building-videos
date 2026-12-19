"""Exercise the UI's create/upload/generate API path without expensive inference."""
from dataclasses import asdict
import time

from fastapi.testclient import TestClient

from backend import db
from backend.config import settings
from backend.main import app
from backend.pipeline.orchestrator import PipelineOrchestrator
from backend.scene_graph.compiler import CompiledStoryboard


def test_storyboard_required_fields_can_be_constructed():
    storyboard = CompiledStoryboard(duration_frames=120, fps=30, scenes=[])
    assert asdict(storyboard)['schema_version'] == 2
    assert storyboard.duration_frames == 120


def test_generate_submits_exactly_one_job_after_uploads(tmp_path, monkeypatch):
    projects = tmp_path / 'projects'
    projects.mkdir()
    monkeypatch.setattr(settings, 'PROJECTS_DIR', projects)
    monkeypatch.setattr(db, 'DB_PATH', tmp_path / 'test.db')
    db.init_db()
    submitted = []

    def lightweight_pipeline(self, context):
        assert context.script == 'A browser sends an HTTP request.'
        assert context.original_audio.read_bytes() == b'audio-fixture'
        assert context.project_dir.parent == projects
        submitted.append(context)
        self._update_progress(.5, 'submission_verified')
        return {'status': 'completed'}

    monkeypatch.setattr(PipelineOrchestrator, 'run_full_pipeline', lightweight_pipeline)
    with TestClient(app) as client:
        project = client.post('/api/v1/projects', json={'name': 'Generate regression'}).json()['id']
        base = f'/api/v1/projects/{project}'
        assert client.post(base + '/script', files={
            'file': ('script.txt', b'A browser sends an HTTP request.', 'text/plain'),
        }).status_code == 200
        assert client.post(base + '/voiceover', files={
            'file': ('voice.wav', b'audio-fixture', 'audio/wav'),
        }).status_code == 200
        response = client.post(base + '/generate', json={'enable_llm': False,'enable_music':False})
        assert response.status_code == 200, response.text
        job_id = response.json()['job_id']
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            job = client.get(f'/api/v1/jobs/{job_id}').json()
            if job['status'] in ('completed', 'failed'):
                break
            time.sleep(.05)
        assert job['status'] == 'completed', job
        assert len(submitted) == 1
        assert len(client.get(base + '/jobs').json()['jobs']) == 1
