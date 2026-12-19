"""Sample the central illustration region of the actual MP4 for near-empty shots."""
import json
import subprocess
import sys
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.config import settings

folder=ROOT/'output/f5667375-synchronized-review';movie=folder/'output/synchronized_landscape_final.mp4'
shots=json.loads((folder/'plans/editorial-shots.json').read_text());fps=24
samples={}
for shot in shots:
    for fraction in (.2,.55,.85):
        frame=round((shot['start']+shot['duration']*fraction)*fps)
        samples[frame]=shot['id']
frames=sorted(samples)
def balanced(items):
    if len(items)==1:return items[0]
    middle=len(items)//2
    return '('+balanced(items[:middle])+'+'+balanced(items[middle:])+')'
expression=balanced([f'eq(n,{frame})' for frame in frames])
chain=f"select='{expression}',crop=iw*.8:ih*.48:iw*.1:ih*.28,scale=160:90,format=rgb24"
result=subprocess.run([settings.FFMPEG_PATH,'-v','error','-threads','1','-filter_threads','1','-i',str(movie),'-vf',chain,
    '-fps_mode','vfr','-f','rawvideo','-'],capture_output=True,timeout=180)
if result.returncode:raise RuntimeError(result.stderr.decode(errors='replace'))
data=np.frombuffer(result.stdout,dtype=np.uint8).reshape(-1,90,160,3)
if len(data)!=len(frames):raise RuntimeError('Did not decode every requested visual sample')
measurements=[]
for frame,pixels in zip(frames,data):
    occupied=float(np.mean(np.mean(pixels.astype(np.float32),axis=2)<235))
    measurements.append({'shot':samples[frame],'time':frame/fps,'central_region_ink_fraction':occupied})
suspects=[m for m in measurements if m['central_region_ink_fraction']<.002]
report={'sampled_frames':len(measurements),'sampled_scenes':len(shots),'suspected_empty_samples':suspects,
    'measurements':measurements,'scope':'Central-region contrast screening on decoded video; not a semantic quality guarantee.'}
(folder/'output/visual-coverage-report.json').write_text(json.dumps(report,indent=2))
print(json.dumps({k:v for k,v in report.items() if k!='measurements'},indent=2))
