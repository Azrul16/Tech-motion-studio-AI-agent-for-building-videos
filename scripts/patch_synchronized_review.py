"""Render revised device shots once, then replace their exact frame ranges in the review."""
import copy
import json
import math
import shutil
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.config import settings
from backend.renderer_client.hyperframes_composer import build_composition
from backend.renderer_client.hyperframes import configure_environment
from backend.renderer_client.native import NativeRenderer
from backend.alignment.spoken_timeline import attach_cues
from backend.transcription.whisper import ASRWord,ASRSegment,TranscriptionResult


def main():
    folder=ROOT/'output/f5667375-synchronized-review';patch=folder/'device-review-patch';patch.mkdir(exist_ok=True)
    shots=json.loads((folder/'plans/editorial-shots.json').read_text());fps=24
    selected=[s for s in shots if s['graphic']=='device-stage' or s is shots[-1]]
    offset=0;patch_shots=[];windows=[];words=[]
    for original in selected:
        shot=copy.deepcopy(original);length=shot['end_frame']-shot['start_frame'];shift=offset/fps-shot['start']
        windows.append({'source_start':shot['start_frame'],'source_end':shot['end_frame'],'patch_start':offset,'patch_end':offset+length})
        shot.update(start_frame=offset,end_frame=offset+length,start=offset/fps)
        for word in shot['spoken_words']:
            word.update(start=word['start']+shift,end=word['end']+shift,text=word['text'].strip('*_`'))
            words.append(ASRWord(word['text'],word['start'],word['end'],word.get('confidence',.9)))
        attach_cues(shot);patch_shots.append(shot);offset+=length
    duration=offset/fps;renderer=NativeRenderer();configure_environment()
    audio=patch/'patch-audio.wav';mix=folder/'audio/final_sound_mix.wav'
    filters='[0:a]asplit='+str(len(windows))+''.join(f'[s{i}]' for i in range(len(windows)))+';'
    filters+=';'.join(f'[s{i}]atrim=start={w["source_start"]/fps}:end={w["source_end"]/fps},asetpts=PTS-STARTPTS[p{i}]' for i,w in enumerate(windows))+';'
    filters+=''.join(f'[p{i}]' for i in range(len(windows)))+f'concat=n={len(windows)}:v=0:a=1[a]'
    renderer._run([settings.FFMPEG_PATH,'-v','error','-y','-i',mix,'-filter_complex',filters,'-map','[a]',audio],ROOT,patch/'audio.log')
    transcript=TranscriptionResult('en',1,[ASRSegment(words[0].start,words[-1].end,' '.join(w.word for w in words),.9,words)],duration,'reused-clock','int8')
    build_composition(patch,patch_shots,1280,720,fps,duration,narration=audio,caption_transcription=transcript)
    (patch/'windows.json').write_text(json.dumps(windows,indent=2))
    cli=settings.PROJECT_ROOT/'tools/node_modules/hyperframes/dist/cli.js'
    renderer._run([settings.RUNTIME_DIR/'node/node.exe',cli,'check',patch,'--json'],ROOT,patch/'check.log',timeout=900)
    renderer._run([settings.RUNTIME_DIR/'node/node.exe',cli,'render',patch,'--output',patch/'patch.mp4',
        '--fps',str(fps),'--quality','draft','--workers','1','--low-memory-mode'],ROOT,patch/'render.log',timeout=1800)
    print('PATCH_RENDER_READY',flush=True)


if __name__=='__main__':main()
