"""Move only wheel cache entries written during this task's core install off C:."""
import importlib.metadata
import json
import os
from pathlib import Path
import shutil
import zipfile

root = Path(__file__).resolve().parents[1]
cache = (Path(os.environ['LOCALAPPDATA']) / 'pip/Cache').resolve()
target = (root / '.cache/pip').resolve()
log = root / 'logs/localization/pip-install.log'
start = log.stat().st_ctime
end = log.stat().st_mtime + 1
names = {d.metadata['Name'].lower().replace('_', '-') for d in importlib.metadata.distributions()}
moved = []
for body in cache.rglob('*.body'):
    if not start <= body.stat().st_mtime <= end:
        continue
    try:
        with zipfile.ZipFile(body) as wheel:
            metadata = next(n for n in wheel.namelist() if n.endswith('.dist-info/METADATA'))
            text = wheel.read(metadata).decode('utf-8')
            name = next(line[6:] for line in text.splitlines() if line.startswith('Name: '))
            if name.lower().replace('_', '-') not in names:
                continue
    except (zipfile.BadZipFile, StopIteration, UnicodeError):
        continue
    for source in [body, body.with_suffix('')]:
        if not source.exists():
            continue
        source = source.resolve()
        destination = (target / source.relative_to(cache)).resolve()
        if not source.is_relative_to(cache) or not destination.is_relative_to(target):
            raise RuntimeError('Cache containment check failed')
        destination.parent.mkdir(parents=True, exist_ok=True)
        size = source.stat().st_size
        if destination.exists():
            continue
        shutil.move(str(source), str(destination))
        moved.append({'name': name, 'bytes': size, 'source': str(source), 'destination': str(destination)})
report = {'files': moved, 'bytes_relocated': sum(i['bytes'] for i in moved)}
(root / 'logs/localization/cache-relocation.json').write_text(json.dumps(report, indent=2), encoding='utf-8')
print('Relocated', len(moved), 'new project wheel-cache files;', report['bytes_relocated'], 'bytes off C:')
