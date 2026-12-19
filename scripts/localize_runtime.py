"""Bootstrap a standalone, checksum-verified Python and local Node/FFmpeg copies."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ROOT / '.runtime'
CACHE = ROOT / '.cache'


def main():
    RUNTIME.mkdir(exist_ok=True)
    (CACHE / 'downloads').mkdir(parents=True, exist_ok=True)
    (ROOT / 'temp').mkdir(exist_ok=True)
    os.environ.update(TEMP=str(ROOT / 'temp'), TMP=str(ROOT / 'temp'))
    python = RUNTIME / 'python' / 'python.exe'
    if not python.exists():
        request = urllib.request.Request(
            'https://api.github.com/repos/astral-sh/python-build-standalone/releases/latest',
            headers={'User-Agent': 'TechMotion-local-setup'})
        with urllib.request.urlopen(request) as response:
            release = json.load(response)
        asset = next(a for a in release['assets'] if a['name'].startswith('cpython-3.12.')
                     and a['name'].endswith('x86_64-pc-windows-msvc-install_only.tar.gz'))
        expected = asset.get('digest', '')
        if not expected.startswith('sha256:'):
            raise RuntimeError('Release is missing a SHA256 digest')
        archive = CACHE / 'downloads' / asset['name']
        print('Downloading', asset['name'], flush=True)
        urllib.request.urlretrieve(asset['browser_download_url'], archive)
        digest = hashlib.file_digest(archive.open('rb'), 'sha256').hexdigest()
        if digest != expected.split(':', 1)[1]:
            raise RuntimeError('Python archive checksum mismatch')
        with tarfile.open(archive) as bundle:
            bundle.extractall(RUNTIME, filter='data')
        (RUNTIME / 'python-source.json').write_text(json.dumps({
            'url': asset['browser_download_url'], 'sha256': digest,
        }, indent=2), encoding='utf-8')
    node = shutil.which('node')
    if not (RUNTIME / 'node' / 'node.exe').exists():
        if not node:
            raise RuntimeError('Node source runtime not found')
        print('Copying Node runtime into project', flush=True)
        shutil.copytree(Path(node).parent, RUNTIME / 'node', dirs_exist_ok=True)
    ffmpeg_dir = RUNTIME / 'ffmpeg' / 'bin'
    ffmpeg_dir.mkdir(parents=True, exist_ok=True)
    for name in ['ffmpeg.exe', 'ffprobe.exe']:
        target = ffmpeg_dir / name
        if target.exists():
            continue
        source = shutil.which(name)
        if not source:
            raise RuntimeError(f'{name} source not found')
        print('Copying', name, flush=True)
        shutil.copy2(source, target)
    venv = ROOT / '.venv'
    config = venv / 'pyvenv.cfg'
    if config.exists() and str(RUNTIME / 'python').lower() not in config.read_text().lower():
        backup = ROOT / '.venv-before-localization'
        if backup.exists():
            raise RuntimeError(f'Backup already exists: {backup}')
        print('Preserving old venv until verification completes', flush=True)
        venv.rename(backup)
    if not (venv / 'Scripts' / 'python.exe').exists():
        subprocess.run([str(python), '-m', 'venv', str(venv)], check=True)
    (venv / 'pip.ini').write_text(
        '[global]\ncache-dir = ' + str(CACHE / 'pip') + '\nrequire-virtualenv = true\n',
        encoding='utf-8')
    print('Local runtimes ready', flush=True)


if __name__ == '__main__':
    main()
