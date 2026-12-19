"""Narration-grounded visual grammar. No scene-index based subject selection."""
import hashlib
import re
from collections import Counter

# These are identifiers, not downloaded/executed code. Artwork is resolved locally.
ENTITIES = {
    'Flutter': (r'\bflutter\b', 'flutter'), 'Dart': (r'\bdart\b', 'dart'),
    'Google': (r'\bgoogle\b', 'google'), 'Android': (r'\bandroid\b', 'android'),
    'iOS': (r'\bios\b|\biphone\b', 'apple'), 'Web': (r'\bweb\b|browser', 'html5'),
    'Windows': (r'\bwindows\b', 'windows'), 'macOS': (r'\bmacos\b|\bmacbook\b', 'apple'),
    'Linux': (r'\blinux\b', 'linux'), 'Toyota': (r'\btoyota\b', 'toyota'),
    'Nubank': (r'\bnubank\b', 'nubank'), 'Docker': (r'\bdocker\b', 'docker'),
    'Python': (r'\bpython\b', 'python'), 'React': (r'\breact\b', 'react'),
    'Rust': (r'\brust\b', 'rust'), 'Kubernetes': (r'\bkubernetes\b', 'kubernetes'),
    'JavaScript': (r'\bjavascript\b', 'javascript'), 'GitHub': (r'\bgithub\b', 'github'),
    'ChatGPT': (r'\bchatgpt\b', 'openai'), 'Blender': (r'\bblender\b', 'blender'),
}
FAMILIES = {'milestone','metric-chart','device-stage','code-change','brand-reveal','architecture',
            'comparison','adoption','journey','concept-focus',
            'containers','tokens','network','layers','matrix','bars','orbit'}
DATE = re.compile(r'\b(?:(January|February|March|April|May|June|July|August|September|October|November|December)\s+(?:(\d{1,2}),?\s+)?)?((?:19|20)\d{2})\b', re.I)


def chart_values(text):
    values=[]
    for match in re.finditer(r'(?P<value>\d+(?:\.\d+)?)\s*(?P<unit>%|milliseconds|seconds|million|billion|GB|MB|ms)(?=$|[^a-zA-Z])',text,re.I):
        label=' '.join(text[:match.start()].strip(' ,:;').split()[-3:])
        values.append({'value':float(match.group('value')),'unit':match.group('unit'),
            'label':label,'source':match.group(0)})
    return values


def entities_in(text):
    return [name for name,(pattern,_) in ENTITIES.items() if re.search(pattern,text,re.I)]


def story_profile(script):
    from .editorial import keywords
    counts=Counter({name:len(re.findall(pattern,script,re.I)) for name,(pattern,_) in ENTITIES.items()})
    # Platforms describe the outputs, not the central subject of a film.
    subject=next((name for name,n in counts.most_common() if n and name not in {'Web','Android','iOS','Windows','macOS','Linux'}),None)
    if not subject:subject=' '.join(keywords(script,2)).title() or 'The story'
    years=list(dict.fromkeys(m.group(3) for m in DATE.finditer(script)))
    return {'subject':subject,'entities':entities_in(script),'years':years,
            'story_kind':'evolution' if len(years)>=3 else 'explanation',
            'identity':hashlib.sha256(script.encode()).hexdigest()[:16]}


