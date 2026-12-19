"""Cache source-attributed brand artwork locally; never fetch at render time."""
import concurrent.futures
import hashlib
import json
from pathlib import Path
import sys
import httpx

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.renderer_client.semantic_direction import ENTITIES

def main():
    folder=ROOT/'assets/topic-icons';folder.mkdir(exist_ok=True)
    revision='16.3.0'  # Reviewed release; no GitHub API/auth dependency.
    def fetch(slug):
        url=f'https://raw.githubusercontent.com/simple-icons/simple-icons/{revision}/icons/{slug}.svg'
        if slug=='flutter':url='https://flutter.dev/assets/icon_flutter.817b4a56b047d0d36b338dd9ffd44dbd.svg'
        try:
            response=httpx.get(url,timeout=25,follow_redirects=True);response.raise_for_status()
            data=response.content
            if b'<svg' not in data or len(data)>100000:raise ValueError('Not a small SVG')
            (folder/f'{slug}.svg').write_bytes(data)
            return slug,dict(file=f'{slug}.svg',url=url,sha256=hashlib.sha256(data).hexdigest(),
                license='Flutter brand artwork; Google trademark terms' if slug=='flutter' else 'Simple Icons CC0; underlying trademarks remain with their owners',
                source='https://flutter.dev/brand' if slug=='flutter' else 'https://github.com/simple-icons/simple-icons',revision=None if slug=='flutter' else revision)
        except (httpx.HTTPError,ValueError) as error:
            print(f'{slug}: unavailable ({type(error).__name__}); use its name, never a fabricated mark',flush=True)
            return slug,None
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
        records={slug:record for slug,record in pool.map(fetch,sorted({slug for _,slug in ENTITIES.values()})) if record}
    ledger=folder/'sources.json'
    existing=json.loads(ledger.read_text(encoding='utf-8')) if ledger.exists() else {}
    ledger.write_text(json.dumps({**existing,**records},indent=2),encoding='utf-8')
    print(f'{len(records)} attributed local topic icons ready')

if __name__=='__main__':main()
