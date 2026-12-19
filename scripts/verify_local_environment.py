"""Verify project-owned runtimes, package paths and cache destinations."""
import importlib
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def within(path):
    return Path(path).resolve().is_relative_to(ROOT)


def main():
    failures = []
    results = {'python': sys.executable, 'base_prefix': sys.base_prefix, 'packages': {}}
    if not within(sys.executable) or not within(sys.base_prefix):
        failures.append('Python runtime is outside this project')
    for name in ['fastapi', 'uvicorn', 'pydantic', 'pydantic_settings', 'httpx',
                 'requests', 'numpy', 'faster_whisper', 'psutil', 'av']:
        try:
            module = importlib.import_module(name)
            path = str(module.__file__)
            results['packages'][name] = path
            if not within(path):
                failures.append(f'{name} is outside this project')
        except Exception as error:
            failures.append(f'{name}: {error}')
    for name in ['TEMP', 'TMP', 'PIP_CACHE_DIR', 'HF_HOME', 'HF_HUB_CACHE', 'TORCH_HOME',
                 'XDG_CACHE_HOME', 'NUMBA_CACHE_DIR', 'OLLAMA_MODELS', 'npm_config_cache',
                 'npm_config_prefix','UV_CACHE_DIR','APPDATA','LOCALAPPDATA',
                 'CUDA_CACHE_PATH','TRITON_CACHE_DIR','TORCH_EXTENSIONS_DIR']:
        value = os.environ.get(name)
        results[name] = value
        if not value or not within(value):
            failures.append(f'{name} is outside this project')
    try:
        import httpx
        response=httpx.get('http://127.0.0.1:8012/api/v1/health',timeout=5)
        response.raise_for_status()
        assert response.json()['status']=='ok'
        assert Path(response.json()['project_root']).resolve()==ROOT.resolve()
        results['api_health'] = 'passed'
    except httpx.ConnectError:
        results['api_health']='Not running; start the EXE to check its live API'
    except Exception as error:
        failures.append(f'API health: {error}')
    for relative, arguments in [('.runtime/node/node.exe', ['--version']),
                                ('.runtime/ffmpeg/bin/ffmpeg.exe', ['-version']),
                                ('.runtime/ffmpeg/bin/ffprobe.exe', ['-version']),
                                ('.runtime/ollama/ollama.exe', ['--version'])]:
        executable = ROOT / relative
        try:
            process = subprocess.run([str(executable), *arguments], capture_output=True,
                                     text=True, timeout=30)
            results[relative] = (process.stdout or process.stderr).splitlines()[:2]
            if process.returncode:
                failures.append(f'{relative}: exit {process.returncode}')
        except Exception as error:
            failures.append(f'{relative}: {error}')
    results['failures'] = failures
    report = ROOT / 'logs/localization/verification.json'
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text(json.dumps(results, indent=2), encoding='utf-8')
    print(json.dumps(results, indent=2))
    return bool(failures)


if __name__ == '__main__':
    sys.exit(main())
