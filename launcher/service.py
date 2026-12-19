"""Independent V2 console supervisor. Closing this console stops its owned services."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import signal
import socket
import sys
import threading
import time
import urllib.request
import uuid
import webbrowser

from launcher.windows_job import WindowsJob, WorkspaceLock, current_process_birth


def project_root():
    return Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parents[1]


def local_environment(root):
    # Windows environment keys are case-insensitive; avoid duplicate PATH/cache keys.
    env = {key.upper(): value for key, value in os.environ.items()}
    for key in ('PYTHONHOME', 'PYTHONPATH', 'VIRTUAL_ENV'):
        env.pop(key, None)
    for key, relative in {
        'TEMP': 'temp', 'TMP': 'temp', 'PIP_CACHE_DIR': '.cache/pip',
        'UV_CACHE_DIR': '.cache/uv', 'CUDA_CACHE_PATH': '.cache/cuda',
        'TORCH_EXTENSIONS_DIR': '.cache/torch-extensions', 'TRITON_CACHE_DIR': '.cache/triton',
        'TORCHINDUCTOR_CACHE_DIR': '.cache/torchinductor', 'TIKTOKEN_CACHE_DIR': '.cache/tiktoken',
        'APPDATA': '.cache/appdata/roaming', 'LOCALAPPDATA': '.cache/appdata/local',
        'USERPROFILE': '.runtime/user-home', 'HOME': '.runtime/user-home',
        'HF_HOME': '.cache/huggingface', 'HF_HUB_CACHE': '.cache/huggingface/hub',
        'TORCH_HOME': '.cache/torch', 'XDG_CACHE_HOME': '.cache/xdg',
        'NUMBA_CACHE_DIR': '.cache/numba', 'OLLAMA_MODELS': 'models/ollama',
        'npm_config_cache': '.cache/npm', 'npm_config_prefix': '.runtime/npm-global',
        'PYINSTALLER_CONFIG_DIR': '.cache/pyinstaller',
    }.items():
        path = root / relative
        path.mkdir(parents=True, exist_ok=True)
        env[key.upper()] = str(path)
    env.update(PYTHONPATH=str(root), PYTHONNOUSERSITE='1', PYTHONUTF8='1',
               OLLAMA_HOST='127.0.0.1:11436', OLLAMA_PORT='11436',
               VIRTUAL_ENV=str(root / '.venv'), PIP_REQUIRE_VIRTUALENV='true',
               PROJECT_ROOT=str(root), DATA_DIR=str(root / 'data'),
               PROJECTS_DIR=str(root / 'projects'), OUTPUT_DIR=str(root / 'output'),
               TEMP_DIR=str(root / 'temp'), LOGS_DIR=str(root / 'logs'),
               ASSETS_DIR=str(root / 'assets'), FONTS_DIR=str(root / 'assets/fonts'),
               RUNTIME_DIR=str(root / '.runtime'), CACHE_DIR=str(root / '.cache'),
               RENDERER_PATH=str(root / 'renderer'), MODELS_DIR=str(root / 'models'),
               FFMPEG_PATH=str(root / '.runtime/ffmpeg/bin/ffmpeg.exe'),
               FFPROBE_PATH=str(root / '.runtime/ffmpeg/bin/ffprobe.exe'),
               NPM_CONFIG_GLOBAL='false', NPM_CONFIG_USERCONFIG=str(root / '.npmrc'))
    paths = [root / '.venv/Scripts', root / '.runtime/node', root / '.runtime/ffmpeg/bin', root / '.runtime/ollama']
    env['PATH'] = ';'.join(str(p) for p in paths) + ';' + env.get('PATH', '')
    browser = next((root / '.remotion').rglob('chrome-headless-shell.exe'), None)
    env.pop('CHROMIUM_PATH', None)
    if browser:
        env['CHROMIUM_PATH'] = str(browser)
    return env


def require_free_port(port):
    with socket.socket() as probe:
        probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        try:
            probe.bind(('127.0.0.1', port))
        except OSError as error:
            raise RuntimeError(f'Port {port} is already in use. V2 will not connect to another installation.') from error


def wait_ready(child, url, stop, *, instance=None, timeout=40):
    deadline = time.monotonic() + timeout
    while not stop.is_set() and time.monotonic() < deadline:
        code = child.poll()
        if code is not None:
            raise RuntimeError(f'Service exited during startup (code {code}). See console messages above.')
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                data = json.load(response)
            if instance is not None and data.get('instance_id') != instance:
                raise RuntimeError('The responding server is not this V2 launch instance.')
            return
        except (OSError, ValueError):
            stop.wait(.25)
    if not stop.is_set():
        raise RuntimeError(f'Service did not become ready: {url}')


def main(argv=None):
    parser = argparse.ArgumentParser(description='TechMotion Studio V2 independent desktop server')
    parser.add_argument('--port', type=int, default=8012)
    parser.add_argument('--ollama-port', type=int, default=11436)
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--no-ollama', action='store_true')
    args = parser.parse_args(argv)
    root = project_root()
    stop = threading.Event()
    for sig in (signal.SIGINT, signal.SIGTERM):
        signal.signal(sig, lambda *_: stop.set())
    job = WindowsJob()
    workspace = None
    try:
        identity = hashlib.sha256(str(root).casefold().encode()).hexdigest()[:24]
        workspace = WorkspaceLock('Local\\TechMotionStudioV2-' + identity)
        require_free_port(args.port)
        python = root / '.venv/Scripts/python.exe'
        if not python.is_file():
            raise RuntimeError('Project venv is missing. Run setup.bat first.')
        for relative in ('.runtime/node/node.exe', '.runtime/ffmpeg/bin/ffmpeg.exe', '.runtime/ffmpeg/bin/ffprobe.exe'):
            if not (root / relative).is_file():
                raise RuntimeError(f'Project-local runtime is missing: {relative}. Run setup.bat first.')
        env = local_environment(root)
        instance = uuid.uuid4().hex
        env.update(HOST='127.0.0.1', PORT=str(args.port), OLLAMA_HOST='127.0.0.1',
                   OLLAMA_PORT=str(args.ollama_port), TECHMOTION_INSTANCE_ID=instance,
                   OLLAMA_MAX_LOADED_MODELS='1', OLLAMA_NUM_PARALLEL='1')
        print('\nTechMotion Studio V2 — independent project', flush=True)
        print(f'Project folder: {root}', flush=True)
        print('Close this command window or press Ctrl+C to stop all V2 services.\n', flush=True)
        if not args.no_ollama:
            require_free_port(args.ollama_port)
            ollama = root / '.runtime/ollama/ollama.exe'
            if not ollama.is_file():
                raise RuntimeError('Local Ollama is missing. Run scripts/independent_ollama.py first.')
            ollama_env = env.copy()
            home = root / '.runtime/ollama-home'
            home.mkdir(exist_ok=True)
            ollama_env.update(OLLAMA_HOST=f'127.0.0.1:{args.ollama_port}', HOME=str(home), USERPROFILE=str(home))
            llm = job.spawn([ollama, 'serve'], cwd=root, env=ollama_env)
            wait_ready(llm, f'http://127.0.0.1:{args.ollama_port}/api/tags', stop)
            if stop.is_set():
                return 0
        backend = job.spawn([python, '-m', 'backend.main'], cwd=root, env=env)
        wait_ready(backend, f'http://127.0.0.1:{args.port}/api/v1/health', stop, instance=instance)
        if stop.is_set():
            return 0
        state = {'supervisor_pid': os.getpid(), 'backend_pid': backend.pid,
                 'supervisor_birth': current_process_birth(),
                 'instance_id': instance, 'port': args.port, 'project_root': str(root)}
        (root / 'temp/launcher-state.json').write_text(json.dumps(state), encoding='utf-8')
        url = f'http://127.0.0.1:{args.port}'
        print(f'\nREADY: {url}\nKeep this window open while using V2.\n', flush=True)
        if not args.no_browser:
            # The browser is opened by the supervisor, outside the services' job.
            webbrowser.open(url)
        while not stop.wait(.5):
            code = backend.poll()
            if code is not None:
                raise RuntimeError(f'Backend stopped unexpectedly (code {code}).')
        print('Stopping V2 services...', flush=True)
        return 0
    except Exception as error:
        print(f'\nV2 could not start: {error}', file=sys.stderr, flush=True)
        return 1
    finally:
        job.close()
        if workspace:
            workspace.close()
        state_file = root / 'temp/launcher-state.json'
        try:
            if json.loads(state_file.read_text()).get('supervisor_pid') == os.getpid():
                state_file.unlink()
        except (OSError, ValueError):
            pass


if __name__ == '__main__':
    sys.exit(main())
