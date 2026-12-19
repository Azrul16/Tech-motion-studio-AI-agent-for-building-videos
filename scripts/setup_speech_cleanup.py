"""Install the tiny, pinned MIT speech-denoising model into the project."""
import hashlib
import json
from pathlib import Path
import sys
import httpx
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.audio.speech_cleanup import MODEL_SHA256
folder=ROOT/'models/gtcrn';folder.mkdir(parents=True,exist_ok=True)
model=folder/'gtcrn_simple.onnx'
base='https://raw.githubusercontent.com/Xiaobin-Rong/gtcrn/502ebfab64da7c4a9af78dcb9c6ceef1ebb01c73/'
if not model.is_file() or hashlib.sha256(model.read_bytes()).hexdigest()!=MODEL_SHA256:
    response=httpx.get(base+'stream/onnx_models/gtcrn_simple.onnx',follow_redirects=True,timeout=60)
    response.raise_for_status()
    if hashlib.sha256(response.content).hexdigest()!=MODEL_SHA256:raise RuntimeError('Speech model checksum mismatch')
    staging=model.with_suffix('.download');staging.write_bytes(response.content);staging.replace(model)
if not (folder/'LICENSE').is_file():
    response=httpx.get(base+'LICENSE',follow_redirects=True,timeout=30);response.raise_for_status()
    (folder/'LICENSE').write_text(response.text,encoding='utf-8')
(folder/'source.json').write_text(json.dumps({'repo':'Xiaobin-Rong/gtcrn',
    'commit':'502ebfab64da7c4a9af78dcb9c6ceef1ebb01c73',
    'url':base+'stream/onnx_models/gtcrn_simple.onnx','sha256':MODEL_SHA256,
    'bytes':model.stat().st_size,'license':'MIT'},indent=2),encoding='utf-8')
print('Local neural speech cleanup model verified')
