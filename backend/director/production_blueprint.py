"""Production contract shared by asset acquisition, HyperFrames and the sound mix."""
import hashlib
import json
import re
import html
from pathlib import Path
from ..renderer_client.editorial import keywords
from ..renderer_client.semantic_direction import ENTITIES,DATE


def build_blueprint(script,shots,fps,options=None):
    options=options or {};requirements={};scenes=[]
    def request(kind,name,shot_id,**details):
        key=kind+':'+name.casefold()
        if key not in requirements:
            requirements[key]={'id':hashlib.sha256(key.encode()).hexdigest()[:12],
                'type':kind,'name':name,'scenes':[],'status':'planned',**details}
        if shot_id not in requirements[key]['scenes']:requirements[key]['scenes'].append(shot_id)
        return requirements[key]['id']
    all_entities=[]
    for shot in shots:
        semantic=shot.get('semantic',{});sid=shot['id'];assets=[]
        names=list(dict.fromkeys([semantic.get('subject')]+semantic.get('entities',[])))
        names=[n for n in names if n and (n in ENTITIES or n in shot.get('story',{}).get('brand_entities',[]))]
        for name in names:
            if name not in all_entities:all_entities.append(name)
            assets.append(request('logo',name,sid,query=name+' logo',fallback='Use the exact name; never fabricate a brand mark'))
        if shot.get('kind') in {'footage','image'}:
            assets.append(request('broll' if shot['kind']=='footage' else 'image',shot['query'],sid,
                query=shot['query'],fallback='Original narration-related motion graphic'))
        assets.append(request('animation',shot['graphic'],sid,local_generator=shot['graphic']))
        if semantic.get('date'):
            assets.append(request('date',semantic['date'],sid,value=semantic['date'],year=semantic.get('year'),
                local_generator=shot.get('production',{}).get('motion_recipe',{}).get('content','ceramic-odometer'),source_text=semantic.get('source_text')))
        if semantic.get('chart_data'):
            assets.append(request('graph',sid,sid,data=semantic['chart_data'],local_generator='data-chart'))
        event='date-roll' if shot['graphic']=='milestone' else 'code-edit' if shot['graphic']=='code-change' else 'camera-transition' if shot['kind']!='graphic' else 'graphic-reveal'
        family='c02_tactile_clicks' if event=='date-roll' else 'c04_data_ticks' if event=='code-edit' else 'c01_transitions' if event=='camera-transition' else 'c03_ui_pops'
        effect_id=request('sound_effect',family,sid,query=event,local_family=family)
        assets.append(effect_id)
        camera=shot.get('camera','dolly-in')
        transition='perspective-settle' if camera in {'orbit-left','overhead-dive'} else 'directional-reveal' if camera=='truck-right' else 'depth-reveal'
        shot['production']={**shot.get('production',{}),'transition':transition,'effect_event':event,'effect_family':family,
            'camera_angle':'overhead' if camera=='overhead-dive' else 'three-quarter' if camera=='orbit-left' else 'eye-level',
            'camera_movement':camera,'asset_requests':assets}
        scenes.append({'id':sid,'start_frame':shot['start_frame'],'end_frame':shot['end_frame'],
            'timing_source':shot.get('timing_source','legacy-scene-timing'),'visual_cues':shot.get('visual_cues',{}),
            'narration':shot['narration'],'keywords':shot.get('keywords',[]),
            'intent':semantic.get('intent',shot['narration']),'objects':semantic.get('labels',[]),
            'graphic':shot['graphic'],'date':semantic.get('date'),'chart_data':semantic.get('chart_data',[]),
            **shot['production']})
    request('music','Script-conditioned instrumental','whole-film',provider=options.get('music_provider','ace_step'),
        enabled=options.get('enable_music',True),duck_under_speech_db=8)
    return {'version':1,'status':'planned','input_digest':hashlib.sha256(script.encode()).hexdigest(),
        'subject':shots[0].get('semantic',{}).get('subject') if shots else None,
        'keywords':(shots[0].get('story',{}).get('keywords') if shots else None) or keywords(script,24),'entities':all_entities,
        'dates':list(dict.fromkeys(m.group(0) for m in DATE.finditer(script))),
        'fps':fps,'duration':shots[-1]['end_frame']/fps if shots else 0,
        'stage_order':['script-analysis','scene-blueprint','local-asset-search','free-online-search',
            'asset-validation','original-music','hyperframes-composition','scene-effects-and-ducking','subtitles','export-validation'],
        'requirements':list(requirements.values()),'scenes':scenes,
        'rules':{'images_single_use':True,'no_invented_chart_values':True,'no_fabricated_brand_marks':True,
            'network_during_render':False,'paid_providers':False}}


