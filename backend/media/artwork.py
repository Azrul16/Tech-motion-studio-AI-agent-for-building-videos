"""Resolve blueprint brand requests locally, then from licensed Wikimedia artwork."""
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
import httpx
from ..config import settings
from ..renderer_client.semantic_direction import ENTITIES
from .library import commons_images,download,HEADERS


def asset_key(name):
    return next((slug for label,(_,slug) in ENTITIES.items() if label.casefold()==name.casefold()),None) or 'brand-'+hashlib.sha256(name.casefold().encode()).hexdigest()[:16]


def resolve_artwork(names,catalog,online=True,callback=None,max_downloads=None):
    folder=settings.ASSETS_DIR/'topic-icons';folder.mkdir(exist_ok=True)
    if max_downloads is None:max_downloads=len(set(names))
    ledger=folder/'sources.json';sources=json.loads(ledger.read_text(encoding='utf-8')) if ledger.exists() else {}
    records={};events=[];downloads=0
    with httpx.Client(headers=HEADERS,timeout=18) as client:
        for name in dict.fromkeys(names):
            slug=asset_key(name);saved=sources.get(slug)
            if saved and re.search(r'fan[ _-]?made|unofficial|parody|redesign|reimagined|mockup|fictional',
                ' '.join(str(saved.get(k,'')) for k in ('title','source','url')),re.I):
                sources.pop(slug,None);saved=None
            if saved and name=='Windows' and re.search(r'Windows\s+\d+\s+logo',saved.get('title',''),re.I):
                sources.pop(slug,None);saved=None
            if callback:callback(f'Blueprint: finding {name} artwork')
            if saved and (folder/saved['file']).is_file():
                path=(folder/saved['file']).resolve()
                if path.is_relative_to(folder.resolve()):
                    with path.open('rb') as source:valid=hashlib.file_digest(source,'sha256').hexdigest()==saved.get('sha256')
                    if valid:records[name]={**saved,'path':str(path),'name':name,'resolution':'local-cache'};continue
            terms=set(re.findall(r'[a-z0-9]+',name.lower()))
            local=next((e for e in catalog['entries'] if e['role'] in {'logo','image'} and
                not Path(e['path']).resolve().is_relative_to(folder.resolve()) and
                terms<=set(re.findall(r'[a-z0-9]+',e['title'].lower()))),None)
            if local:
                path=Path(local['path']);suffix=path.suffix.lower()
                # Only validated inert images or sanitized vector geometry are embedded.
                if suffix in {'.svg','.png','.jpg','.jpeg','.webp'}:
                    target=folder/(slug+suffix)
                    if path.resolve()!=target.resolve():shutil.copy2(path,target)
                    saved={'file':target.name,'source':local['relative'],'license':'User supplied; original terms apply',
                        'sha256':hashlib.sha256(target.read_bytes()).hexdigest()}
                    sources[slug]=saved;records[name]={**saved,'name':name,'path':str(target),'resolution':'local-library'};continue
            if online and downloads<max_downloads:
                try:
                    candidates=commons_images(client,name+' logo',logos=True)
                    for candidate in candidates[:3]:
                        suffix=Path(httpx.URL(candidate['url']).path).suffix.lower()
                        if suffix not in {'.png','.jpg','.jpeg','.webp'}:continue
                        target=folder/(slug+suffix);download(client,candidate['url'],target,limit=2*1024*1024)
                        probe=subprocess.run([settings.FFPROBE_PATH,'-v','error','-show_streams','-of','json',str(target)],capture_output=True,text=True,timeout=20)
                        if probe.returncode or not json.loads(probe.stdout).get('streams'):continue
                        saved={**candidate,'file':target.name,'sha256':hashlib.sha256(target.read_bytes()).hexdigest()}
                        sources[slug]=saved;records[name]={**saved,'name':name,'path':str(target),'resolution':'free-online-search'}
                        downloads+=1;break
                except (httpx.HTTPError,ValueError,OSError,subprocess.TimeoutExpired) as error:
                    events.append({'name':name,'status':'search-unavailable','error':type(error).__name__})
            if name not in records:events.append({'name':name,'status':'text-fallback'})
    staging=ledger.with_suffix('.tmp');staging.write_text(json.dumps(sources,indent=2),encoding='utf-8');staging.replace(ledger)
    return records,events
