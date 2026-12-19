import copy
import json
from backend.renderer_client.editorial import plan_shots
from backend.renderer_client.creative_director import validate_decision,enrich
from backend.renderer_client.creative_graphics import graphic,choreography


def shots_for(text):
    return plan_shots([{'text':s,'start_frame':i*120,'end_frame':(i+1)*120} for i,s in enumerate(text.split('\n'))],30,text)


def test_flutter_history_uses_real_years_platforms_and_code_not_neural_diagrams():
    shots=shots_for('Flutter began in 2014 at Google.\nFlutter 3.0 reached Android, iOS, Web, Windows, macOS, and Linux in 2022.\nFlutter uses a single codebase for Android and iOS.\nIts hot reload shows code changes instantly.\nDart, widgets and the Impeller rendering engine form its architecture.\nToyota uses Flutter for automotive infotainment.')
    assert [s['graphic'] for s in shots]==['milestone','milestone','device-stage','code-change','architecture','adoption']
    assert shots[0]['semantic']['year']=='2014'
    assert shots[1]['semantic']['year']=='2022'
    assert shots[2]['semantic']['labels']==['Android','iOS']
    assert all(s['semantic']['subject']=='Flutter' for s in shots)
    assert all(graphic(s) for s in shots)
    assert 'digit-tape' in graphic(shots[0])
    assert 'code-after' in graphic(shots[3])
    assert 'preview-after' in choreography(shots[3])
    assert len({choreography(s) for s in shots})>=5


def test_date_is_not_repeated_for_every_fragment_of_a_long_milestone():
    text='On December 4, 2018, Google launched Flutter 1.0, enabling developers to build Android and iOS applications from a single codebase.'
    shots=plan_shots([{'text':text,'start_frame':0,'end_frame':420}],30,text)
    assert sum(s['graphic']=='milestone' for s in shots)==1
    assert next(s for s in shots if s['graphic']=='milestone')['semantic']['date']=='December 4, 2018'
    assert sum(s['end_frame']-s['start_frame'] for s in shots)==420


def test_different_topics_have_different_entities_and_visual_grammar():
    flutter=shots_for('Flutter uses a single codebase for Android and iOS.')
    docker=shots_for('Docker containers share the host kernel and package dependencies.')
    assert flutter[0]['graphic']=='device-stage'
    assert docker[0]['graphic']=='containers'
    assert 'Flutter' not in json.dumps(docker)
    assert flutter[0]['story']['identity']!=docker[0]['story']['identity']


def test_local_director_cannot_invent_years_labels_or_replace_history_with_attention():
    shot=shots_for('In 2022, Flutter expanded to Linux.')[0]
    original=copy.deepcopy(shot)
    assert not validate_decision(shot,{'id':shot['id'],'family':'milestone','title':'2027','labels':['Flutter 9.0']})
    assert shot==original
    assert not validate_decision(shot,{'id':shot['id'],'family':'network','title':'Attention','labels':['Flutter']})
    assert validate_decision(shot,{'id':shot['id'],'family':'milestone','title':'Flutter','labels':['Linux'],'kind':'footage'})
    assert shot['graphic']=='milestone' and shot['kind']=='graphic' and shot['semantic']['year']=='2022'


def test_offline_director_keeps_grounded_plan_and_reports_fallback(tmp_path):
    shots=shots_for('React uses a single codebase for Web.')
    enrich(shots,tmp_path/'report.json',enabled=False)
    report=json.loads((tmp_path/'report.json').read_text())
    assert report['engine']=='semantic compiler' and report['accepted']==0
    assert report['warnings']
    assert shots[0]['semantic']['subject']=='React'
