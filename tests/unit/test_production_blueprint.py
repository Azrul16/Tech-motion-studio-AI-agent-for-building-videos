import copy
import json
from pathlib import Path
import httpx
import pytest
from backend.director.production_blueprint import build_blueprint,resolve_blueprint
from backend.director.uniqueness import assign_motion_recipes,reserve_artwork,enforce_unique_media,uniqueness_report
from backend.director.script_analysis import analyze_script,validate_analysis
from backend.renderer_client.editorial import plan_shots
from backend.renderer_client.creative_graphics import graphic,choreography


def make_shots(lines):
    return plan_shots([{'text':line,'start_frame':i*120,'end_frame':(i+1)*120} for i,line in enumerate(lines)],30,' '.join(lines))


def test_blueprint_covers_dates_metrics_assets_cameras_and_audio_before_render():
    lines=['In 2022, Flutter 3.0 launched.','Flutter uses one codebase across Android and iOS.',
        'Adoption increased from 20% to 40%.']
    shots=make_shots(lines);blueprint=build_blueprint(' '.join(lines),shots,30)
    assert {r['type'] for r in blueprint['requirements']}>={'date','logo','graph','animation','sound_effect','music'}
    assert blueprint['stage_order'].index('asset-validation')<blueprint['stage_order'].index('original-music')<blueprint['stage_order'].index('hyperframes-composition')
    assert [v['value'] for v in shots[-1]['semantic']['chart_data']]==[20,40]
    assert all(s['camera_angle'] and s['camera_movement'] and s['transition'] for s in blueprint['scenes'])
    assert '20%' in graphic(shots[-1]) and '40%' in graphic(shots[-1])


def test_media_content_duplicates_are_removed_even_with_renamed_files_and_backgrounds(tmp_path):
    first=tmp_path/'one.mp4';second=tmp_path/'renamed.mp4'
    first.write_bytes(b'video-bytes');second.write_bytes(first.read_bytes())
    shots=make_shots(['Flutter applications.']*3)
    shots[0]['media']={'path':str(first),'kind':'video'}
    shots[1]['media']={'path':str(second),'kind':'video'}
    shots[2]['background_media']={'path':str(first),'kind':'video'}
    result=enforce_unique_media(shots)
    assert result['unique_media']==1 and len(result['duplicates_removed'])==2
    assert 'media' not in shots[1] and 'background_media' not in shots[2]


def test_executed_animation_recipes_and_date_objects_do_not_repeat():
    shots=make_shots([f'In {2010+i}, Flutter released an update.' for i in range(10)])
    build_blueprint(' '.join(s['narration'] for s in shots),shots,30)
    assign_motion_recipes(shots)
    assert len({s['production']['motion_recipe']['signature'] for s in shots})==10
    assert len({s['production']['motion_recipe']['content'] for s in shots})==10
    assert len({graphic(s) for s in shots})==10
    assert len({choreography(s) for s in shots})==10
    assert uniqueness_report(shots,{'unique_media':0})['animation_duplicates']==0


def test_artwork_is_reserved_once_even_for_two_names_sharing_one_image():
    shots=make_shots(['Flutter uses a single codebase for iOS and macOS.']*3)
    artwork={n:{'path':n+'.svg','sha256':digest} for n,digest in [('Flutter','flutter'),('iOS','apple'),('macOS','apple')]}
    reserve_artwork(shots,artwork)
    allowed=[name for s in shots for name in s['production']['artwork_allowed']]
    assert allowed==['Flutter','iOS']


def test_analysis_supports_new_subjects_but_rejects_invented_brands():
    script='Laravel and PHP power web applications.'
    result=validate_analysis(script,{'subject':'Laravel','brands':['Laravel','PHP','InventedBrand'],'keywords':['web applications','rocket']})
    assert result['brand_entities']==['Laravel','PHP'] and result['keywords']==['web applications']
    with pytest.raises(ValueError):validate_analysis(script,{'subject':'Flutter','brands':[],'keywords':[]})
    with httpx.Client(transport=httpx.MockTransport(lambda _:httpx.Response(200,json={'response':json.dumps({'subject':'Laravel','brands':['Laravel','PHP'],'keywords':['web applications']})}))) as client:
        analysis=analyze_script(script,client)
    shots=plan_shots([{'text':script,'start_frame':0,'end_frame':120}],30,script,analysis=analysis)
    assert shots[0]['semantic']['subject']=='Laravel' and 'PHP' in shots[0]['semantic']['entities']


def test_missing_media_does_not_become_falsely_resolved():
    shots=make_shots(['Flutter uses a single codebase.'])
    shots[0]['kind']='footage'
    blueprint=build_blueprint(shots[0]['narration'],shots,30)
    resolve_blueprint(blueprint,shots,{'entries':[]},{})
    assert next(r for r in blueprint['requirements'] if r['type']=='broll')['status']=='generated-fallback'
    assert next(r for r in blueprint['requirements'] if r['type']=='logo')['status']=='text-fallback'


def test_milestone_names_do_not_turn_experimental_web_support_into_a_new_flutter_origin():
    shots=make_shots(['In 2015, Sky was publicly introduced.','In 2019, Project Hummingbird introduced experimental web support.','Flutter evolves.'])
    assert shots[0]['semantic']['labels']==['Sky']
    assert shots[1]['semantic']['labels']==['Project Hummingbird']
