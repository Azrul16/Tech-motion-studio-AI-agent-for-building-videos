"""Rebuild a supplied project's visual preview with its real aligned narration."""
import argparse
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.renderer_client.editorial import plan_shots
from backend.renderer_client.hyperframes_composer import build_composition
from backend.media.library import acquire_media
from backend.config import settings
from backend.transcription.whisper import load_transcription
from backend.alignment.caption_words import align_caption_words
from backend.renderer_client.creative_director import validate_decision

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--project',required=True)
    parser.add_argument('--build',action='store_true');args=parser.parse_args()
    project=(settings.PROJECTS_DIR/args.project).resolve()
    if project.parent!=settings.PROJECTS_DIR.resolve():raise ValueError('Invalid project')
    script=(project/'input/script.txt').read_text(encoding='utf-8')
    source=next(project.glob('output/render-*/scenes.json'))
    data=json.loads(source.read_text(encoding='utf-8'));fps=data['fps']
    destination=ROOT/'output'/f'{args.project}-creative-preview';destination.mkdir(exist_ok=True)
    plan=destination/'shot-plan.json'
    if not args.build:
        shots=plan_shots(data['scenes'],fps,script)
        plan.write_text(json.dumps(shots,indent=2,ensure_ascii=False),encoding='utf-8')
        print(f'{len(shots)} narration-grounded shots prepared: {plan}',flush=True)
    else:
        previous={s['id']:s for s in json.loads(plan.read_text(encoding='utf-8'))}
        shots=plan_shots(data['scenes'],fps,script)
        for shot in shots:
            old=previous.get(shot['id'],{})
            if old.get('semantic',{}).get('provenance','').startswith('local Ollama'):
                validate_decision(shot,{'id':shot['id'],'family':old['graphic'],'title':old['headline'],
                    'labels':old['semantic']['labels'],'intent':old['semantic']['intent']})
        # Read the user's approved local B-roll library, avoiding repeated assets.
        media_workspace=destination/'media-workspace';media_workspace.mkdir(exist_ok=True)
        acquire_media(media_workspace,shots,enabled=True,max_downloads=6,
            callback=lambda message:print(message,flush=True))
        duration=data['scenes'][-1]['end_frame']/fps
        audio=project/'audio/final_sound_mix.wav'
        if not audio.exists():audio=project/'audio/mix.wav'
        transcription=load_transcription(project/'transcription/transcription.json')
        transcription,_=align_caption_words(script,transcription)
        for orientation,w,h in [('landscape',1280,720),('portrait',720,1280)]:
            build_composition(destination/orientation,shots,w,h,fps,duration,narration=audio if audio.exists() else None,caption_transcription=transcription)
        print(f'Editable creative preview ready: {destination}',flush=True)

if __name__=='__main__':main()
