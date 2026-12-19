from pathlib import Path
from types import SimpleNamespace
import json

import httpx
import pytest

from backend.renderer_client.editorial import plan_shots
from backend.renderer_client.hyperframes_composer import build_composition
from backend.media.library import acquire_media, openverse, public_url


@pytest.mark.parametrize('text,expected', [
    ('Attention connects the context in a neural network.', 'network'),
    ('Solar panels convert sunlight into electricity.', 'concept-focus'),
    ('Language breaks into tokens.', 'tokens'),
    ('The ocean is home to coral reefs.', 'concept-focus'),
])
def test_shot_planning_uses_each_scripts_subject(text, expected):
    shots = plan_shots([dict(text=text,start_frame=0,end_frame=540)],30,text)
    assert shots[0]['graphic'] == expected
    assert shots[0]['start_frame'] == 0 and shots[-1]['end_frame'] == 540
    assert sum(s['end_frame']-s['start_frame'] for s in shots) == 540
    assert all(s['duration'] <= 4.5 for s in shots)
    assert len(set(s['camera'] for s in shots)) == 4
    if 'ocean' in text:
        assert shots[0]['query'] == 'ocean'
        assert 'computer' not in shots[0]['query']


def test_openverse_rejects_unrelated_and_noncommercial_assets():
    def handler(request):
        return httpx.Response(200,json={'results':[
            dict(title='computer server',license='by-nc',url='https://example.com/1.jpg'),
            dict(title='coral reef',license='by',url='https://example.com/2.jpg'),
            dict(title='computer server racks',license='by',url='https://example.com/3.jpg',creator='A',license_url='https://creativecommons.org/licenses/by/4.0/'),
        ]})
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        results = openverse(client,'computer server')
    assert len(results) == 1
    assert results[0]['creator'] == 'A'


def test_offline_media_records_gaps_without_unrelated_filler(tmp_path):
    shots = plan_shots([dict(text='Coral reef ecosystems.',start_frame=0,end_frame=90)],30,'Coral reef ecosystems.')
    acquire_media(tmp_path,shots,enabled=False)
    assert shots[0]['kind'] == 'graphic'
    assert shots[0]['query']=='ocean'
    assert not shots[0].get('media')


def test_media_download_rejects_local_services():
    with pytest.raises(ValueError):
        public_url('https://127.0.0.1/private')
    with pytest.raises(ValueError):
        public_url('file:///C:/private')


def test_ambiguous_sentence_keeps_full_script_topic():
    from backend.renderer_client.editorial import media_query
    query, _ = media_query('The response appears.', 'How a ChatGPT neural network generates language.')
    assert query == 'artificial intelligence'
    assert query != 'response'


def test_an_image_is_never_reused_even_under_another_filename(tmp_path):
    import shutil
    from backend.config import settings
    media = tmp_path/'media'
    media.mkdir()
    for name in ('upload-first.jpg','upload-duplicate.jpg'):
        shutil.copy2(settings.ASSETS_DIR/'media/nasa-supercomputer.jpg',media/name)
    shots=plan_shots([dict(text='Coral reef ecosystems.',start_frame=0,end_frame=540)],30,'Coral reef ecosystems.')
    for shot in shots:shot['kind']='image'
    acquire_media(tmp_path,shots,enabled=False)
    assert sum(s.get('media',{}).get('kind') == 'image' for s in shots) == 1


def test_long_film_does_not_repeat_the_same_graphic_treatment():
    scenes=[dict(text='Attention connects the neural network.',start_frame=i*90,end_frame=(i+1)*90) for i in range(120)]
    shots=plan_shots(scenes,30,'Neural network attention')
    assert len({s['visual_signature'] for s in shots})==120
    assert len({s['graphic_pattern'] for s in shots})==6
    assert len({s['layout'] for s in shots})>=4
    assert len({s['camera'] for s in shots})==6
    assert shots==plan_shots(scenes,30,'Neural network attention')


def test_composition_is_editable_and_escapes_script_content(tmp_path):
    shots = plan_shots([dict(text='Solar panels <script>alert(1)</script>',start_frame=0,end_frame=90)],30,'solar panels')
    shots[0]['headline'] = 'Solar panels <script>alert(1)</script>'
    build_composition(tmp_path,shots,720,1280,30,3)
    source = (tmp_path/'compositions/shot-000.html').read_text(encoding='utf-8')
    assert '<script>alert(1)</script>' not in source
    assert '&lt;script&gt;' in source
    assert "window.__timelines['shot-000']" in source
    assert '<div class="kicker">' not in source
    assert '<div class="progress">' not in source
    assert '<div class="bottom">' not in source
    assert 'transform:scale(0.666666' in (tmp_path/'index.html').read_text()
