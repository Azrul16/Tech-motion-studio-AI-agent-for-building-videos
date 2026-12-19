"""Resume verified official model downloads in four bounded parallel ranges."""
import hashlib
import json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,as_completed
import httpx
from huggingface_hub import HfApi

ROOT=Path(__file__).resolve().parents[1]
FOLDER=ROOT/'models/ace-step'
BLOCK=16*1024*1024


def main():
    manifest=FOLDER/'model-source.json'
    source=json.loads(manifest.read_text())
    source['status']='downloading';manifest.write_text(json.dumps(source,indent=2),encoding='utf-8')
    revision=source['revision'];repo='ACE-Music/Ace-Step1.5'
    info=HfApi().model_info(repo,revision=revision,files_metadata=True)
    for entry in info.siblings:
        name=entry.rfilename
        if not (name.startswith(('acestep-v15-turbo/','vae/','Qwen3-Embedding-0.6B/')) or name in ('README.md','LICENSE')):continue
        target=FOLDER/name;target.parent.mkdir(parents=True,exist_ok=True)
        expected=entry.lfs.sha256 if entry.lfs else None
        def verified(p):
            if not p.is_file() or p.stat().st_size!=entry.size:return False
            with p.open('rb') as f:return not expected or hashlib.file_digest(f,'sha256').hexdigest()==expected
        if verified(target):continue
        cache=ROOT/'.cache/ace-ranges'/revision/hashlib.sha256(name.encode()).hexdigest()[:16]
        cache.mkdir(parents=True,exist_ok=True)
        legacy=target.with_suffix(target.suffix+'.download')
        if legacy.is_file():
            with legacy.open('rb') as stream:
                for offset in range(0,legacy.stat().st_size,BLOCK):
                    value=stream.read(BLOCK);part=cache/str(offset)
                    if not part.exists() or part.stat().st_size<len(value):part.write_bytes(value)
        def fetch(offset):
            part=cache/str(offset);end=min(entry.size,offset+BLOCK)
            for attempt in range(5):
                begin=offset+(part.stat().st_size if part.exists() else 0)
                if begin>=end:return
                try:
                    with httpx.Client(follow_redirects=True,timeout=120) as client:
                        url=f'https://huggingface.co/{repo}/resolve/{revision}/{name}?download=true&parallel_offset={begin}'
                        with client.stream('GET',url,headers={'Range':f'bytes={begin}-{end-1}'}) as response:
                            response.raise_for_status()
                            if response.status_code!=206 or not response.headers.get('content-range','').startswith(f'bytes {begin}-'):
                                raise RuntimeError('Model server returned an incorrect range')
                            with part.open('ab') as output:
                                for value in response.iter_bytes(1024*1024):output.write(value)
                    if part.stat().st_size==end-offset:return
                except (httpx.HTTPError,OSError):
                    if attempt==4:raise
            raise RuntimeError('A model range did not finish')
        offsets=list(range(0,entry.size,BLOCK))
        with ThreadPoolExecutor(max_workers=12) as pool:
            pending=[pool.submit(fetch,o) for o in offsets]
            for future in as_completed(pending):
                future.result()
                done=sum(p.stat().st_size for p in cache.iterdir() if p.is_file())
                print(name,round(done/1024**2),'MiB /',round(entry.size/1024**2),flush=True)
        staging=target.with_suffix(target.suffix+'.complete')
        with staging.open('wb') as output:
            for offset in offsets:
                with (cache/str(offset)).open('rb') as part:
                    while chunk:=part.read(1024*1024):output.write(chunk)
        if not verified(staging):raise RuntimeError(f'Checksum mismatch: {name}')
        staging.replace(target)
        # Only verified task-created range files are discarded after atomic publish.
        for offset in offsets:(cache/str(offset)).unlink()
        if legacy.is_file():legacy.unlink()
    source.pop('status',None);manifest.write_text(json.dumps(source,indent=2),encoding='utf-8')
    print('ACE_MODELS_READY',flush=True)


if __name__=='__main__':main()
