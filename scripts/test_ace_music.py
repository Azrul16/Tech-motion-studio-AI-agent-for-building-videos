"""Generate a real ten-second instrument-only test in an isolated process."""
import json
from pathlib import Path
import sys
import argparse
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from backend.renderer_client.native import NativeRenderer
from backend.audio.ace_step import SOURCE_COMMIT,score_brief,ensure_music_cache

parser=argparse.ArgumentParser()
parser.add_argument('--duration',type=float,default=10)
parser.add_argument('--script',type=Path)
parser.add_argument('--output-dir',type=Path,default=ROOT/'output/ace-music-test')
args=parser.parse_args()
folder=args.output_dir.resolve()
if not folder.is_relative_to(ROOT):raise ValueError('Music test output must stay inside this project')
folder.mkdir(parents=True,exist_ok=True)
request=folder/'request.json'
script=args.script.read_text(encoding='utf-8') if args.script else 'An explainer about artificial intelligence and neural networks.'
brief=score_brief(script,seed=42,duration=args.duration)
request.write_text(json.dumps({'prompt':brief['prompt'],'brief':brief,'bpm':brief['bpm'],'key_scale':brief['key_scale'],
    'duration':args.duration,'seed':42,'output':str(folder/'ace-music.wav'),'cache_key':'real-generation-test',
    'source_commit':SOURCE_COMMIT}),encoding='utf-8')
ensure_music_cache(NativeRenderer(),request,folder/'cache-build.log')
NativeRenderer()._run([ROOT/'.tools/ace-venv/Scripts/python.exe',ROOT/'scripts/ace_worker.py',request],
    ROOT,folder/'worker.log',timeout=3600)
(ROOT/'models/ace-step/validation.json').write_text(json.dumps({'source_commit':SOURCE_COMMIT,
    'model_revision':json.loads((ROOT/'models/ace-step/model-source.json').read_text())['revision'],
    'verified_sample':str(folder/'ace-music.wav'),'duration':args.duration}),encoding='utf-8')
print((folder/'ace-music.json').read_text())