def resolve_blueprint(blueprint,shots,catalog,artwork):
    by_id={s['id']:s for s in shots}
    for item in blueprint['requirements']:
        kind=item['type'];records=[]
        if kind=='logo':
            record=artwork.get(item['name'])
            if record:records=[record]
            else:item.update(status='text-fallback',reason='No verified reusable brand artwork found')
        elif kind in {'broll','image'}:
            records=[by_id[s]['media'] for s in item['scenes'] if by_id[s].get('media')]
            if not records:item.update(status='generated-fallback',reason='No suitable licensed footage/image; original graphic planned')
        elif kind=='sound_effect':
            records=[{'path':e['path'],'source':'user asset library'} for e in catalog['entries']
                if e['role']=='sound_effect' and Path(e['path']).name.startswith(item['local_family'])]
            if records:
                for sid in item['scenes']:by_id[sid]['production']['effect_assets']=[r['path'] for r in records]
            else:item.update(status='unresolved',reason='No local sound effect matched; scene can remain silent')
        elif kind in {'date','graph','animation'}:
            item.update(status='generated-locally')
            patterns={'milestone':r'odometer|split.flap|calendar','code-change':r'code|refactor',
                'network':r'packet|flow','layers':r'compiler|gpu|stack','metric-chart':r'benchmark|curve|chart'}
            pattern=patterns.get(item.get('local_generator'))
            if pattern:item['style_references']=[e['relative'] for e in catalog['entries'] if e['role'] in {'motion_reference','reference'} and re.search(pattern,e['title'],re.I)][:3]
        elif kind=='music':item.update(status='pending-generation' if item.get('enabled') else 'disabled')
        if records:item.update(status='resolved',assets=records)
    blueprint['status']='assets-resolved'
    blueprint['coverage']={state:sum(r['status']==state for r in blueprint['requirements'])
        for state in sorted({r['status'] for r in blueprint['requirements']})}
    return blueprint


def save_blueprint(project,blueprint):
    folder=Path(project)/'plans';folder.mkdir(exist_ok=True)
    target=folder/'production-blueprint.json';staging=target.with_suffix('.tmp')
    staging.write_text(json.dumps(blueprint,indent=2,ensure_ascii=False),encoding='utf-8');staging.replace(target)
    output=Path(project)/'output';output.mkdir(exist_ok=True)
    (output/'production-blueprint.json').write_text(json.dumps(blueprint,indent=2,ensure_ascii=False),encoding='utf-8')
    esc=lambda value:html.escape(str(value),quote=True)
    requirements=''.join('<tr><td>'+esc(r['type'])+'</td><td>'+esc(r['name'])+'</td><td>'+esc(r['status'])+'</td><td>'+esc(r.get('reason',''))+'</td></tr>' for r in blueprint['requirements'])
    scenes=''.join('<tr><td>'+esc(round(s['start_frame']/blueprint['fps'],2))+'s</td><td>'+esc(s['narration'])+'</td><td>'+esc(s['graphic'])+'</td><td>'+esc(s['camera_angle']+' · '+s['camera_movement'])+'</td><td>'+esc(s.get('motion_recipe',{}).get('content',s['transition']))+'</td></tr>' for s in blueprint['scenes'])
    document='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width"><title>Video production blueprint</title><style>body{font:16px system-ui;color:#172033;background:#f5f7fa;max-width:1200px;margin:35px auto;padding:20px}table{border-collapse:collapse;width:100%;background:white;margin:24px 0}th,td{text-align:left;padding:12px;vertical-align:top;border-bottom:1px solid #dbe2ea}th{background:#e6edf7}h1{font-size:30px}td:first-child{white-space:nowrap}p{line-height:1.6}</style>'''
    document+='<h1>'+esc(blueprint.get('subject') or 'Video')+' — production blueprint</h1><p>'+esc(blueprint['status'])+' · '+str(len(blueprint['scenes']))+' scenes · '+esc(round(blueprint['duration'],2))+' seconds</p><p>Keywords: '+esc(', '.join(blueprint['keywords']))+'</p>'
    document+='<h2>Assets and coverage</h2><table><tr><th>Type</th><th>Asset</th><th>Status</th><th>Notes</th></tr>'+requirements+'</table><h2>Scene plan</h2><table><tr><th>Time</th><th>Narration</th><th>Visual</th><th>Camera</th><th>Motion</th></tr>'+scenes+'</table></html>'
    (output/'production-blueprint.html').write_text(document,encoding='utf-8')
