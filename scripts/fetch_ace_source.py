"""Fetch the reviewed source without depending on a system Git installation."""
import hashlib
import io
import json
from pathlib import Path
import zipfile
import httpx

ROOT=Path(__file__).resolve().parents[1]
COMMIT='2e59c9d00d62c86ddb3d3b779203a20663f001f7'
folder=ROOT/'.tools/ace-step'
manifest=ROOT/'.tools/ace-step-source.json'
if folder.exists():
    if manifest.exists() and json.loads(manifest.read_text())['commit']==COMMIT:
        print('Reviewed ACE-Step source already present')
    elif (folder/'.git/HEAD').is_file():
        head=(folder/'.git/HEAD').read_text().strip()
        revision=(folder/'.git'/head[5:]).read_text().strip() if head.startswith('ref: ') else head
        if revision!=COMMIT:raise RuntimeError('Existing ACE-Step source does not match the reviewed commit')
        manifest.write_text(json.dumps({'commit':COMMIT,'repo':'ACE-Music/ACE-Step-1.5'}),encoding='utf-8')
    else:
        raise RuntimeError('Existing ACE-Step source has no matching version record')
else:
    response=httpx.get(f'https://codeload.github.com/ACE-Music/ACE-Step-1.5/zip/{COMMIT}',follow_redirects=True,timeout=120)
    response.raise_for_status()
    if len(response.content)>100*1024**2:raise RuntimeError('Unexpected source archive size')
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        for entry in archive.infolist():
            relative=Path(*Path(entry.filename).parts[1:])
            target=(folder/relative).resolve()
            if not target.is_relative_to(folder.resolve()):raise RuntimeError('Unsafe source archive path')
            if entry.is_dir():target.mkdir(parents=True,exist_ok=True)
            else:
                target.parent.mkdir(parents=True,exist_ok=True)
                target.write_bytes(archive.read(entry))
    manifest.write_text(json.dumps({'commit':COMMIT,'repo':'ACE-Music/ACE-Step-1.5',
        'archive_sha256':hashlib.sha256(response.content).hexdigest()},indent=2),encoding='utf-8')
    print('Reviewed ACE-Step source downloaded locally')
