"""Install the pinned full-band 48 kHz voice model into this project."""
import hashlib
import json
from pathlib import Path
import httpx
ROOT=Path(__file__).resolve().parents[1]
folder=ROOT/'models/dpdfnet';folder.mkdir(parents=True,exist_ok=True)
name='dpdfnet2_48khz_hr.onnx';revision='dd6818d00f50c836fed43a6243ebe49116de5964'
sha='7f0575a5cec0ba4ffd8f8bd657e06d007e4ccdd955d76faab922b9d3291dc14b'
path=folder/name
url=f'https://huggingface.co/Ceva-IP/DPDFNet/resolve/{revision}/onnx/{name}'
if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest()!=sha:
    r=httpx.get(url,follow_redirects=True,timeout=120);r.raise_for_status()
    if hashlib.sha256(r.content).hexdigest()!=sha:raise RuntimeError('Studio voice model checksum failed')
    staging=path.with_suffix('.download');staging.write_bytes(r.content);staging.replace(path)
if not (folder/'LICENSE').is_file():
    r=httpx.get('https://raw.githubusercontent.com/ceva-ip/DPDFNet/main/LICENSE',follow_redirects=True,timeout=30)
    r.raise_for_status();(folder/'LICENSE').write_text(r.text,encoding='utf-8')
(folder/'source.json').write_text(json.dumps({'repo':'Ceva-IP/DPDFNet','revision':revision,
    'file':'onnx/'+name,'sha256':sha,'bytes':path.stat().st_size,'license':'Apache-2.0'},indent=2),encoding='utf-8')
print('Studio voice model verified locally')
