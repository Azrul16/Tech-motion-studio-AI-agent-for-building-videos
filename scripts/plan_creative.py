"""Cancellable local creative-direction worker, owned by the renderer job."""
import json
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from backend.renderer_client.creative_director import enrich
from backend.director.script_analysis import analyze_script
from backend.renderer_client.editorial import plan_shots

def replan_shots(shots,analysis,script):
    if any(shot.get('spoken_words') for shot in shots):
        from backend.renderer_client.semantic_direction import direct_shot
        from backend.alignment.spoken_timeline import attach_cues
        from backend.renderer_client.editorial import apply_variety
        for shot in shots:
            profile={**shot['story'],**{k:analysis[k] for k in ('subject','brand_entities','keywords') if k in analysis}}
            shot.update(direct_shot(shot['narration'],shot['narration'],profile),story=profile)
            attach_cues(shot)
        apply_variety(shots)
    else:
        clauses=[]
        for shot in shots:
            text=shot['semantic']['source_text']
            if clauses and clauses[-1]['text']==text and clauses[-1]['end_frame']==shot['start_frame']:
                clauses[-1]['end_frame']=shot['end_frame']
            else:clauses.append({'text':text,'start_frame':shot['start_frame'],'end_frame':shot['end_frame']})
        fps=round(shots[-1]['end_frame']/(shots[-1]['start']+shots[-1]['duration']))
        shots=plan_shots(clauses,fps,script,analysis=analysis)
    return shots


if __name__=='__main__':
    path=Path(sys.argv[1]).resolve()
    if not path.is_relative_to(ROOT):raise ValueError('Plan must stay inside this project')
    shots=json.loads(path.read_text(encoding='utf-8'))
    script=' '.join(s['narration'] for s in shots)
    analysis=analyze_script(script)
    path.with_name('script-analysis.json').write_text(json.dumps(analysis,indent=2,ensure_ascii=False),encoding='utf-8')
    shots=replan_shots(shots,analysis,script)
    enrich(shots,path.with_name('creative-direction-report.json'))
    staging=path.with_suffix('.creative.tmp')
    staging.write_text(json.dumps(shots,indent=2,ensure_ascii=False),encoding='utf-8');staging.replace(path)
