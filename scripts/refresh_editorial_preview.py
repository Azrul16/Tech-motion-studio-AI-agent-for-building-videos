"""Build reviewable landscape/portrait projects from a previously transcribed project."""
import argparse
import json
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.config import settings
from backend.renderer_client.editorial import plan_shots
from backend.renderer_client.hyperframes_composer import build_composition
from backend.media.library import acquire_media
from backend.audio.processing import enhance_voice,normalize_loudness,get_audio_info,measure_loudness
from backend.audio.sound_design import create_sound_mix
from backend.audio.ace_step import prepare_music
from backend.renderer_client.native import NativeRenderer
from types import SimpleNamespace
import uuid
from backend.transcription.whisper import load_transcription
from backend.alignment.caption_words import align_caption_words


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--project',default='3475cc3f')
    args=parser.parse_args()
    project=(settings.PROJECTS_DIR/args.project).resolve()
    if project.parent!=settings.PROJECTS_DIR.resolve():raise ValueError('Invalid project')
    data=json.loads((project/'output/render-landscape/scenes.json').read_text(encoding='utf-8'))
    shots=acquire_media(project,plan_shots(data['scenes'],30,data['topic_text']),max_downloads=8,
                        callback=lambda message:print(message,flush=True))
    manifest=json.loads((project/'audio/manifest.json').read_text(encoding='utf-8'))
    original=project/'audio'/manifest['stored_filename']
    voice=project/'output/voice_enhanced.wav'
    if not voice.exists() or voice.stat().st_mtime<original.stat().st_mtime:
        enhance_voice(original,project/'audio/voice-preview-clean.wav')
        normalize_loudness(project/'audio/voice-preview-clean.wav',voice,target_lufs=-16,target_tp=-1.5)
    duration=get_audio_info(voice).duration
    context=SimpleNamespace(project_dir=project,script=data['topic_text'],job_id=str(uuid.uuid4()),settings={'music_provider':'ace_step'})
    score=prepare_music(NativeRenderer(),context,duration,lambda message,*_:print(message,flush=True))
    sound=create_sound_mix(project,voice,duration,shots,generated_music=score)
    transcription,report=align_caption_words(data['topic_text'],load_transcription(project/'transcription/transcription.json'))
    for name,width,height in [('test2-hyperframes',1280,720),('test2-hyperframes-portrait',720,1280)]:
        root=settings.OUTPUT_DIR/name
        build_composition(root,shots,width,height,30,shots[-1]['end_frame']/30,narration=sound,caption_transcription=transcription)
        (root/'caption-alignment-report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
        media=[s[k] for s in shots for k in ('media','background_media') if s.get(k)]
        (root/'assets/sources.json').write_text(json.dumps(media,ensure_ascii=False,indent=2),encoding='utf-8')
        print('PREVIEW_READY',root,flush=True)
    print('Voice measurements:',measure_loudness(voice),'duration:',duration,flush=True)


if __name__=='__main__':main()
