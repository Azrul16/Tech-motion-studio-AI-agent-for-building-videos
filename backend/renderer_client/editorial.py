"""Script-driven shot planning shared by media search and HyperFrames authoring."""
import re
import hashlib
import unicodedata
from collections import Counter

STOP = set('a an the and or but so for of to in on at by with from into is are was were be been being this that these those it its they their we you your our as can could would should will do does did have has had how what why when where which who through then than more most very also one each some any every not no ever behind simple detailed familiar remarkably complex turns lies enter first smaller called known heart system allows identify helping interpret multiple increasingly useful information possible added process repeats generating generated does necessarily same way answers influenced learned during sometimes incorrect extraordinary combination entire piece time'.split())




def unicode_words(text):
    words=[]
    for raw in text.split():
        word=''.join(c for c in unicodedata.normalize('NFKC',raw) if unicodedata.category(c)[0] in 'LNM' or c=='-').strip('-')
        if sum(unicodedata.category(c)[0]=='L' for c in word)>=3:
            words.append(word)
    return words


def keywords(text, limit=5):
    words = [word.casefold() for word in unicode_words(text)]
    return [w for w, _ in Counter(w for w in words if w not in STOP).most_common(limit)]


def media_query(text, topic):
    # Concrete concepts produce useful stock searches; narrative verbs do not.
    concepts = [
        (r'docker|devops|container|runtime|operating system|dependencies|software development', 'software development', 'computer server'),
        (r'chatgpt|transformer|neural|embedding|attention|token', 'artificial intelligence', 'computer server'),
        (r'solar panel|renewable|wind energy', 'renewable energy', 'solar panels'),
        (r'ocean|coral|marine', 'ocean', 'coral reef'),
        (r'forest|tree|deforest', 'forest', 'forest landscape'),
        (r'climate|warming|carbon', 'climate change', 'weather'),
        (r'galaxy|planet|astronaut|space|universe', 'space', 'astronomy'),
        (r'heart|blood|cardio', 'human heart', 'medical research'),
        (r'battery|electric vehicle', 'electric vehicle', 'battery technology'),
        (r'internet|network|server|dns|router', 'computer network', 'computer server'),
    ]
    lower = text.lower()
    for pattern, detail, broad in concepts:
        if re.search(pattern, lower):
            return detail, broad
    for pattern, detail, broad in concepts:
        if re.search(pattern, topic.lower()):
            return detail, broad
    words = keywords(text, 3)
    theme = keywords(topic, 2)
    anchored = list(dict.fromkeys(theme[:1] + words))
    return ' '.join(anchored[:4]) or ' '.join(theme), ' '.join(theme)


def headline(text):
    t=text.lower()
    if re.search(r'incorrect|mistake|not necessarily understand',t):
        return 'Check important answers'
    if re.search(r'numerical|embedding|converted into',t):
        return 'Language becomes numbers'
    if 'attention' in t:
        return 'Attention connects context'
    if 'probability' in t or 'next token' in t:
        return 'Next-token choice'
    if re.search(r'neural network layers|multiple.*layers',t):
        return 'Neural network layers'
    if 'transformer' in t:
        return 'Inside the Transformer'
    if 'chatgpt' in t and ('how' in t or 'question' in t):
        return 'How ChatGPT answers'
    if 'tokens' in t and re.search(r'broken|smaller|units',t):
        return 'Language into tokens'
    if 'chat interface' in t:
        return 'Behind the interface'
    if 'token' in t and 'selected' in t:
        return 'Token selection'
    if 'response' in t and re.search(r'repeat|generat',t):
        return 'Building the response'
    if 'question' in t and 'answer' in t:
        return 'Question to answer'
    if 'useful information' in t:
        return 'Useful information'
    if 'learned parameters' in t:
        return 'Learned parameters'
    if re.search(r'computing power|mathematics|machine learning',t):
        return 'Computing meets language'
    surfaces={word.casefold():word for word in unicode_words(text)}
    title=' '.join(surfaces.get(word,word) for word in keywords(text,3))
    return title[:1].upper()+title[1:] if title else 'Inside the story'


