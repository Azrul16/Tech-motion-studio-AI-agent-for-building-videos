"""Install official Ollama and verify public model provenance; never reads V1."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import shutil
import time
import urllib.request
import urllib.error
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def read_json(url):
    request = urllib.request.Request(url, headers={'User-Agent': 'TechMotion-Studio-V2'})
    with urllib.request.urlopen(request, timeout=60) as response:
        return json.load(response)


def main():
    cache = ROOT / '.cache/downloads'
    cache.mkdir(parents=True, exist_ok=True)
    # Pinned from the official release API, including its published checksum.
    # Reproducible downloads do not require an authenticated GitHub API quota.
    release = {'tag_name': 'v0.40.23'}
    asset = {
        'browser_download_url': 'https://github.com/ollama/ollama/releases/download/v0.40.23/ollama-windows-amd64.zip',
        'digest': 'sha256:c43626a8ce01eb4c7b87cc2feca472871ce4acf040c8a3ddccde176e02af8358',
        'size': 1819531063,
    }
    expected = asset['digest'].removeprefix('sha256:')
    archive = cache / f"ollama-{release['tag_name']}-windows-amd64.zip"
    print('Official Ollama:', release['tag_name'], round(asset['size'] / 1e9, 2), 'GB', flush=True)
    if not archive.exists() or archive.stat().st_size != asset['size']:
        url = asset['browser_download_url']
        chunk_size = 16 * 1024 * 1024
        count = (asset['size'] + chunk_size - 1) // chunk_size

        def download_part(index):
            start = index * chunk_size
            end = min(asset['size'], start + chunk_size) - 1
            part = archive.with_suffix(f'.chunk16-{index}')
            if part.exists() and part.stat().st_size == end - start + 1:
                return part
            # Reuse smaller verified-length download segments from an interrupted run.
            old_parts = [archive.with_suffix(f'.part{index * 4 + n}') for n in range(4)]
            if all(p.exists() and p.stat().st_size == 4 * 1024 * 1024 for p in old_parts) and end - start + 1 == chunk_size:
                with part.open('wb') as output:
                    for old in old_parts:
                        with old.open('rb') as source:
                            shutil.copyfileobj(source, output)
                return part
            for attempt in range(8):
                try:
                    request = urllib.request.Request(url + f'?v2chunk16={index}', headers={
                        'Range': f'bytes={start}-{end}', 'User-Agent': 'TechMotion-Studio-V2'})
                    with urllib.request.urlopen(request, timeout=120) as response, part.open('wb') as output:
                        expected_range = f'bytes {start}-{end}/{asset["size"]}'
                        if response.status != 206 or response.headers.get('Content-Range') != expected_range:
                            raise RuntimeError('Download server did not honor byte range')
                        shutil.copyfileobj(response, output, length=256 * 1024)
                    break
                except urllib.error.HTTPError as error:
                    if attempt == 7:
                        raise
                    delay = max(30, int(error.headers.get('Retry-After', '60')))
                    print(f'Vendor HTTP {error.code}; respecting retry delay of {delay}s', flush=True)
                    time.sleep(delay)
                except (OSError, TimeoutError):
                    if attempt == 7:
                        raise
                    time.sleep(15)
            if part.stat().st_size != end - start + 1:
                raise RuntimeError('Incomplete download part')
            return part

        parts = []
        with ThreadPoolExecutor(max_workers=3) as executor:
            for index, part in enumerate(executor.map(download_part, range(count)), 1):
                parts.append(part)
                if index % 4 == 0:
                    print(f'Downloaded {index}/{count} chunks', flush=True)
        print('Download complete; assembling and verifying SHA256', flush=True)
        with archive.open('wb') as output:
            for part in parts:
                with part.open('rb') as source:
                    shutil.copyfileobj(source, output, length=1024 * 1024)
    with archive.open('rb') as source:
        actual = hashlib.file_digest(source, 'sha256').hexdigest()
    if actual != expected:
        raise RuntimeError('Official archive SHA256 mismatch')
    stage = ROOT / '.runtime/ollama-official'
    stage.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as bundle:
        for name in bundle.namelist():
            if not (stage / name).resolve().is_relative_to(stage.resolve()):
                raise RuntimeError('Invalid archive path')
        bundle.extractall(stage)
    if not (stage / 'ollama.exe').exists():
        raise RuntimeError('Official archive is missing ollama.exe')
    current = ROOT / '.runtime/ollama'
    retired = ROOT / '.cache/retired-runtime-copy'
    for path in (stage, current, retired):
        if not path.resolve().is_relative_to(ROOT) or path.is_symlink() or path.is_junction():
            raise RuntimeError(f'Runtime destination is outside this installation: {path}')
    if current.exists():
        if retired.exists():
            raise RuntimeError('Previous runtime backup already exists')
        current.rename(retired)
    stage.rename(current)
    provenance = {'version': release['tag_name'], 'url': asset['browser_download_url'], 'sha256': actual}
    # The model must match the public registry exactly, regardless of cache history.
    relative = Path('manifests/registry.ollama.ai/library/qwen2.5-coder/7b-instruct-q4_K_M')
    model_url = 'https://registry.ollama.ai/v2/library/qwen2.5-coder/manifests/7b-instruct-q4_K_M'
    manifest = read_json(model_url)
    models = ROOT / 'models/ollama'
    for blob in [manifest['config'], *manifest['layers']]:
        digest = blob['digest'].removeprefix('sha256:')
        path = models / 'blobs' / ('sha256-' + digest)
        print('Verifying official model blob', digest[:12], flush=True)
        with path.open('rb') as source:
            if hashlib.file_digest(source, 'sha256').hexdigest() != digest:
                raise RuntimeError(f'Model checksum mismatch: {digest}')
    (models / relative).write_text(json.dumps(manifest), encoding='utf-8')
    provenance['model_manifest_url'] = model_url
    provenance['model_blobs_verified'] = True
    (ROOT / '.runtime/ollama-source.json').write_text(json.dumps(provenance, indent=2), encoding='utf-8')
    print('Independent official runtime installed; model matches public registry', flush=True)


if __name__ == '__main__':
    main()
