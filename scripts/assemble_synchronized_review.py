"""Replace revised scene ranges without altering the full narration's clock."""
import json
import math
import shutil
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.config import settings
from backend.renderer_client.native import NativeRenderer

folder=ROOT/'output/f5667375-synchronized-review';patch=folder/'device-review-patch';fps=24
windows=json.loads((patch/'windows.json').read_text());audit=json.loads((folder/'output/synchronization-report.json').read_text())
base=folder/'output/synchronized_landscape_preview.mp4';target=folder/'output/synchronized_landscape_final.mp4'
total=math.ceil(audit['audio_duration']*fps);commands=[];labels=[];cursor=0
for window in windows:
    if window['source_start']>cursor:
        label=f'v{len(labels)}';commands.append(f'[0:v]trim=start_frame={cursor}:end_frame={window["source_start"]},setpts=PTS-STARTPTS[{label}]');labels.append(label)
    label=f'v{len(labels)}';commands.append(f'[1:v]trim=start_frame={window["patch_start"]}:end_frame={window["patch_end"]},setpts=PTS-STARTPTS[{label}]');labels.append(label)
    cursor=window['source_end']
if cursor<total:
    label=f'v{len(labels)}';commands.append(f'[0:v]trim=start_frame={cursor}:end_frame={total},setpts=PTS-STARTPTS[{label}]');labels.append(label)
commands.append(''.join(f'[{name}]' for name in labels)+f'concat=n={len(labels)}:v=1:a=0[v]')
renderer=NativeRenderer()
renderer._run([settings.FFMPEG_PATH,'-v','error','-y','-i',base,'-i',patch/'patch.mp4',
    '-filter_complex',';'.join(commands),'-map','[v]','-map','0:a:0','-r',str(fps),
    '-c:v','libx264','-preset','veryfast','-crf','20','-threads','2','-pix_fmt','yuv420p',
    '-c:a','copy','-movflags','+faststart',target],ROOT,folder/'output/assembly.log',timeout=900)
validation=renderer.validate_output(target,1280,720,fps,audit['audio_duration'])
(folder/'output/final-validation.json').write_text(json.dumps(validation,indent=2))
if not validation['valid']:raise ValueError(validation)
shutil.copy2(target,ROOT/'projects/f5667375/output'/target.name)
print('SYNCHRONIZED_FINAL_READY '+str(target),flush=True)
