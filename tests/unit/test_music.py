from backend.audio.ace_step import music_prompt,score_seed,score_brief
from backend.renderer_client.editorial import media_query,plan_shots
from backend.renderer_client.hyperframes_composer import graphic_markup
from types import SimpleNamespace
import pytest


def test_docker_search_is_software_not_shipping():
    assert media_query('Docker Container shares the host Kernel.','Docker software development')[0]=='software development'
    shot=plan_shots([{'text':'Backend, Database and Frontend each run in a Container.',
        'start_frame':0,'end_frame':90}],30,'Docker')[0]
    assert shot['graphic']=='containers'
    markup=graphic_markup(shot,shot['id'])
    assert all(word in markup for word in ('Backend','Database','Frontend','Host operating system'))


def test_music_prompt_is_instrumental_and_does_not_copy_narration():
    prompt=music_prompt('A confidential narration about Docker.')
    assert 'confidential' not in prompt
    assert 'no vocals' in prompt.lower()
    assert 'no vocals' in music_prompt('script','warm cinematic strings').lower()


def test_ace_does_not_silently_fallback_when_not_verified(tmp_path,monkeypatch):
    from backend.audio import ace_step
    monkeypatch.setattr(ace_step,'readiness',lambda:{'installed':True,'models_present':True,'verified':False})
    context=SimpleNamespace(project_dir=tmp_path,settings={'music_provider':'ace_step'})
    with pytest.raises(RuntimeError,match='not ready'):
        ace_step.prepare_music(None,context,20,lambda *args:None)


def test_uploaded_music_bypasses_model_loading(tmp_path):
    from backend.audio.ace_step import prepare_music
    media=tmp_path/'media';media.mkdir()
    (media/'upload-track.wav').write_bytes(b'uploaded-music-placeholder')
    context=SimpleNamespace(project_dir=tmp_path,settings={'music_provider':'uploaded'})
    assert prepare_music(None,context,20,lambda *args:None) is None


def test_new_generation_gets_new_score_but_resume_is_reproducible(tmp_path):
    context=SimpleNamespace(project_dir=tmp_path,settings={},script='Docker containers explain software isolation.',job_id='job-one')
    first=score_seed(context)
    assert first==score_seed(context)
    context.job_id='job-two'
    assert first!=score_seed(context)
    context.settings['music_seed']=5
    assert score_seed(context)==5


def test_music_direction_responds_to_the_script():
    nature=score_brief('The ocean and forest support diverse life.',seed=3)
    technical=score_brief('Docker containers isolate dependencies in software.',seed=4)
    serious=score_brief('A tragedy and grief after a disaster.',seed=4)
    assert 'ocean' in nature['prompt'] and 'docker' in technical['prompt']
    assert nature['mood']!=technical['mood']
    assert serious['key_scale']=='A Minor'
    assert len(technical['prompt'])<=512
