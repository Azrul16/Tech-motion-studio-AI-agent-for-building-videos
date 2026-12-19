"""Discover user assets, separating style references from usable production media."""
import json
import re
from collections import Counter
from pathlib import Path

from ..config import settings


def build_catalog(root=None):
    root=Path(root or settings.ASSETS_DIR)
    roles={'16x9_widescreen':'reference','9x16_vertical':'reference',
           'motion_examples_mp4':'motion_reference','B rolls':'broll','sound_effects':'sound_effect',
           'logos':'logo','icons':'logo','topic-icons':'logo','images':'image','backgrounds':'image'}
    entries=[]
    for folder,role in roles.items():
        directory=root/folder
        if not directory.exists():continue
        for path in sorted(directory.rglob('*')):
            if not path.is_file() or path.name.startswith('.') or path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):continue
            if path.suffix.lower() not in ('.mp4','.mov','.webm','.png','.jpg','.jpeg','.wav','.mp3','.ogg','.svg'):continue
            entries.append(dict(path=str(path.resolve()),relative=path.relative_to(root).as_posix(),role=role,
                title=path.stem.replace('_',' '),prefix=path.name.split('__')[0],size=path.stat().st_size,mtime_ns=path.stat().st_mtime_ns))
    counts=Counter(e['prefix'] for e in entries if e['role']=='reference')
    recipe_path=root/'_design_recipes.json'
    recipes=json.loads(recipe_path.read_text(encoding='utf-8')) if recipe_path.exists() else {}
    surviving={key:value for key,value in recipes.get('directions',{}).items() if counts[key]>0}
    dominant=counts.most_common(1)[0][0] if counts else None
    result=dict(entries=entries,role_counts=dict(Counter(e['role'] for e in entries)),
                style_counts=dict(counts),dominant_style=dominant,surviving_recipes=surviving)
    if root.resolve()==settings.ASSETS_DIR.resolve():
        (root/'asset-catalog.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
    return result


def style_profile(catalog=None):
    catalog=catalog or build_catalog()
    # Tactile examples dominate this reference set. Use the surviving cobalt-paper
    # direction as its explicit palette; never infer approval from deleted recipes.
    surviving=catalog['surviving_recipes']
    key=catalog.get('dominant_style')
    palette=surviving.get(key,{}).get('palette',{})
    if not palette:
        palette=surviving.get('d02_vercel_blueprint_cobalt',{}).get('palette',{})
    def color(key,default):
        value=palette.get(key,default)
        return value if re.fullmatch(r'#[0-9a-fA-F]{6}',value) else default
    return dict(light=bool(surviving),direction=key,
        background=color('canvas_bg','#F3F4F7'),text=color('text_primary','#11151C'),
        accent=color('accent_primary','#0055FF'),secondary=color('accent_positive','#059669'))


def choose_broll(shot,catalog,used):
    text=(shot['narration']+' '+shot['query']).lower()
    terms=set(re.findall(r'[a-z]{3,}',text))
    for pattern,extra in [
        (r'flutter|dart|hot reload|cross.platform|widget',{'coding','code','developer','software','smartphone'}),
        (r'docker|devops|container|software development|dependencies|runtime|kernel|backend|frontend',{'coding','code','computer','server','typing','keyboard'}),
        (r'token|word|text|language|message',{'typing','keyboard','code'}),
        (r'neural|transformer|computing|matrix|numerical|processor',{'cpu','microchip','computer','hardware'}),
        (r'attention|network|relationship|connect',{'network','cables','fiber','server'}),
        (r'chatgpt|artificial intelligence',{'computer','coding','cpu','typing'}),
        (r'electric|energy|renewable',{'power','electricity','grid'}),
        (r'planet|astronomy|space|universe',{'earth','orbit','space'}),
    ]:
        if re.search(pattern,text):terms|=extra
    candidates=[]
    for item in catalog['entries']:
        if item['role']!='broll' or item['path'] in used:continue
        title=item['title'].lower()
        if any(re.search(p,title) and not re.search(needed,text) for p,needed in [
            (r'hacker|cybersecurity',r'hacker|security|attack'),
            (r'stressed|frustrated',r'stress|frustrat|problem|limit|difficult|struggl'),
            (r'robot',r'robot|robotics'),(r'dollar|cash|stock market',r'money|finance|market|dollar|cash'),
            (r'earth|orbit',r'earth|planet|space|orbit'),
            (r'electricity|voltage|power grid',r'electricity|voltage|energy|renewable|power grid'),
        ]):continue
        overlap=terms&set(re.findall(r'[a-z]{3,}',title))
        if overlap:candidates.append((len(overlap),item))
    if not candidates:return None
    # Subject-dependent tie breaking avoids giving every topic the same first clip.
    import hashlib
    identity=shot.get('story',{}).get('identity','')
    item=max(candidates,key=lambda pair:(pair[0],hashlib.sha256((identity+pair[1]['relative']).encode()).hexdigest()))[1]
    used.add(item['path'])
    return dict(path=item['path'],kind='video',title=item['title'],creator='User supplied asset library',
                license='User supplied; original asset terms apply',source=item['relative'])


def choose_image(shot,catalog,used):
    terms=set(re.findall(r'[a-z0-9]{3,}',shot['narration'].lower()+' '+shot['query'].lower()))
    choices=[]
    for item in catalog['entries']:
        if item['role']!='image' or item['path'] in used or Path(item['path']).suffix.lower() not in {'.png','.jpg','.jpeg','.webp'}:continue
        overlap=terms&set(re.findall(r'[a-z0-9]{3,}',item['title'].lower()))
        if overlap:choices.append((len(overlap),item))
    if not choices:return None
    item=max(choices,key=lambda pair:pair[0])[1];used.add(item['path'])
    return dict(path=item['path'],kind='image',title=item['title'],creator='User supplied asset library',
        license='User supplied; original asset terms apply',source=item['relative'])