def plan_shots(scenes, fps, topic,analysis=None):
    """Ground every shot in its narration, entities and story structure."""
    from .semantic_direction import story_profile,direct_shot
    profile=story_profile(topic)
    if analysis:
        profile.update({k:analysis[k] for k in ('subject','brand_entities','keywords') if k in analysis})
    shots=[]
    for scene in scenes:
        start,end=scene['start_frame'],scene['end_frame']
        if end<=start:continue
        words=scene['text'].split()
        spoken=scene.get('spoken_words')
        count=1 if spoken else max(1,(end-start+round(fps*4.5)-1)//round(fps*4.5))
        for part in range(count):
            a=start+(end-start)*part//count;b=start+(end-start)*(part+1)//count
            text=' '.join(words[len(words)*part//count:len(words)*(part+1)//count]) or scene['text']
            direction=direct_shot(text,text if spoken else scene['text'],profile,part,count)
            shot=dict(id=f'shot-{len(shots):03d}',start_frame=a,end_frame=b,
                start=a/fps,duration=(b-a)/fps,narration=text,story=profile,**direction)
            if spoken:
                from ..alignment.spoken_timeline import attach_cues
                shot.update(spoken_words=spoken,timing_source='shared-asr-word-clock')
                attach_cues(shot)
            shots.append(shot)
    apply_variety(shots)
    return shots


def apply_variety(shots):
    """Assign non-repeating visual treatments while keeping each shot's meaning."""
    patterns={
        'containers':['package','isolation','shared-kernel','services','deployment','runtime'],
        'network':['flow','attention-focus','radial','hub','mesh','hierarchy'],
        'layers':['exploded-stack','cutaway-core','staggered-cascade','radial-assembly','isometric-grid','stack-transit'],
        'tokens':['keycaps','ribbon','radial','columns','scatter','strip'],
        'matrix':['heatmap','diagonal','sparse','column-scan','split','raster'],
        'bars':['vertical','horizontal','selection','comparison','vertical','horizontal'],
        'orbit':['hub','chain','radial','stack','constellation','path'],
    }
    layouts=['split-right','hero-center','split-left','wide-stage','detail','diagonal']
    cameras=['dolly-in','crane-up','truck-right','orbit-left','pull-back','overhead-dive']
    reveals=['cascade','fan','depth','lateral','unfold','scatter']
    counts=Counter()
    previous_camera=None
    signatures=set()
    for i,shot in enumerate(shots):
        kind=shot['graphic'];occurrence=counts[kind];counts[kind]+=1
        choices=patterns.get(kind,['assemble','trace','reveal','transform','resolve','focus'])
        pattern=choices[occurrence%len(choices)]
        identity=shot.get('story',{}).get('identity','0')
        offset=int(hashlib.sha256(identity.encode()).hexdigest()[:4],16)
        camera=cameras[(i+offset+occurrence//len(choices))%len(cameras)]
        if camera==previous_camera:camera=cameras[(cameras.index(camera)+1)%len(cameras)]
        layout=layouts[(i+occurrence+offset)%len(layouts)]
        reveal=reveals[(occurrence*2+i)%len(reveals)]
        seed=int(hashlib.sha256(f'{i}|{shot["narration"]}'.encode()).hexdigest()[:8],16)
        for attempt in range(216):
            chosen_layout=layouts[(layouts.index(layout)+attempt%6)%6]
            chosen_reveal=reveals[(reveals.index(reveal)+attempt//6)%6]
            chosen_camera=cameras[(cameras.index(camera)+attempt//36)%6]
            signature=f'{kind}:{pattern}:{chosen_layout}:{chosen_camera}:{chosen_reveal}'
            if signature not in signatures and chosen_camera!=previous_camera:
                layout,reveal,camera=chosen_layout,chosen_reveal,chosen_camera
                break
        else:
            signature+=f':variation-{occurrence//216}'
        signatures.add(signature)
        shot.update(graphic_pattern=pattern,layout=layout,camera=camera,reveal=reveal,
                    variant=occurrence,seed=seed,visual_signature=signature)
        previous_camera=camera
