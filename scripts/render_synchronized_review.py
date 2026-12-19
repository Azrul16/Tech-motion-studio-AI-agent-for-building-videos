"""Verify speech-driven timing and render the real supplied narration, without re-running ASR."""
import argparse
import json
import shutil
import sys
from pathlib import Path
from types import SimpleNamespace
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.config import settings
from backend.audio.processing import get_audio_info
from backend.audio.sound_design import create_sound_mix
from backend.transcription.whisper import load_transcription
from backend.alignment.caption_words import align_caption_words
from backend.alignment.spoken_timeline import spoken_scenes,sync_report
from backend.renderer_client.editorial import plan_shots
from backend.renderer_client.hyperframes import resolve_visual_plan,configure_environment
from backend.renderer_client.hyperframes_composer import build_composition
from backend.renderer_client.native import NativeRenderer
from backend.media.asset_catalog import build_catalog


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--project',required=True);parser.add_argument('--render',action='store_true');args=parser.parse_args()
    source=(settings.PROJECTS_DIR/args.project).resolve()
    if source.parent!=settings.PROJECTS_DIR.resolve():raise ValueError('Invalid project')
    folder=ROOT/'output'/f'{args.project}-synchronized-review';folder.mkdir(exist_ok=True)
    for name in ('audio','media','plans','output'):(folder/name).mkdir(exist_ok=True)
    script=(source/'input/script.txt').read_text(encoding='utf-8');voice=source/'audio/mix.wav'
    duration=get_audio_info(voice).duration;fps=24
    transcription,alignment=align_caption_words(script,load_transcription(source/'transcription/transcription.json'))
    scenes=spoken_scenes(transcription,alignment,fps,duration)
    old_analysis=ROOT/'output'/f'{args.project}-blueprint-review/plans/script-analysis.json'
    analysis=json.loads(old_analysis.read_text(encoding='utf-8')) if old_analysis.exists() else None
    shots=plan_shots(scenes,fps,script,analysis=analysis)
    context=SimpleNamespace(project_dir=folder,script=script,settings={'auto_media':False,'creative_direction':False,
        'music_provider':'uploaded','enable_music':True})
    score=source/'audio/ace-music.wav';upload=folder/'media/upload-review-instrumental.wav'
    if score.exists() and not upload.exists():shutil.copy2(score,upload)
    resolve_visual_plan(context,shots,fps,build_catalog(),lambda message,*_:print(message,flush=True))
    audit=sync_report(shots,fps,duration)
    (folder/'output/synchronization-report.json').write_text(json.dumps(audit,indent=2),encoding='utf-8')
    (folder/'plans/editorial-shots.json').write_text(json.dumps(shots,indent=2,ensure_ascii=False),encoding='utf-8')
    (folder/'output/shared-word-clock.json').write_text(json.dumps(alignment,indent=2,ensure_ascii=False),encoding='utf-8')
    if audit['errors']:raise ValueError(audit)
    mix=create_sound_mix(folder,voice,duration,shots,music=score.exists(),generated_music=score if score.exists() else None,
        voice_regions=None)
    for orientation,w,h in [('landscape',1280,720),('portrait',720,1280)]:
        build_composition(folder/orientation,shots,w,h,fps,scenes[-1]['end_frame']/fps,
            narration=mix,caption_transcription=transcription)
    print(json.dumps(audit),flush=True)
    if args.render:
        configure_environment();renderer=NativeRenderer();movie=folder/'output/synchronized_landscape_preview.mp4'
        renderer._run([settings.RUNTIME_DIR/'node/node.exe',settings.PROJECT_ROOT/'tools/node_modules/hyperframes/dist/cli.js',
            'check',folder/'landscape','--json'],ROOT,folder/'output/visual-check.log',timeout=900)
        renderer._run([settings.RUNTIME_DIR/'node/node.exe',settings.PROJECT_ROOT/'tools/node_modules/hyperframes/dist/cli.js',
            'render',folder/'landscape','--output',movie,'--fps',str(fps),'--quality','draft','--workers','1',
            '--low-memory-mode','--frames-cache-dir',settings.CACHE_DIR/'hyperframes/frames'],ROOT,folder/'output/render.log',timeout=7200)
        validation=renderer.validate_output(movie,1280,720,fps,duration)
        (folder/'output/export-validation.json').write_text(json.dumps(validation,indent=2),encoding='utf-8')
        if not validation['valid']:raise ValueError(validation)
        shutil.copy2(movie,source/'output'/movie.name)
        print('SYNCHRONIZED_MOVIE_READY '+str(movie),flush=True)

if __name__=='__main__':main()