def direct_shot(text, context, profile, part=0, parts=1):
    """Select what the picture explains before selecting a camera or transition."""
    from .editorial import headline,keywords,media_query
    lower=context.lower();local=text.lower();subject=profile['subject']
    entities=list(dict.fromkeys(entities_in(context)+[name for name in profile.get('brand_entities',[])
        if re.search(r'(?<!\w)'+re.escape(name)+r'(?!\w)',context,re.I)]))
    dates=list(DATE.finditer(context))
    years=[m.group(3) for m in dates]
    detail={'subject':subject,'entities':entities,'year':None,'date':None,
            'labels':entities[:6] or keywords(context,4),'intent':context,
            'source_text':context,'provenance':'narration-grounded semantic planner'}
    metrics=chart_values(context)
    query,broad=media_query(context,subject)
    title=headline(text);family=None;kind='graphic';action='assemble'
    if dates and DATE.search(text):
        # Each milestone is a hero object; other parts illustrate what changed.
        date=next((m for m in dates if m.group(0).lower() in local),dates[0])
        detail.update(year=date.group(3),date=date.group(0))
        family='milestone';title='';action='odometer'
        versions=re.findall(r'\b(?:Flutter|Dart|Python|React|Docker)\s+\d+(?:\.\d+){0,2}',context,re.I)
        detail['labels']=versions[:2] or [subject]
        codename=re.search(r'codenamed\s+([A-Z][\w-]+)',context)
        event_name=re.search(re.escape(date.group(3))+r'[,\s:]+((?:Project\s+)?[A-Z][\w-]+)',context)
        if codename:detail['labels']=[codename.group(1)]
        elif not versions and event_name:detail['labels']=[event_name.group(1)]
        query=f'{subject} '+('launch' if versions else 'history')
    elif metrics and len({m['unit'].casefold() for m in metrics})==1:
        family='metric-chart';action='measure-reveal';title=' '.join(keywords(context,3))
        detail['chart_data']=metrics
    elif subject in entities and re.search(r"we.re exploring|welcome to|introducing|today.*explor",lower):
        family='brand-reveal';action='mark-assemble';title=subject;detail['labels']=[subject]
    elif re.search(r'hot reload|code changes|refactor|compile|compilation|null safety|language features|interoperab',lower):
        family='code-change';action='live-update'
        title='Hot reload' if 'hot reload' in lower else 'Live update' if 'code changes' in lower else 'Compile for web' if 'compil' in lower else 'Native interoperability' if re.search('native|interoperab',lower) else 'Language evolves'
        if 'code changes' in lower and 'hot reload' not in lower:detail['code_mode']='result'
        detail['labels']=[title,subject]
        query=f'{subject} developer code editor'
    elif re.search(r'single codebase|six major|smartphones|platforms|android and ios|web support|\bdevices\b|\bcomputers\b|\bcars\b|\bbrowsers\b',lower) or len([n for n in entities if n in {'Android','iOS','Web','Windows','macOS','Linux'}])>=2:
        family='device-stage';action='fan-out';title='One codebase' if 'codebase' in lower else 'Android rendering' if 'impeller' in lower else 'Platform support' if 'support' in lower else 'Across devices'
        detail['labels']=[n for n in entities if n in {'Android','iOS','Web','Windows','macOS','Linux'}]
        detail['labels']+= [label for word,label in [('smartphones','Smartphones'),('computers','Computers'),('cars','Cars')] if word in lower]
        if not detail['labels']:detail['labels']=['']*6 if 'six' in lower else ['']*3
        query=f'{subject} cross platform application';broad=f'{subject} application'
    elif re.search(r'nubank|toyota|companies|banking|automotive|infotainment|real.world',lower):
        family='adoption';action='match-cut';title='In the real world'
        detail['labels']=[n for n in entities if n in {'Toyota','Nubank'}] or ([label for pattern,label in [('banking','Digital banking'),('automotive|infotainment','Infotainment')] if re.search(pattern,lower)]) or keywords(context,3)
        query='car infotainment dashboard' if re.search('toyota|automotive|infotainment',lower) else f'{subject} banking app'
        broad=query;kind='footage' if part%2 else 'graphic'
    elif re.search(r'architecture|rendering engine|widget|impeller|graphics performance',lower):
        family='architecture';action='trace-flow';title='Rendering in motion'
        detail['labels']=[label for label,pattern in [('Dart',r'\bdart\b'),('Widgets',r'widget'),('Impeller',r'impeller'),('Rendering engine',r'rendering engine')] if re.search(pattern,lower)] or keywords(context,3)
    elif re.search(r'\bversus\b|\bvs\b|compared|traditional|limitations|before and after',lower):
        family='comparison';action='split-reveal';title='A different approach'
        detail['labels']=['Traditional','Cross-platform'] if 'cross' in lower or subject=='Flutter' else keywords(context,2)
    elif re.search(r'transformed|chapter|ecosystem|from.*project.*to',lower) and not dates:
        family='journey';action='path-build';title=subject
        detail['labels']=profile['years'][-5:] or entities[:4] or keywords(context,3)
    elif re.search(r'hello everyone|welcome back|thank.*watch|like.*subscribe|goodbye|stay curious',lower) or (subject in entities and re.search(r'explor|introduc|what.*think|future|started',lower)):
        family='brand-reveal';action='mark-assemble';title=subject
        detail['labels']=[subject]
    else:
        family='concept-focus';title=' '.join((entities or keywords(text,3))[:3]) or subject
        detail['labels']=entities[:3] or keywords(context,3)
        # Relevant human/work inserts are chosen by narration, not every fourth shot.
        if re.search(r'developer|build|development|learning|working|team',local) and part>0:
            kind='footage';query=f'{subject} software developer coding'
        if re.search(r'like|subscribe|watching|comments|goodbye',lower):
            family='brand-reveal';title=subject;detail['labels']=[subject]
    # Keep mature, specific legacy diagrams for topics they actually explain.
    if subject!='Flutter' and not dates and family=='concept-focus':
        rules=[(r'docker|container|kernel|dependencies','containers'),
               (r'attention|neural|network','network'),(r'embedding|matrix','matrix'),
               (r'tokens?|sentence','tokens'),(r'layer|transformer','layers')]
        family=next((graphic for pattern,graphic in rules if re.search(pattern,lower)),family)
    detail.update(action=action,years=years)
    if re.search(r'developer|developers|companies|banking|automotive|infotainment|real.world',lower) and family in {'concept-focus','adoption'}:
        kind='footage'
    if family=='journey' or (family=='comparison' and re.search(r'limit|difficult|frustrat',lower)):
        kind='footage';query=f'{subject} software developer' if subject in ENTITIES else query
    if re.search(r'hello everyone|welcome back|thank.*watch|goodbye|stay curious',lower):
        family='concept-focus';kind='graphic';action='context-illustration'
    if re.search(r'hello everyone|welcome back',lower):title='Welcome'
    elif re.search(r'comments|what do you think',lower):title='Join the discussion'
    elif re.search(r'like.*share.*subscribe',lower):title='Like, share, subscribe'
    elif re.search(r'thank.*watch',lower):title='Thank you'
    elif re.search(r'stay curious',lower):title='Stay curious'
    elif re.search(r'goodbye',lower):title='Until next time'
    detail['phase']=part
    if part>0 and family=='device-stage':
        focused=[n for n in entities_in(text) if n in detail['labels']]
        if focused:detail['labels']=focused
        if part==parts-1 and parts>=3:
            kind='footage'
            query='car infotainment dashboard' if re.search(r'cars|toyota|automotive',local) else f'{subject} application developer smartphone'
    elif part>0 and family=='code-change' and re.search(r'hot reload|code changes',lower):
        kind='footage';query=f'{subject} developer code editor'
    elif part>0 and family=='architecture':
        focus=[label for label in detail['labels'] if label.lower() in local]
        if focus:detail['labels']=focus
    return dict(graphic=family,headline=title,kind=kind,query=query,broad_query=broad,
                semantic=detail,keywords=keywords(context,5))
