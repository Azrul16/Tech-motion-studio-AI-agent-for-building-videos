"""Destructive actions must stay inside one isolated project's output folder."""
from pathlib import Path
from urllib.parse import quote

import pytest
from fastapi.testclient import TestClient

from backend import db
from backend.config import settings
from backend.main import app


@pytest.fixture
def saved_project(tmp_path, monkeypatch):
    projects = tmp_path / 'projects'
    projects.mkdir()
    monkeypatch.setattr(settings, 'PROJECTS_DIR', projects)
    monkeypatch.setattr(db, 'DB_PATH', tmp_path / 'test.db')
    db.init_db()
    with TestClient(app) as client:
        project = client.post('/api/v1/projects', json={'name': 'Deletion fixture'}).json()
        folder = projects / project['id'] / 'output'
        yield client, project['id'], folder


def test_permanent_deletion_preserves_other_outputs(saved_project):
    client, project, folder = saved_project
    filename = "sample final 'cut'.mp4"
    video = folder / filename
    video.write_bytes(b'fixture-video')
    other = folder / 'portrait.mp4'
    other.write_bytes(b'keep-video')
    report = folder / 'quality_report.json'
    report.write_text('{}')
    url = f'/api/v1/projects/{project}/outputs/{quote(filename, safe="")}'
    assert client.get(url).content == b'fixture-video'
    assert client.delete(url).status_code == 400
    assert video.exists()
    response = client.delete(url + '?confirm=true')
    assert response.status_code == 200
    assert response.json()['permanent'] is True
    assert not video.exists()
    assert client.get(url).status_code == 404
    assert other.read_bytes() == b'keep-video'
    assert report.exists()
    assert client.delete(url + '?confirm=true').status_code == 404


def test_metadata_cannot_be_deleted_as_a_video(saved_project):
    client, project, folder = saved_project
    report = folder / 'manifest.json'
    report.write_text('{}')
    assert client.delete(f'/api/v1/projects/{project}/outputs/manifest.json?confirm=true').status_code == 400
    assert report.exists()


def test_background_upload_checks_file_content_and_isolates_filename(saved_project):
    client, project, folder = saved_project
    image = settings.ASSETS_DIR/'media/nasa-supercomputer.jpg'
    response = client.post(f'/api/v1/projects/{project}/media',files={'file':('../outside.jpg',image.read_bytes(),'image/jpeg')})
    assert response.status_code == 200
    stored = folder.parent/'media'/response.json()['filename']
    assert stored.is_file() and stored.name.startswith('upload-')
    response = client.post(f'/api/v1/projects/{project}/media',files={'file':('fake.jpg',b'not an image','image/jpeg')})
    assert response.status_code == 400
    assert len(list((folder.parent/'media').glob('upload-*'))) == 1


def test_storyboard_returns_current_hyperframes_plan(saved_project):
    import json
    client, project, folder = saved_project
    plans = folder.parent/'plans'
    plans.mkdir(exist_ok=True)
    shots = [{'id':'shot-000','kind':'graphic','narration':'Solar panels','keywords':['solar'],'graphic':'orbit','camera':'dolly-in','start_frame':0,'end_frame':90}]
    (plans/'editorial-shots.json').write_text(json.dumps(shots))
    response = client.get(f'/api/v1/projects/{project}/storyboard')
    assert response.status_code == 200
    assert response.json()['shots'][0]['visual_intent']['primary_action'] == 'Solar panels'


def test_generation_blocks_video_deletion(saved_project):
    client, project, folder = saved_project
    video = folder / 'output.mp4'
    video.write_bytes(b'video')
    db.execute_query(
        'INSERT INTO jobs (id,project_id,type,status,created_at,updated_at) VALUES (?,?,?,?,?,?)',
        ('active', project, 'generate', 'running', '2026-12-17', '2026-12-17'),
    )
    assert client.delete(f'/api/v1/projects/{project}/outputs/output.mp4?confirm=true').status_code == 409
    assert video.exists()


def test_other_installation_paths_are_rejected(saved_project, tmp_path):
    client, project, folder = saved_project
    external = tmp_path / 'other-installation'
    (external / 'output').mkdir(parents=True)
    video = external / 'output/do-not-delete.mp4'
    video.write_bytes(b'other-project')
    db.execute_query('UPDATE projects SET project_dir=? WHERE id=?', (str(external), project))
    url = f'/api/v1/projects/{project}/outputs/do-not-delete.mp4'
    assert client.get(url).status_code == 409
    assert client.delete(url + '?confirm=true').status_code == 409
    assert client.get(f'/api/v1/projects/{project}/outputs').status_code == 409
    assert client.delete(f'/api/v1/projects/{project}?confirm=true').status_code == 409
    assert video.read_bytes() == b'other-project'


@pytest.mark.parametrize('filename', ['..\\outside.mp4', 'C:outside.mp4'])
def test_invalid_output_names_are_rejected(saved_project, filename):
    client, project, folder = saved_project
    url = f'/api/v1/projects/{project}/outputs/{quote(filename, safe="")}?confirm=true'
    assert client.delete(url).status_code == 400


def test_voiceover_storage_ignores_client_directory_names(saved_project):
    client, project, folder = saved_project
    response = client.post(
        f'/api/v1/projects/{project}/voiceover',
        files={'file': ('../../other-project/audio.wav', b'voice-fixture', 'audio/wav')},
    )
    assert response.status_code == 200
    saved = Path(response.json()['path']).resolve()
    assert saved.parent == folder.parent / 'audio'
    assert saved.name.startswith('original_')
    assert saved.read_bytes() == b'voice-fixture'


def test_restart_releases_video_deletion_after_an_interrupted_job(saved_project):
    client, project, folder = saved_project
    video = folder / 'completed-before-close.mp4'
    video.write_bytes(b'video')
    db.execute_query(
        'INSERT INTO jobs (id,project_id,type,status,created_at,updated_at) VALUES (?,?,?,?,?,?)',
        ('abrupt-close', project, 'generate', 'running', '2026-12-17', '2026-12-17'),
    )
    url = f'/api/v1/projects/{project}/outputs/{video.name}?confirm=true'
    assert client.delete(url).status_code == 409
    with TestClient(app) as restarted:
        assert restarted.delete(url).status_code == 200
    assert not video.exists()
