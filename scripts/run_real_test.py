"""Run the actual supplied test2 files through the API and full local pipeline."""
import json
from pathlib import Path
import time
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from fastapi.testclient import TestClient
from backend.main import app
from backend.db import get_db


def main():
    folder = ROOT / 'test-data'
    script = folder / 'test2.txt'
    audio = folder / 'test2.aac'
    if not script.is_file() or not audio.is_file():
        raise FileNotFoundError('Copy test2.txt and test2.aac into test-data first')
    with get_db() as conn:
        if conn.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('running','pending','cancelling')").fetchone()[0]:
            raise RuntimeError('A job is already active. Do not interrupt it with this test.')
    with TestClient(app) as client:
        project = client.post('/api/v1/projects', json={'name': 'test2 - verified real audio export'}).json()
        base = f"/api/v1/projects/{project['id']}"
        for endpoint, file in [('script', script), ('voiceover', audio)]:
            with file.open('rb') as source:
                response = client.post(base + '/' + endpoint, files={'file': (file.name, source)})
            response.raise_for_status()
        options = {'quality': 'final', 'orientations': ['landscape', 'portrait'],
                   'enable_llm': False, 'enable_research': False, 'enable_captions': True}
        response = client.post(base + '/generate', json=options)
        response.raise_for_status()
        job_id = response.json()['job_id']
        (ROOT / 'logs/real-test-project.json').write_text(json.dumps({'project_id': project['id'], 'job_id': job_id}), encoding='utf-8')
        print('PROJECT', project['id'], 'JOB', job_id, flush=True)
        last = None
        deadline = time.monotonic() + 3600
        while time.monotonic() < deadline:
            state = client.get(f'/api/v1/jobs/{job_id}').json()
            marker = (state['status'], state['current_stage'])
            if marker != last:
                print(round(state['progress'] * 100), state['status'], state['current_stage'], flush=True)
                last = marker
            if state['status'] in ('completed', 'needs_review'):
                outputs = client.get(base + '/outputs').json()
                print('REAL_EXPORT_SUCCESS', json.dumps(outputs), flush=True)
                return
            if state['status'] in ('failed', 'cancelled'):
                raise RuntimeError(json.dumps(state))
            time.sleep(2)
        raise RuntimeError('Real export exceeded one hour')


if __name__ == '__main__':
    main()
