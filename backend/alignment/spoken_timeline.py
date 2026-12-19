"""One spoken-word clock for scenes, object cues and captions; never proportional shots."""
import math
import re
import unicodedata


def word_key(text):
    return ''.join(c for c in unicodedata.normalize('NFKC',text).casefold() if c.isalnum())


def spoken_scenes(transcription,report,fps,duration,max_seconds=10):
    if report.get('script_match_coverage',1)<.55:
        raise ValueError('The supplied script does not match this recording closely enough to synchronize scenes. Check the script/audio pair.')
    words=report.get('timed_words') or [dict(text=w.word.strip(),start=w.start,end=w.end,
        timing='asr-word',script_index=None,confidence=w.confidence) for s in transcription.segments for w in s.words]
    words=[dict(w) for w in words if w['text'] and math.isfinite(w['start']) and math.isfinite(w['end']) and w['end']>w['start'] and w['start']<duration]
    if not words:raise ValueError('Word timestamps are required for synchronized visuals; no proportional timing fallback is allowed.')
    # Word order remains the audio order. Never move a later spoken phrase earlier.
    for a,b in zip(words,words[1:]):
        if b['start']<a['start']-.04:raise ValueError('Non-monotonic speech timestamps; refusing an unsynchronized render.')
    groups=[];group=[]
    for index,word in enumerate(words):
        previous=words[index-1] if index else None
        marker=word_key(word['text']) in {'google','webassembly','impeller','null','hot','language','native','automotive'}
        elapsed_before=word['start']-group[0]['start'] if group else 0
        has_year=any(re.fullmatch(r'(19|20)\d{2}',word_key(w['text'])) for w in group)
        if marker and len(group)>=3 and (elapsed_before>=2.6 or has_year and elapsed_before>=1.5):
            groups.append(group);group=[]
        group.append(word)
        terminal=bool(re.search(r'[.!?;:]["\'*]*$',word['text']))
        # Commas are optional cut points only after a complete, readable phrase.
        # Never cut December 4, 2018 into separate factual fragments.
        following=words[index+1] if index+1<len(words) else None
        date_continues=following and re.fullmatch(r'(?:19|20)\d{2}[,.]?',following['text'])
        elapsed=word['end']-group[0]['start']
        comma=word['text'].rstrip('"\'').endswith(',') and elapsed>=3.2 and not date_continues
        changes_subject=following and following['text'].casefold().strip(' ,') in {'while','whereas','but'} and elapsed>=3
        if terminal or (comma and len(group)>=4) or changes_subject:groups.append(group);group=[]
    if group:groups.append(group)
    # Merge tiny connector-only phrases; keep real sentence cuts at their spoken onset.
    merged=[]
    for group in groups:
        greeting=merged and word_key(group[0]['text'])=='welcome' and word_key(merged[-1][0]['text'])=='hello' and group[-1]['end']-merged[-1][0]['start']<6
        if greeting or (merged and len(group)<=2 and group[0]['text'].casefold().strip(',.!?') in {'and','but','so','then','also'} and group[-1]['end']-group[0]['start']<.8):
            merged[-1].extend(group)
        else:merged.append(group)
    total=math.ceil(duration*fps);scenes=[]
    for i,group in enumerate(merged):
        start=0 if i==0 else round(group[0]['start']*fps)
        end=round(merged[i+1][0]['start']*fps) if i+1<len(merged) else total
        if end<=start:raise ValueError('Speech phrases quantize to empty scenes; check word timestamps.')
        scenes.append({'text':' '.join(w['text'] for w in group),'start_frame':start,'end_frame':end,
            'frames':end-start,'spoken_words':group,'speech_start':group[0]['start'],
            'speech_end':group[-1]['end'],'timing_source':'shared-asr-word-clock'})
    return scenes


def phrase_cue(shot,phrase):
    words=shot.get('spoken_words',[]);target=word_key(phrase or '')
    if not words or not target:return None
    for i in range(len(words)):
        combined=''
        for j in range(i,min(len(words),i+6)):
            combined+=word_key(words[j]['text'])
            if combined==target or (j==i and (target in combined or combined in target) and min(len(target),len(combined))>=4):
                return {'start':max(0,words[i]['start']-shot['start']),
                    'end':min(shot['duration'],words[j]['end']-shot['start']),
                    'absolute_start':words[i]['start'],'phrase':phrase}
            if len(combined)>len(target)+8:break
    aliases={'Widgets':'widget-based','Rendering engine':'rendering engine','Web':'web','Smartphones':'smartphones','Computers':'computers','Cars':'cars','Null safety':'null safety','Hot reload':'hot reload'}
    if phrase in aliases and aliases[phrase].casefold()!=phrase.casefold():return phrase_cue(shot,aliases[phrase])
    return None


def attach_cues(shot):
    semantic=shot.get('semantic',{})
    labels=semantic.get('labels',[])
    shot['visual_cues']={'objects':[phrase_cue(shot,label) for label in labels],
        'year':phrase_cue(shot,semantic.get('year','')),
        'action':(phrase_cue(shot,'hot reload') or phrase_cue(shot,'code changes')) if shot['graphic']=='code-change' else None}
    return shot


def sync_report(shots,fps,duration):
    errors=[];cuts=[]
    for i,shot in enumerate(shots):
        words=shot.get('spoken_words',[])
        if not words:errors.append({'shot':shot['id'],'reason':'No spoken-word timing'})
        if i:
            error=abs(shot['start']-words[0]['start']) if words else 0
            cuts.append(error)
            if error>1/fps+.001:errors.append({'shot':shot['id'],'reason':'Scene boundary differs from spoken onset','error_seconds':error})
        if i and shot['start_frame']!=shots[i-1]['end_frame']:errors.append({'shot':shot['id'],'reason':'Gap or overlap'})
    if shots and abs(shots[-1]['end_frame']/fps-duration)>1/fps+.001:errors.append({'reason':'Visual duration differs from audio'})
    return {'method':'shared-asr-word-clock','audio_duration':duration,'scene_count':len(shots),
        'max_boundary_quantization_seconds':max(cuts,default=0),'errors':errors,
        'scope':'Agreement with ASR word timestamps, not an independent human forced-alignment guarantee.'}
