"""Download only the official DiT, VAE and embedding encoder to this project."""
import json
import os
import hashlib
import httpx
from pathlib import Path
os.environ['HF_HUB_DISABLE_XET']='1'
from huggingface_hub import HfApi

ROOT = Path(__file__).resolve().parents[1]
REPO = 'ACE-Music/Ace-Step1.5'


def main():
    folder = ROOT/'models/ace-step'
    folder.mkdir(parents=True, exist_ok=True)
    manifest = folder/'model-source.json'
    revision = (json.loads(manifest.read_text())['revision'] if manifest.exists()
                else HfApi().model_info(REPO).sha)
    print('MODEL_REVISION', revision, flush=True)
    manifest.write_text(json.dumps({'repo':REPO,'revision':revision,'license':'MIT',
        'excluded':'All language models and XL models','status':'downloading'},indent=2),encoding='utf-8')
    info=HfApi().model_info(REPO,revision=revision,files_metadata=True)
    # Explicit bounded ranges avoid long opaque downloads on Windows proxies.
    with httpx.Client(follow_redirects=True,timeout=120) as client:
        for entry in info.siblings:
            name=entry.rfilename
            if not (name.startswith(('acestep-v15-turbo/','vae/','Qwen3-Embedding-0.6B/')) or name in ('LICENSE','README.md')):
                continue
            target=folder/name
            target.parent.mkdir(parents=True,exist_ok=True)
            expected=entry.lfs.sha256 if entry.lfs else None
            def valid(path):
                if not path.exists() or path.stat().st_size!=entry.size:return False
                if not expected:return True
                with path.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()==expected
            if valid(target):continue
            partial=target.with_suffix(target.suffix+'.download')
            failures=0
            while not partial.exists() or partial.stat().st_size<entry.size:
                start=partial.stat().st_size if partial.exists() else 0
                end=min(entry.size-1,start+16*1024*1024-1)
                url=f'https://huggingface.co/{REPO}/resolve/{revision}/{name}?download=true&offset={start}'
                try:
                    with client.stream('GET',url,headers={'Range':f'bytes={start}-{end}'}) as response:
                        response.raise_for_status()
                        if response.status_code==206:
                            if not response.headers.get('content-range','').startswith(f'bytes {start}-'):
                                raise RuntimeError('Incorrect model download range')
                        elif start:
                            raise RuntimeError('Server did not honor resumable model download')
                        with partial.open('ab') as stream:
                            for chunk in response.iter_bytes(1024*1024):stream.write(chunk)
                    failures=0
                except (httpx.HTTPError,OSError):
                    failures+=1
                    if failures>=4:raise
                    continue
                print(name,round(partial.stat().st_size/1024**2),'MiB /',round(entry.size/1024**2),flush=True)
            if not valid(partial):raise RuntimeError(f'Model checksum failed: {name}')
            partial.replace(target)
    manifest.write_text(json.dumps({'repo':REPO,'revision':revision,'license':'MIT',
        'excluded':'All language models and XL models'},indent=2),encoding='utf-8')
    print('ACE_MODELS_READY', flush=True)


if __name__ == '__main__':
    main()
