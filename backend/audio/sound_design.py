"""Separate music and effects stems with speech-aware music automation."""
import json
import math
import subprocess
import numpy as np
from ..config import settings
from .speech_cleanup import activity_envelope,speech_regions,write_pcm


def create_sound_mix(project_dir,narration,duration,shots,music=True,effects=True,generated_music=None,voice_regions=None):
    folder=project_dir/'audio';folder.mkdir(exist_ok=True)
    if not music and not effects:
        (folder/'sound-design.json').write_text(json.dumps({'music':False,'effects':False,'local_sound_effects':[]}),encoding='utf-8')
        return narration
    sr=24000;count=math.ceil(duration*sr)
    if voice_regions is None:
        from faster_whisper.audio import decode_audio
        voice_regions=speech_regions(decode_audio(str(narration),sampling_rate=16000))
    activity=activity_envelope(count,sr,voice_regions,attack=.1,release=.7,join_gap=.85)
    uploaded=next((p for p in sorted((project_dir/'media').glob('upload-*'))
        if p.suffix.lower() in ('.wav','.mp3','.aac','.m4a','.flac','.ogg')),None)
    custom=generated_music or uploaded
    uploaded_used=bool(uploaded and not generated_music)
    music_stem=folder/'music-stem.wav';effects_stem=folder/'effects-stem.wav'
    used=[];cues=[]
    if music:
        if not custom:
            raise RuntimeError('No instrumental soundtrack is available. Generate it with ACE-Step, upload music, or turn music off.')
        custom_source=custom
        result=subprocess.run([settings.FFMPEG_PATH,'-v','error','-stream_loop','-1','-i',str(custom_source),
            '-t',str(duration),'-af','loudnorm=I=-24:TP=-6:LRA=7','-ar',str(sr),'-ac','2',
            '-f','f32le','-'],capture_output=True,check=True,timeout=180)
        score=np.frombuffer(result.stdout,dtype='<f4').reshape(-1,2).copy()[:count]
        if len(score)<count:score=np.pad(score,((0,count-len(score)),(0,0)))
        score*=10**((-8*activity[:,None])/20)
        fade=min(round(sr*.4),count//2);tail=min(round(sr*1.2),count//2)
        if fade:score[:fade]*=np.linspace(0,1,fade)[:,None]
        if tail:score[-tail:]*=np.linspace(1,0,tail)[:,None]
        write_pcm(music_stem,score,sr)
    if effects:
        stem=np.zeros(count,dtype=np.float32)
        library=[p for p in sorted((settings.ASSETS_DIR/'sound_effects').glob('*.wav')) if not p.name.startswith('.')]
        rng=np.random.default_rng(42);last=-10;previous=None
        for shot in shots[1:]:
            production=shot.get('production',{})
            event=production.get('effect_event') or ('camera-transition' if shot.get('media') else 'data-motion' if shot.get('graphic') in ('network','matrix') else 'graphic-reveal')
            offset=-.04 if event=='camera-transition' else .65 if event=='data-motion' else .28
            visual_cues=shot.get('visual_cues',{})
            spoken_cue=visual_cues.get('year') if event=='date-roll' else visual_cues.get('action') if event=='code-edit' else None
            if spoken_cue:offset=spoken_cue['start']
            local_cue=min(offset,max(0,float(shot.get('duration',2))-.05)) if spoken_cue else min(offset,float(shot.get('duration',2))*.4)
            cue=max(0,float(shot['start'])+local_cue)
            if cue-last<1.2:continue
            start=round(cue*sr)
            if start>=count:continue
            family=production.get('effect_family') or ('c01_transitions' if shot.get('media') else 'c04_data_ticks' if shot.get('graphic') in ('network','matrix','containers') else 'c03_ui_pops')
            planned=[p for p in library if str(p) in production.get('effect_assets',[])]
            choices=[p for p in (planned or library) if p.name.startswith(family) and p!=previous] or [p for p in library if p!=previous] or library
            effect=choices[len(cues)%len(choices)] if choices else None
            if production and not effect:continue
            if effect:
                decoded=subprocess.run([settings.FFMPEG_PATH,'-v','error','-i',str(effect),'-t','1.2',
                    '-ar',str(sr),'-ac','1','-f','f32le','-'],capture_output=True,check=True,timeout=30)
                values=np.frombuffer(decoded.stdout,dtype='<f4').copy()
                used.append(str(effect));previous=effect
            else:
                n=round(.22*sr);values=rng.normal(0,1,n).astype(np.float32)
                values=np.convolve(values,np.ones(9)/9,mode='same')*np.sin(np.linspace(0,np.pi,n))**2
            if not len(values):continue
            values*=.035/max(.001,float(np.max(np.abs(values))))
            length=min(len(values),count-start)
            stem[start:start+length]+=values[:length]*(1-.45*activity[start:start+length])
            cues.append({'time':cue,'scene':shot.get('id'),'animation_event':event,'camera':shot.get('camera'),
                'family':family,'source':str(effect) if effect else 'original synthesized whoosh'})
            last=cue
        write_pcm(effects_stem,stem,sr)
    inputs=['-i',str(narration)]
    tracks=['[0:a]'];index=1
    for enabled,path in ((music,music_stem),(effects,effects_stem)):
        if enabled:inputs+=['-i',str(path)];tracks.append(f'[{index}:a]');index+=1
    target=folder/'final_sound_mix.wav'
    chain=''.join(tracks)+f'amix=inputs={len(tracks)}:duration=first:normalize=0,alimiter=limit=0.84:level=0:latency=1[mix]'
    subprocess.run([settings.FFMPEG_PATH,'-v','error','-y',*inputs,'-filter_complex',chain,
        '-map','[mix]','-t',str(duration),'-ar','48000','-ac','2','-c:a','pcm_s16le',str(target)],
        capture_output=True,check=True,timeout=180)
    report={'music':bool(music),'effects':bool(effects),'custom_track':str(custom) if music and custom else None,
        'music_provider':('uploaded' if uploaded_used else 'ace_step') if music else 'disabled',
        'generated_score':('ACE-Step 1.5 instrumental' if generated_music else
            None),
        'local_sound_effects':used,'effect_cues':cues,'speech_regions':voice_regions,
        'speech_ducking':bool(music),'pause_music_lift_db':8 if music else 0,
        'music_pause_target_lufs':-24,'music_speech_target_lufs':-32,
        'duck_attack_ms':100,'duck_release_ms':700,'peak_limit_db':-1.5,'duration':duration}
    (folder/'sound-design.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return target
