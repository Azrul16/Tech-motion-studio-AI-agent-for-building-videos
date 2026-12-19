"""Build a motion-design review composition using the user's existing test narration."""
import json
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.config import settings
from backend.renderer_client.editorial import plan_shots
from backend.renderer_client.hyperframes_composer import build_composition

ROOT = settings.PROJECT_ROOT
destination = ROOT/'output/editorial-preview'
text = (ROOT/'test-data/test2.txt').read_text(encoding='utf-8')
scenes = [
 {'text':'How does a question become an answer?', 'start_frame':0,'end_frame':120},
 {'text':'Language breaks into tokens', 'start_frame':120,'end_frame':240},
 {'text':'Numerical representations form an embedding matrix', 'start_frame':240,'end_frame':360},
 {'text':'Attention connects the context', 'start_frame':360,'end_frame':480},
 {'text':'Computing power drives the process', 'start_frame':480,'end_frame':600},
 {'text':'One token. Then the next.', 'start_frame':600,'end_frame':720},
]
shots = plan_shots(scenes,30,text)
source = {'title':'NASA NCCS Supercomputer (illustrative computing B-roll)',
          'creator':'NASA/GSFC · Jamal Smith / Chris Smith', 'license':'public domain',
          'source':'https://science.nasa.gov/svs/nccs-video-files/',
          'license_url':'https://science.nasa.gov/svs/svs-faq/'}
shots[0]['media'] = {**source, 'path':str(ROOT/'assets/media/nasa-supercomputer.mov'),'kind':'video'}
shots[4]['media'] = {**source, 'path':str(ROOT/'assets/media/nasa-supercomputer.jpg'),'kind':'image'}
shots[5]['graphic'] = 'layers'
build_composition(destination,shots,1280,720,30,24)
(destination/'assets/sources.json').write_text(json.dumps([source],indent=2),encoding='utf-8')
(destination/'REVIEW.md').write_text('Review entry, middle and exit frames for every shot; verify motion and media before delivery.\n',encoding='utf-8')
print(destination)
