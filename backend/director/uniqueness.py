"""Whole-film reservations for media and actual executed motion recipes."""
import hashlib
import itertools
import json
import subprocess
from collections import Counter
from pathlib import Path
from ..config import settings

ENTRIES=('rise','drop','left','right','depth','hinge','fan','scatter')
EXITS=('recede','left','right','lift','fold','hold')
DATE_STYLES=('odometer','split-flap','calendar-leaf','type-sweep','ceramic-stamp','card-turn','digit-cascade','slot-reveal','baseline-build','paper-unfold')


def assign_motion_recipes(shots):
    used=set();dates=0;counts=Counter()
    for shot in shots:
        production=shot.setdefault('production',{})
        occurrence=counts[shot['graphic']];counts[shot['graphic']]+=1
        entries=ENTRIES[occurrence%len(ENTRIES):]+ENTRIES[:occurrence%len(ENTRIES)]
        exits=EXITS[(occurrence//len(ENTRIES))%len(EXITS):]+EXITS[:(occurrence//len(ENTRIES))%len(EXITS)]
        for entry,exit in itertools.product(entries,exits):
            # Semantic action + entrance/exit/camera is the executed choreography,
            # independent of narration text, labels, random seeds or arbitrary IDs.
            style=DATE_STYLES[dates%len(DATE_STYLES)] if shot['graphic']=='milestone' else shot['graphic']
            signature='|'.join((style,entry,exit,shot['camera']))
            if signature not in used:break
        else:raise ValueError('No unused motion recipe remains; cannot silently repeat an animation')
        used.add(signature)
        production['motion_recipe']={'entry':entry,'exit':exit,'content':style,
            'camera':shot['camera'],'signature':signature}
        shot['reveal']=entry
        if shot['graphic']=='milestone':dates+=1
    return used


def reserve_artwork(shots,artwork):
    used={record['sha256'] for shot in shots for key in ('media','background_media')
        if (record:=shot.get(key)) and record.get('sha256')}
    for shot in shots:
        semantic=shot.get('semantic',{});family=shot['graphic']
        names=semantic.get('labels',[]) if family in {'adoption','architecture','concept-focus'} else (
            [semantic.get('subject')]+semantic.get('labels',[]) if family=='device-stage' else
            [semantic.get('subject')] if family=='brand-reveal' else
            ['Dart' if semantic.get('subject')=='Flutter' else semantic.get('subject')] if family=='code-change' else [])
        allowed=[]
        for name in names:
            record=next((value for key,value in artwork.items() if name and key.casefold()==name.casefold()),None)
            if not record:continue
            identity=record.get('sha256') or record['path']
            if identity in used:continue
            used.add(identity);allowed.append(name)
        shot.setdefault('production',{})['artwork_allowed']=allowed


def enforce_unique_media(shots):
    hashes={};used={};removed=[];video_samples=[]
    for shot in shots:
        for slot in ('media','background_media'):
            record=shot.get(slot)
            if not record:continue
            path=Path(record['path']).resolve()
            if path not in hashes:
                with path.open('rb') as source:hashes[path]=hashlib.file_digest(source,'sha256').hexdigest()
            identity=hashes[path]
            duplicate=used.get(identity)
            sample=None
            if not duplicate and record.get('kind')=='video':
                sample=video_fingerprint(path)
                if sample:
                    duplicate=next((sid for previous,sid in video_samples if matching_video(sample,previous)),None)
            if duplicate:
                removed.append({'shot':shot['id'],'slot':slot,'duplicate_of':duplicate,
                    'path':str(path),'replacement':'original motion graphic' if slot=='media' else 'plain background'})
                del shot[slot]
                if slot=='media':shot['kind']='graphic'
            else:
                used[identity]=shot['id'];record['sha256']=identity
                if sample:video_samples.append((sample,shot['id']));record['video_fingerprint']=sample
    return {'unique_media':len(used),'duplicates_removed':removed}


def video_fingerprint(path):
    """Three content samples also catch a clip re-encoded under another filename."""
    try:
        probe=subprocess.run([settings.FFPROBE_PATH,'-v','error','-show_entries','format=duration','-of','json',str(path)],capture_output=True,text=True,timeout=20)
        if probe.returncode:return None
        duration=float(json.loads(probe.stdout)['format']['duration']);samples=[]
        for fraction in (.2,.5,.8):
            frame=subprocess.run([settings.FFMPEG_PATH,'-v','error','-ss',str(duration*fraction),'-i',str(path),
                '-frames:v','1','-vf','scale=9:8','-pix_fmt','rgb24','-f','rawvideo','-'],capture_output=True,timeout=20)
            if frame.returncode or len(frame.stdout)!=216:return None
            pixels=frame.stdout;gray=[sum(pixels[i:i+3]) for i in range(0,216,3)]
            fingerprint=0
            for row in range(8):
                for column in range(8):fingerprint=(fingerprint<<1)|int(gray[row*9+column]>gray[row*9+column+1])
            samples.append({'hash':fingerprint,'rgb':[sum(pixels[c::3])/72 for c in range(3)]})
        return {'duration':duration,'samples':samples}
    except (OSError,ValueError,KeyError,subprocess.TimeoutExpired):return None


def matching_video(first,second):
    if abs(first['duration']-second['duration'])>max(.15,first['duration']*.02):return False
    return all((a['hash']^b['hash']).bit_count()<=3 and max(abs(x-y) for x,y in zip(a['rgb'],b['rgb']))<8
        for a,b in zip(first['samples'],second['samples']))


def uniqueness_report(shots,media_report):
    signatures=[s['production']['motion_recipe']['signature'] for s in shots]
    return {**media_report,'shots':len(shots),'unique_animation_recipes':len(set(signatures)),
        'animation_duplicates':len(signatures)-len(set(signatures)),
        'scope':'No repeated media bytes or executed motion recipe within this video; video samples also screen for near-identical re-encodes. Text labels may recur as required by narration.'}
