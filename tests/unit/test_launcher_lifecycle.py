"""Verify OS-level cleanup even when Python's finally block cannot execute."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import socket

import psutil
import pytest


@pytest.mark.skipif(os.name != 'nt', reason='Windows job-object contract')
def test_owner_death_kills_children_but_not_unrelated_process(tmp_path):
    root = Path(__file__).resolve().parents[2]
    state = tmp_path / 'pids.json'
    unrelated = subprocess.Popen([sys.executable, '-c', 'import time;time.sleep(60)'])
    owner = subprocess.Popen([sys.executable, str(root / 'tests/fixtures/job_tree_probe.py'), 'owner', str(state)])
    descendants = []
    try:
        deadline = time.monotonic() + 15
        while not state.exists() and time.monotonic() < deadline:
            assert owner.poll() is None, 'Ownership probe exited unexpectedly'
            time.sleep(.1)
        assert state.exists(), 'Child did not start'
        pids = json.loads(state.read_text())
        descendants = [psutil.Process(pid) for pid in pids.values()]
        owner.terminate()  # No atexit/finally; approximates the console owner being killed.
        owner.wait(timeout=5)
        _, alive = psutil.wait_procs(descendants, timeout=5)
        assert not alive, 'A child process survived its owning launcher'
        assert unrelated.poll() is None, 'Unrelated process must remain running'
    finally:
        for process in (owner, unrelated):
            if process.poll() is None:
                process.terminate()
            process.wait(timeout=5)
        for process in descendants:
            if process.is_running():
                process.kill()


@pytest.mark.skipif(os.name != 'nt', reason='Windows launcher')
def test_launcher_refuses_an_occupied_port(tmp_path):
    root = Path(__file__).resolve().parents[2]
    with socket.socket() as existing:
        existing.bind(('127.0.0.1', 0))
        existing.listen()
        port = existing.getsockname()[1]
        result = subprocess.run(
            [sys.executable, '-c',
             'import sys; from pathlib import Path; import launcher.service as service; '
             'service.project_root=lambda:Path(sys.argv[1]); '
             'raise SystemExit(service.main(["--no-browser","--no-ollama","--port",sys.argv[2]]))',
             str(tmp_path), str(port)],
            cwd=root, capture_output=True, text=True, timeout=10,
        )
        assert result.returncode == 1
        assert 'will not connect to another installation' in result.stderr


@pytest.mark.skipif(os.name != 'nt', reason='Windows launcher')
def test_environment_overrides_another_installations_storage(tmp_path, monkeypatch):
    from launcher.service import local_environment
    monkeypatch.setenv('PROJECTS_DIR', str(tmp_path / 'other-installation/projects'))
    monkeypatch.setenv('NPM_CONFIG_CACHE', str(tmp_path / 'other-installation/cache'))
    monkeypatch.setenv('HF_HOME', str(tmp_path / 'other-installation/models'))
    root = tmp_path / 'v2'
    root.mkdir()
    env = local_environment(root)
    assert env['PROJECTS_DIR'] == str(root / 'projects')
    assert env['NPM_CONFIG_CACHE'] == str(root / '.cache/npm')
    assert env['HF_HOME'] == str(root / '.cache/huggingface')
    assert len(env) == len({key.upper() for key in env}), 'Duplicate Windows environment keys'
