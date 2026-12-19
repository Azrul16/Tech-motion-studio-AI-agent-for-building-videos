import pytest
from backend.alignment.caption_words import align_caption_words
from backend.alignment.spoken_timeline import spoken_scenes,sync_report
from backend.transcription.whisper import ASRWord,ASRSegment,TranscriptionResult
from backend.renderer_client.editorial import plan_shots
from backend.renderer_client.creative_graphics import graphic,choreography
from backend.renderer_client.hyperframes_composer import graphic_markup


def recording(entries,duration):
    words=[ASRWord(text,start,end,.99) for text,start,end in entries]
    return TranscriptionResult('en',.99,[ASRSegment(words[0].start,words[-1].end,' '.join(w.word for w in words),.99,words)],duration,'test','int8')


def test_markdown_wrappers_do_not_leak_into_timed_captions():
    captions,report=align_caption_words('**Stay curious.**',recording([('Stay',.2,.6),('curious.',.7,1.2)],2))
    assert [w['text'] for w in report['timed_words']]==['Stay','curious.']
    assert report['timed_words'][0]['start']==.2
    assert report['timed_words'][1]['end']==1.2


def test_long_scene_and_year_use_spoken_duration_instead_of_equal_sized_shots():
    result=recording([('In',1,1.3),('2022,',4,5),('Flutter',5.2,5.8),('expanded.',9,10)],12)
    captions,report=align_caption_words('In 2022, Flutter expanded.',result)
    scenes=spoken_scenes(captions,report,30,12)
    shots=plan_shots(scenes,30,'In 2022, Flutter expanded.')
    assert len(shots)==1 and shots[0]['duration']==12
    assert shots[0]['visual_cues']['year']['absolute_start']==4
    assert shots[0]['visual_cues']['year']['start']==4
    assert sync_report(shots,30,12)['errors']==[]


def test_scene_changes_follow_next_phrase_onset_and_hold_during_speech_pauses():
    result=recording([('Flutter',.2,.6),('began.',.7,1),('Dart',4.21,4.6),('evolved.',6,6.5)],8)
    captions,report=align_caption_words('Flutter began. Dart evolved.',result)
    scenes=spoken_scenes(captions,report,30,8)
    assert scenes[0]['end_frame']==scenes[1]['start_frame']==126
    assert scenes[1]['end_frame']==240
    shots=plan_shots(scenes,30,'Flutter began. Dart evolved.')
    audit=sync_report(shots,30,8)
    assert not audit['errors'] and audit['max_boundary_quantization_seconds']<1/30
    assert shots[1]['semantic']['source_text']=='Dart evolved.'


def test_changed_subject_after_while_is_not_illustrated_with_the_previous_claim():
    entries=[('Dart',0,.5),('introduced',.5,1.5),('language',1.5,2.7),('features,',2.8,3.4),
        ('while',3.6,4),('Impeller',4.1,4.7),('improved',4.8,5.2),('graphics.',5.3,6)]
    result=recording(entries,6.5);script=' '.join(x[0] for x in entries)
    captions,report=align_caption_words(script,result)
    scenes=spoken_scenes(captions,report,30,6.5)
    shots=plan_shots(scenes,30,script)
    assert len(shots)==2
    assert shots[0]['graphic']=='code-change' and shots[1]['graphic']=='architecture'
    assert shots[1]['start_frame']==108
    assert 'Impeller' not in shots[0]['semantic']['source_text']


def test_a_missing_or_used_brand_logo_has_a_concrete_visual_instead_of_a_text_slide():
    shot=plan_shots([{'text':'Thank you for watching Flutter.','start_frame':0,'end_frame':120}],30,'Flutter')[0]
    shot['production']={'artwork_allowed':[]}
    visual=graphic(shot)
    assert '<svg' in visual and 'data-visual-object' in visual and 'name-mark' not in visual
    assert '.brand-plaque' not in choreography(shot)


def test_unknown_visual_is_not_silently_published_as_text_only():
    shot=plan_shots([{'text':'Uncatalogued imaginary material.','start_frame':0,'end_frame':120}],30,'Unknown specimen')[0]
    with pytest.raises(ValueError,match='non-text visual'):graphic_markup(shot,shot['id'])


def test_unmatched_script_or_missing_words_cannot_trigger_proportional_scene_timing():
    result=recording([('Hello',0,.5)],1)
    with pytest.raises(ValueError,match='does not match'):spoken_scenes(result,{'script_match_coverage':.2},30,1)
    result.segments[0].words=[]
    with pytest.raises(ValueError,match='Word timestamps'):spoken_scenes(result,{},30,1)


def test_local_ai_analysis_cannot_replace_audio_anchors_with_proportional_shots():
    from scripts.plan_creative import replan_shots
    result=recording([('In',.1,.5),('2022,',1,2),('Flutter',2.1,2.5),('expanded.',4,4.5)],6)
    script='In 2022, Flutter expanded.'
    captions,report=align_caption_words(script,result)
    original=plan_shots(spoken_scenes(captions,report,30,6),30,script)
    boundaries=[(s['start_frame'],s['end_frame']) for s in original]
    revised=replan_shots(original,{'subject':'Flutter','brand_entities':['Flutter'],'keywords':['Flutter']},script)
    assert [(s['start_frame'],s['end_frame']) for s in revised]==boundaries
    assert revised[0]['visual_cues']['year']['absolute_start']==1
    assert sync_report(revised,30,6)['errors']==[]


def test_platform_support_is_not_labeled_as_a_single_codebase_and_company_use_is_not_an_intro():
    shot=plan_shots([{'text':'Impeller support to modern Android devices.','start_frame':0,'end_frame':120}],30,'Flutter')[0]
    assert shot['headline']=='Android rendering'
    company=plan_shots([{'text':'Today, Nubank and Toyota use Flutter for real-world experiences.','start_frame':0,'end_frame':120}],30,'Flutter')[0]
    assert company['graphic']=='adoption'
