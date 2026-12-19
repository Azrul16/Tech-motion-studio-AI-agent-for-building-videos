"""Build a real blueprint and editable review from an existing script/audio pair."""
import argparse
import json
import sys
from pathlib import Path
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.config import settings
from backend.renderer_client.native import NativeRenderer
from backend.renderer_client.hyperframes import prepare_visual_plan,resolve_visual_plan
from backend.media.asset_catalog import build_catalog
from backend.renderer_client.hyperframes_composer import build_composition
from backend.transcription.whisper import load_transcription
from backend.alignment.caption_words import align_caption_words
from backend.renderer_client.editorial import plan_shots
from backend.renderer_client.creative_director import validate_decision

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--project',required=True);parser.add_argument('--offline',action='store_true');parser.add_argument('--refresh',action='store_true');args=parser.parse_args()
    source=(settings.PROJECTS_DIR/args.project).resolve()
    if source.parent!=settings.PROJECTS_DIR.resolve():raise ValueError('Invalid project')
    folder=ROOT/'output'/f'{args.project}-blueprint-review';folder.mkdir(exist_ok=True)
    for name in ('media','plans','output','audio'):(folder/name).mkdir(exist_ok=True)
    data=json.loads(next(source.glob('output/render-*/scenes.json')).read_text(encoding='utf-8'))
    script=(source/'input/script.txt').read_text(encoding='utf-8')
    context=SimpleNamespace(project_dir=folder,script=script,settings={'creative_direction':not args.offline,
        'auto_media':not args.offline,'enable_music':True,'music_provider':'ace_step'})
    if args.refresh:
        old={s['id']:s for s in json.loads((folder/'plans/editorial-shots.json').read_text(encoding='utf-8'))}
        analysis_file=folder/'plans/script-analysis.json'
        analysis=json.loads(analysis_file.read_text(encoding='utf-8')) if analysis_file.exists() else None
        shots=plan_shots(data['scenes'],data['fps'],script,analysis=analysis)
        for shot in shots:
            previous=old.get(shot['id'],{})
            if previous.get('semantic',{}).get('provenance','').startswith('local Ollama'):
                validate_decision(shot,{'id':shot['id'],'family':previous['graphic'],'title':previous['headline'],
                    'labels':previous['semantic']['labels'],'intent':previous['semantic']['intent']})
        resolve_visual_plan(context,shots,data['fps'],build_catalog(),lambda message,*_:print(message,flush=True))
        (folder/'plans/editorial-shots.json').write_text(json.dumps(shots,indent=2,ensure_ascii=False),encoding='utf-8')
    else:shots=prepare_visual_plan(NativeRenderer(),context,data['scenes'],data['fps'],lambda message,*_:print(message,flush=True))
    transcription,_=align_caption_words(script,load_transcription(source/'transcription/transcription.json'))
    # Existing audio is reused for visual review; no claim of a fresh soundtrack here.
    audio=source/'audio/final_sound_mix.wav'
    for orientation,w,h in [('landscape',1280,720),('portrait',720,1280)]:
        build_composition(folder/orientation,shots,w,h,data['fps'],data['scenes'][-1]['end_frame']/data['fps'],
            narration=audio if audio.exists() else None,caption_transcription=transcription)
    print('BLUEPRINT_WORKFLOW_READY '+str(folder),flush=True)

if __name__=='__main__':main()
