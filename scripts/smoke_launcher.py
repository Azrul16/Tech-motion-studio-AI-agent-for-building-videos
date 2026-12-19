"""Exercise the real EXE, private services, duplicate-launch protection and stop."""
import json
from pathlib import Path
import socket
import subprocess
import time
import urllib.request

import psutil

ROOT = Path(__file__).resolve().parents[1]


def free_port():
    with socket.socket() as listener:
        listener.bind(('127.0.0.1', 0))
        return listener.getsockname()[1]


def main():
    existing = [(p.pid, p.create_time()) for p in psutil.process_iter(['name'])
                if p.info['name'] == 'ollama.exe']
    port, ollama_port = free_port(), free_port()
    log_path = ROOT / 'logs/launcher-smoke.log'
    processes = []
    supervisor = None
    with log_path.open('w', encoding='utf-8') as log:
        executable = str(ROOT / 'TechMotionStudioLauncher.exe')
        owner = subprocess.Popen(
            [executable, '--no-browser', '--port', str(port), '--ollama-port', str(ollama_port)],
            stdout=log, stderr=subprocess.STDOUT, creationflags=subprocess.CREATE_NO_WINDOW,
        )
        try:
            deadline = time.monotonic() + 65
            while time.monotonic() < deadline:
                if owner.poll() is not None:
                    raise RuntimeError(log_path.read_text(encoding='utf-8'))
                try:
                    with urllib.request.urlopen(f'http://127.0.0.1:{port}/api/v1/health', timeout=1) as response:
                        health = json.load(response)
                    state = json.loads((ROOT / 'temp/launcher-state.json').read_text())
                    if health['instance_id'] == state['instance_id']:
                        break
                except (OSError, ValueError):
                    time.sleep(.2)
            else:
                raise RuntimeError('EXE startup timed out; see logs/launcher-smoke.log')
            supervisor = psutil.Process(state['supervisor_pid'])
            processes = supervisor.children(recursive=True)
            with urllib.request.urlopen(f'http://127.0.0.1:{ollama_port}/api/tags', timeout=5) as response:
                models = json.load(response)
            assert any(m['name'] == 'qwen2.5-coder:7b-instruct-q4_K_M' for m in models['models'])
            duplicate = subprocess.run(
                [executable, '--no-browser', '--no-ollama', '--port', str(free_port())],
                capture_output=True, text=True, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW,
            )
            assert duplicate.returncode == 1 and 'already open' in duplicate.stderr
            stopped = subprocess.run(
                ['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(ROOT / 'stop.ps1')],
                capture_output=True, text=True, timeout=10, creationflags=subprocess.CREATE_NO_WINDOW,
            )
            assert stopped.returncode == 0, stopped.stdout + stopped.stderr
            _, alive = psutil.wait_procs(processes, timeout=10)
            assert not alive, f'Service descendants survived: {[p.pid for p in alive]}'
            for pid, birth in existing:
                assert psutil.Process(pid).create_time() == birth, 'An unrelated Ollama process changed'
            result = {'exe_startup': 'passed', 'own_backend_and_ollama': 'passed',
                      'private_model_storage': 'passed', 'duplicate_launch_rejected': 'passed',
                      'stop_kills_owned_process_tree': 'passed', 'unrelated_ollama_preserved': 'passed',
                      'project_root': str(ROOT), 'service_process_count': len(processes)}
            (ROOT / 'logs/launcher-smoke-result.json').write_text(json.dumps(result, indent=2), encoding='utf-8')
            print(json.dumps(result, indent=2))
        finally:
            if supervisor and supervisor.is_running():
                supervisor.terminate()
                supervisor.wait(timeout=5)
            if owner.poll() is None:
                owner.terminate()
            owner.wait(timeout=10)
            for process in processes:
                if process.is_running():
                    process.kill()
            state_path = ROOT / 'temp/launcher-state.json'
            try:
                state = json.loads(state_path.read_text())
                if supervisor and state['supervisor_pid'] == supervisor.pid:
                    state_path.unlink()
            except (OSError, ValueError):
                pass


if __name__ == '__main__':
    main()
