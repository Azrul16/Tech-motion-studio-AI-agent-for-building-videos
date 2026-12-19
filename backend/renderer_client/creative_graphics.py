"""Semantic visual objects with distinct, seekable choreography per explanation."""
import html
import json
import re
import xml.etree.ElementTree as ET
import base64
from contextvars import ContextVar
from ..config import settings
from .semantic_direction import ENTITIES
from .context_illustrations import illustration
ARTWORK_POLICY=ContextVar('shot_artwork_policy',default=None)


def esc(value):return html.escape(str(value),quote=True)


def icon(name,css='brand-icon'):
    allowed=ARTWORK_POLICY.get()
    if allowed is not None and name.casefold() not in {n.casefold() for n in allowed}:
        return '' if css=='platform-icon' else f'<span class="name-mark {css}">{esc(name)}</span>'
    from ..media.artwork import asset_key
    slug=asset_key(name);folder=settings.ASSETS_DIR/'topic-icons';path=folder/f'{slug}.svg'
    ledger=folder/'sources.json'
    if ledger.is_file():
        entry=json.loads(ledger.read_text(encoding='utf-8')).get(slug,{})
        candidate=(folder/entry.get('file',path.name)).resolve()
        if candidate.is_relative_to(folder.resolve()):path=candidate
    if not path.is_file():return '' if css=='platform-icon' else f'<span class="name-mark {css}">{esc(name)}</span>'
    if path.suffix.lower() in {'.png','.jpg','.jpeg','.webp'}:
        mime='image/jpeg' if path.suffix.lower() in {'.jpg','.jpeg'} else 'image/'+path.suffix[1:].lower()
        return f'<img class="{css}" alt="{esc(name)}" src="data:{mime};base64,{base64.b64encode(path.read_bytes()).decode()}">'
    # Inline only inert vector geometry. No JS, embedded HTML or network references.
    root=ET.fromstring(path.read_text(encoding='utf-8'))
    ET.register_namespace('','http://www.w3.org/2000/svg')
    rules={}
    for node in root.iter():
        if node.tag.split('}')[-1]=='style':
            for cls,body in re.findall(r'\.([\w-]+)\s*\{([^}]+)\}',node.text or ''):
                rules[cls]={k.strip():v.strip() for k,v in (p.split(':',1) for p in body.split(';') if ':' in p)
                    if k.strip() in {'fill','opacity','clip-path','isolation'}}
    allowed={'svg','path','g','polygon','polyline','circle','rect','ellipse','line','defs','linearGradient','radialGradient','clipPath','stop','title'}
    for parent in root.iter():
        for cls in parent.attrib.get('class','').split():
            for key,value in rules.get(cls,{}).items():parent.set(key,value)
        for child in list(parent):
            if child.tag.split('}')[-1] not in allowed:parent.remove(child)
        for key in list(parent.attrib):
            if key.lower().startswith('on') or key.split('}')[-1] in {'href','style'}:del parent.attrib[key]
            elif 'url(' in parent.attrib[key] and not re.fullmatch(r'url\(#[\w-]+\)',parent.attrib[key]):del parent.attrib[key]
        if parent.attrib.get('fill')=='currentColor':parent.set('fill','#027DFD')
    root.set('class',css);root.set('aria-label',name);root.set('role','img')
    root.set('fill',root.attrib.get('fill','#027DFD'))
    return ET.tostring(root,encoding='unicode')


def device(label,index,subject):
    lower=label.lower()
    shape='phone' if lower in {'android','ios','smartphones'} else 'dashboard' if lower in {'toyota','cars'} else 'browser' if lower in {'web','browsers'} else 'desktop'
    if not label:shape=['phone','browser','desktop'][index%3]
    return f'<div class="device item {shape}" data-device="{index}"><div class="device-screen"><div class="app-accent"></div><div class="app-line"></div><div class="app-line short"></div><div class="app-tile"></div></div><div class="device-label">{icon(label,"platform-icon")}{esc(label)}</div></div>'


def symbol(label,css='concept-icon'):
    """Recognizable objects, never arbitrary initial-letter tiles."""
    from ..media.artwork import asset_key
    ledger=settings.ASSETS_DIR/'topic-icons/sources.json'
    if any(name.casefold()==label.casefold() for name in ENTITIES) or (ledger.is_file() and asset_key(label) in json.loads(ledger.read_text(encoding='utf-8'))):return icon(label,css)
    lower=label.lower()
    if re.search(r'widget|interface|app|layout',lower):
        paths='<rect x="12" y="10" width="76" height="80" rx="9"/><path d="M12 30h76M36 30v60M46 44h30M46 55h20M46 72h30"/>'
    elif re.search(r'engine|render|impeller|hardware|processor|comput',lower):
        paths='<rect x="24" y="24" width="52" height="52" rx="8"/><rect x="35" y="35" width="30" height="30" rx="4"/><path d="M35 12v12m15-12v12m15-12v12M35 76v12m15-12v12m15-12v12M12 35h12M12 50h12M12 65h12M76 35h12M76 50h12M76 65h12"/>'
    elif re.search(r'code|develop|language|compile|software',lower):
        paths='<path d="m32 27-24 23 24 23M68 27l24 23-24 23M58 16 42 84"/>'
    elif re.search(r'car|automotive|transport',lower):
        paths='<path d="m15 45 10-22h50l10 22v31H15Zm0 0h70M29 59h10m22 0h10M25 76v9m50-9v9"/>'
    elif re.search(r'web|global|world|ecosystem|network',lower):
        paths='<circle cx="50" cy="50" r="37"/><ellipse cx="50" cy="50" rx="17" ry="37"/><path d="M14 50h72M21 30h58M21 70h58"/>'
    elif re.search(r'phone|mobile|smartphone',lower):
        paths='<rect x="27" y="6" width="46" height="88" rx="10"/><path d="M40 15h20M44 84h12"/>'
    elif re.search(r'bank|financ|company|companies',lower):
        paths='<path d="m8 30 42-22 42 22ZM15 85h70M20 39v36m20-36v36m20-36v36m20-36v36"/>'
    elif re.search(r'solar|sun|energy',lower):
        paths='<circle cx="50" cy="50" r="21"/><path d="M50 6v13m0 62v13M6 50h13m62 0h13M19 19l10 10m42 42 10 10M19 81l10-10m42-42 10-10"/>'
    elif re.search(r'ocean|coral|reef|water',lower):
        paths='<path d="M7 30q14-18 28 0t28 0 28 0M7 50q14-18 28 0t28 0 28 0M7 70q14-18 28 0t28 0 28 0"/>'
    elif re.search(r'forest|tree|nature',lower):
        paths='<path d="m50 8-25 30h13L17 65h24v27h18V65h24L62 38h13Z"/>'
    else:return f'<span class="semantic-label">{esc(label)}</span>'
    return f'<svg class="{css}" viewBox="0 0 100 100" fill="none" stroke="#027dfd" stroke-width="4" stroke-linecap="round" stroke-linejoin="round" aria-label="{esc(label)}">{paths}</svg>'


def _graphic(shot):
    kind=shot['graphic'];s=shot.get('semantic',{});subject=s.get('subject','')
    labels=s.get('labels',[])[:6];variant=shot.get('variant',0)
    if kind=='metric-chart':
        data=s.get('chart_data',[])
        if not data:return None
        scale=max(abs(v['value']) for v in data) or 1
        return '<div class="evidence-chart">'+''.join(f'<div class="metric-row item"><div class="metric-caption"><span>{esc(v["label"])}</span><strong>{v["value"]:g}{esc(v["unit"])}</strong></div><div class="metric-bar" style="width:{abs(v["value"])/scale*100:.3f}%"></div></div>' for v in data[:6])+'</div>'
    if kind=='milestone':
        year=s.get('year','')
        if not re.fullmatch(r'(19|20)\d{2}',year):return None
        style=shot.get('production',{}).get('motion_recipe',{}).get('content','odometer')
        caption=esc(s.get('date',year).replace(year,'').strip(' ,'))
        caption+=((' Ã‚Â· ' if caption else '')+esc(' Ã‚Â· '.join(labels[:2])))
        if style!='odometer':
            digits=''.join(f'<span class="date-character">{digit}</span>' for digit in year)
            if style=='split-flap':
                body=''.join(f'<div class="flip-digit" data-layout-allow-overlap="true"><span>{digit}</span><span class="flip-face">{digit}</span><i></i></div>' for digit in year)
            elif style=='calendar-leaf':body=f'<div class="calendar-rings"><i></i><i></i></div><div class="calendar-year">{year}</div>'
            else:body=digits
            return f'<div class="milestone-stage"><div class="date-object date-{style}">{body}</div><div class="milestone-caption">{caption}</div></div>'
        digits=''.join('<div class="flap-cell"><div class="digit-tape" data-digit="'+digit+'">'+''.join(f'<span>{n%10}</span>' for n in range(20))+'</div><i class="flap-seam"></i></div>' for digit in year)
        date=s.get('date',year);date_label=date[:-4].strip(' ,') if date!=year else ''
        return f'<div class="milestone-stage"><div class="ceramic-counter">{digits}<b class="status-light"></b></div><div class="milestone-caption">{esc(date_label)}{(" Ã‚Â· " if date_label else "")}{esc(" Ã‚Â· ".join(labels[:2]))}</div></div>'
    if kind=='device-stage':
        platforms=labels or [subject]
        source_label='Impeller' if 'impeller' in s.get('source_text','').lower() else subject
        source_mark=symbol('rendering engine','brand-icon') if source_label=='Impeller' else icon(subject)
        if '<svg' not in source_mark and '<img' not in source_mark:source_mark=symbol('code','brand-icon')
        return f'<div class="device-universe" data-count="{len(platforms)}"><div class="source-code item">{source_mark}<span>{esc(source_label)}</span></div><svg class="distribution" preserveAspectRatio="none" viewBox="0 0 1000 500">'+''.join(f'<path class="flow-path" d="M500 100 Q500 190 {(i+.5)*1000/len(platforms):.1f} 290"/>' for i in range(len(platforms)))+'</svg><div class="device-fan">'+''.join(device(label,i,subject) for i,label in enumerate(platforms))+'</div></div>'
    if kind=='code-change':
        if s.get('code_mode')=='result':
            return '<div class="result-stage">'+device('iOS',0,subject)+'<svg class="live-confirmation item" viewBox="0 0 100 100"><circle cx="50" cy="50" r="43" fill="#d1fae5"/><path d="m25 50 18 18 34-38" fill="none" stroke="#059669" stroke-width="9" stroke-linecap="round" stroke-linejoin="round"/></svg></div>'
        language='Dart' if subject=='Flutter' or 'Dart' in s.get('entities',[]) else subject
        if language=='Dart':before=["Widget build(BuildContext context) {","  return Text('Hello');","}"];after=["Widget build(BuildContext context) {","  return Text('Hello, Flutter!');","}"]
        elif language in {'React','JavaScript'}:before=["export function App() {","  return <h1>Hello</h1>;","}"];after=["export function App() {","  return <h1>Hello, world!</h1>;","}"]
        elif language=='Python':before=["def greet():","    return 'Hello'"];after=["def greet():","    return 'Hello, world!'"]
        else:before=[label for label in labels[:3]];after=before
        context=s.get('source_text','').lower()
        is_reload='reload' in context or 'code changes' in context
        if language=='Dart' and 'null safety' in context:
            before=['String? name;','if (name != null) {','  print(name.length);','}'];after=before
        elif language=='Dart' and re.search(r'wasm|webassembly|compilation',context):
            before=['dart compile wasm app.dart'];after=['app.wasm']
        elif language=='Dart' and re.search(r'interoperab|native',context):
            before=['import \'dart:ffi\';','DynamicLibrary.open(\'native.dll\');'];after=before
        rows=''.join(f'<div class="code-row"><span class="code-before">{esc(a)}</span><span class="code-after">{esc(b)}</span></div>' for a,b in zip(before,after))
        preview=f'<div class="preview-phone item"><div class="phone-surface"><span class="preview-before">Hello</span><span class="preview-after">{esc("Hello, Flutter!" if language=="Dart" else "Hello, world!")}</span></div></div>' if is_reload else f'<div class="code-outcome item">{icon(language)}<span>{esc("WebAssembly" if "wasm" in context or "webassembly" in context else "Null safety" if "null safety" in context else "Native" if "native" in context else labels[0] if labels else subject)}</span></div>'
        return f'<div class="live-code"><div class="editor-window item"><div class="editor-dots"><i></i><i></i><i></i></div><pre>{rows}</pre></div><div class="reload-trace"></div>{preview}</div>'
    if kind=='brand-reveal':
        mark=icon(subject,'hero-mark')
        if '<svg' not in mark and '<img' not in mark:return illustration(shot)
        return f'<div class="brand-object"><div class="brand-shadow"></div><div class="brand-plaque item">{mark}</div></div>'
    if kind=='architecture':
        return '<div class="architecture-flow">'+''.join(f'<div class="architecture-part item"><div class="architecture-glyph">{symbol(label,"brand-icon")}</div><span>{esc(label)}</span></div>'+('<div class="flow-connector"><i class="flow-pulse"></i></div>' if i<len(labels)-1 else '') for i,label in enumerate(labels))+'</div>'
    if kind=='adoption':
        return '<div class="adoption-world">'+''.join(f'<div class="adoption-case item">{symbol(label,"company-mark")}'+(device('Toyota',i,subject) if re.search('toyota|infotain|automotive',label,re.I) else device('iOS',i,subject))+f'<span>{esc(label)}</span></div>' for i,label in enumerate(labels[:2]))+'</div>'
    if kind=='comparison':
        return '<div class="comparison-world">'+''.join(f'<div class="comparison-half item"><strong>{esc(label)}</strong><div class="compare-parts">'+''.join(f'<i class="compare-tile tile-{j}"></i>' for j in range(3 if i==0 else 1))+'</div></div>' for i,label in enumerate(labels[:2]))+'<div class="comparison-divider"></div></div>'
    if kind=='journey':
        return illustration(shot) or '<div class="journey-world"><svg viewBox="0 0 1000 350"><path class="journey-path" d="M90 270 C230 270 180 90 400 120 S650 290 900 80"/></svg>'+''.join(f'<div class="journey-stop item" style="left:{8+i*80/max(1,len(labels)-1):.1f}%;top:{[68,32,45,55,17][i%5]}%">{esc(label)}</div>' for i,label in enumerate(labels[:5]))+'</div>'
    if kind=='concept-focus':
        visual='<div class="concept-stage">'+''.join(f'<div class="semantic-object item">{symbol(label)}'+(f'<span>{esc(label)}</span>' if '<svg' in symbol(label) else '')+'</div>' for label in labels[:3])+'</div>'
        return visual if '<svg' in visual or '<img' in visual else illustration(shot)
    return None


def graphic(shot):
    token=ARTWORK_POLICY.set(shot.get('production',{}).get('artwork_allowed'))
    try:return _graphic(shot)
    finally:ARTWORK_POLICY.reset(token)


CSS = r'''
.semantic-stage{--ink:#11151c;--topic:#027dfd;color:var(--ink)}
.semantic-stage .brand-icon{width:72px;height:72px}.name-mark{font-size:32px;font-weight:750}
.semantic-stage .world{left:15%;top:34%;width:70%;height:44%}.semantic-stage h1{left:10%;top:17%;width:80%;font-size:78px}
.semantic-stage .world svg{overflow:visible}.milestone-stage{height:100%;display:flex;flex-direction:column;align-items:center;justify-content:center;gap:36px}
.ceramic-counter{display:flex;gap:14px;align-items:center;padding:36px 42px;border-radius:32px;background:linear-gradient(145deg,#fff,#e3e4e2);border:2px solid #fff;box-shadow:0 32px 32px #11151c24,inset 0 2px 0 #fff;transform-style:preserve-3d}
.flap-cell{width:112px;height:144px;position:relative;overflow:hidden;background:linear-gradient(#efefeb,#fff 49%,#d9dad5 50%,#f6f6f1);border:2px solid #666b68;border-radius:12px;box-shadow:inset 0 0 7px #11151c44}
.digit-tape span{display:block;height:144px;line-height:144px;text-align:center;font-size:120px;font-weight:650;font-variant-numeric:tabular-nums;color:#303431}
.flap-seam{position:absolute;top:50%;left:0;right:0;height:2px;background:#646b7860;box-shadow:0 2px 3px #fff}.status-light{width:18px;height:18px;border-radius:50%;background:#059669;box-shadow:inset 0 3px 4px #064e3b70,0 0 12px #05966930;margin-left:10px}
.milestone-caption{font-size:31px;text-align:center;color:#303b48;min-height:38px}.semantic-stage.family-milestone .world{top:24%;height:50%}
.device-universe{height:100%;position:relative}.source-code{position:absolute;top:-28px;left:43%;display:flex;gap:12px;align-items:center;font-size:27px;font-weight:650}.source-code .brand-icon{width:58px;height:58px}
.distribution{position:absolute;inset:0;width:100%;height:100%;fill:none;stroke:#027dfd;stroke-width:2;opacity:.45}.flow-path{stroke-dasharray:1200;stroke-dashoffset:1200}
.device-fan{position:absolute;left:0;right:0;top:46%;display:flex;align-items:center;justify-content:space-around;gap:24px}
.device{position:relative;flex:1;max-width:210px;min-width:0}.device-screen{height:126px;border:7px solid #303b48;border-radius:11px;background:#fff;padding:12px;box-shadow:12px 18px 25px #11151c14}.phone .device-screen{width:85px;height:156px;margin:auto;border-radius:18px;border-width:6px}.dashboard .device-screen{border-radius:45px 45px 10px 10px;border-width:12px;height:110px}.desktop .device-screen:after{content:'';position:absolute;width:44%;height:6px;background:#64748b;left:28%;top:132px;border-radius:5px}
.device-label{margin-top:20px;display:flex;align-items:center;justify-content:center;gap:9px;font-size:23px}.platform-icon{width:21px;height:21px}.app-accent{height:11px;width:44%;background:#027dfd;border-radius:4px;margin-bottom:11px}.app-line{height:5px;background:#d1d8df;width:85%;margin-bottom:8px;border-radius:4px}.app-line.short{width:55%}.app-tile{width:100%;height:35px;border-radius:5px;background:#e0f2fe}
.live-code{display:flex;align-items:center;justify-content:center;gap:70px;height:100%;position:relative}.editor-window{background:#fff;border:1px solid #d2d7df;border-radius:18px;box-shadow:0 22px 45px #11151c14;width:78%;padding:22px 26px;position:relative}.editor-dots{display:flex;gap:8px;margin-bottom:28px}.editor-dots i{width:10px;height:10px;border-radius:50%;background:#cbd5e1}.editor-dots i:first-child{background:#fb7185}.editor-window pre{font-family:MotionInter,monospace;font-size:24px;line-height:1.8;letter-spacing:-.6px;white-space:pre-wrap;margin:0}.code-row{position:relative;min-height:43px}.code-before{display:block}.code-after{position:absolute;top:0;left:0;color:#027dfd}.code-language{font-size:16px;color:#64748b;margin-top:20px}.preview-phone{width:165px;height:285px;flex-shrink:0;padding:8px;background:#303b48;border-radius:28px;box-shadow:12px 20px 30px #11151c20}.phone-surface{background:#fff;height:100%;border-radius:20px;position:relative;display:flex;align-items:center;justify-content:center;padding:15px;text-align:center;font-size:23px}.preview-after{position:absolute;inset:20%;display:flex;align-items:center;justify-content:center;color:#027dfd}.reload-trace{position:absolute;height:3px;width:70px;background:#027dfd;right:165px;top:50%}
.brand-object{height:100%;display:flex;align-items:center;justify-content:center;perspective:1400px}.brand-plaque{padding:45px 58px;border-radius:36px;background:linear-gradient(145deg,#fff,#e6e9ea);box-shadow:18px 28px 40px #11151c26,inset 0 0 0 2px #fff}.hero-mark{width:190px;height:190px;display:block}.brand-shadow{position:absolute;width:260px;height:30px;border-radius:50%;background:#11151c12;bottom:0}
.architecture-flow{display:flex;align-items:center;justify-content:center;height:100%;gap:20px}.architecture-part{display:flex;flex-direction:column;align-items:center;gap:25px;flex:1;min-width:0;font-size:27px;text-align:center}.architecture-glyph{height:120px;width:135px;display:flex;align-items:center;justify-content:center;background:linear-gradient(140deg,#fff,#e3e9ef);border-radius:24px;box-shadow:10px 20px 32px #11151c18;border:1px solid #fff;font-size:62px;color:#027dfd}.flow-connector{height:2px;flex:.6;background:#94a3b8;position:relative}.flow-pulse{position:absolute;left:0;top:-4px;height:10px;width:10px;background:#027dfd;border-radius:50%}
.adoption-world{display:flex;justify-content:center;align-items:center;gap:130px;height:100%}.adoption-case{display:flex;flex-direction:column;align-items:center;gap:25px;font-size:26px}.company-mark{width:95px;height:65px}.adoption-case .device{width:240px}.adoption-case .device-label{display:none}
.comparison-world{height:100%;display:flex;position:relative;gap:80px;align-items:center;justify-content:center}.comparison-half{width:40%;text-align:center;font-size:28px}.compare-parts{display:flex;gap:15px;justify-content:center;margin-top:45px}.compare-tile{width:70px;height:105px;border:2px solid #94a3b8;border-radius:10px;background:#e2e8f0}.comparison-half:nth-child(2) .compare-tile{background:#dbeafe;border-color:#027dfd;width:140px}.comparison-divider{position:absolute;left:50%;height:75%;width:2px;background:#cbd5e1}
.journey-world{height:100%;position:relative}.journey-world svg{position:absolute;inset:0;width:100%;height:100%}.journey-path{fill:none;stroke:#027dfd;stroke-width:4;stroke-dasharray:1500;stroke-dashoffset:1500}.journey-stop{position:absolute;font-size:30px;font-variant-numeric:tabular-nums;background:#f3f4f7;padding:8px 14px;border-radius:9px;box-shadow:0 5px 20px #11151c0b}
.concept-stage{height:100%;display:flex;align-items:center;justify-content:center;gap:80px}.semantic-object{display:flex;flex-direction:column;align-items:center;gap:24px;font-size:28px}.concept-icon,.concept-symbol{height:110px;width:110px}.concept-symbol{display:flex;align-items:center;justify-content:center;border-radius:22px;background:linear-gradient(140deg,#fff,#e2e8f0);box-shadow:10px 20px 30px #11151c18;font-size:60px;font-weight:750;color:#027dfd}
.code-outcome{display:flex;flex-direction:column;gap:25px;align-items:center;font-size:25px;min-width:170px}
.semantic-stage.phase-1 .live-code{flex-direction:row-reverse}.semantic-stage.phase-2 .preview-phone{width:210px;height:340px}.semantic-stage.phase-1 .brand-plaque{border-radius:50%;padding:50px}.semantic-stage.phase-2 .architecture-flow{gap:40px}.semantic-stage.phase-1 .concept-stage{flex-direction:row-reverse}.semantic-stage.phase-1 .ceramic-counter{padding:32px}
.semantic-stage.portrait h1{font-size:76px;top:18%}.semantic-stage.portrait .world{left:10%;top:39%;width:80%;height:36%}.semantic-stage.portrait.family-milestone .world{top:29%;height:35%}.portrait .ceramic-counter{gap:9px;padding:26px}.portrait .flap-cell{width:100px}.portrait .device-fan{flex-wrap:wrap;gap:45px 30px}.portrait .device{flex-basis:26%;max-width:200px}.portrait .source-code{top:-8%;left:35%}.portrait .distribution{height:70%}.portrait .live-code{flex-direction:column;gap:50px}.portrait .editor-window{width:100%}.portrait .preview-phone{height:245px;width:145px}.portrait .reload-trace{display:none}.portrait .architecture-flow{flex-wrap:wrap;gap:42px}.portrait .architecture-part{min-width:35%}.portrait .flow-connector{display:none}.portrait .adoption-world{gap:65px}.portrait .adoption-case .device{width:190px}.portrait .concept-stage{flex-wrap:wrap;gap:50px}
'''


CSS=re.sub(r'(?<![\w#.])\.portrait\b','#root.portrait',CSS.replace('.semantic-stage','#root'))
CSS=re.sub(r'#root\.phase-(\d+)',r'#root[data-phase="\1"]',CSS)
CSS=re.sub(r'#root\.family-([\w-]+)',r'#root[data-family="\1"]',CSS)
CSS=CSS.replace('#root.portrait','#root[data-orientation="portrait"]')
CSS+='''
.concrete-fallback,.context-illustration{width:100%;height:100%}.context-illustration{overflow:visible}
.result-stage{display:flex;align-items:center;justify-content:center;height:100%;gap:80px}.result-stage .device{flex:none;width:220px;max-width:220px}.result-stage .phone .device-screen{width:190px;height:350px;border-width:9px;padding:25px}.result-stage .device-label{display:none}.live-confirmation{width:120px;height:120px}.result-stage .app-tile{height:150px}
.source-code{left:calc(50% - 110px);width:220px;flex-direction:column;gap:8px;align-items:center}.device-universe[data-count="1"] .device-fan{top:28%}.device-universe[data-count="1"] .device{max-width:380px}.device-universe[data-count="1"] .phone .device-screen{width:180px;height:300px;border-width:9px;padding:22px}.device-universe[data-count="1"] .desktop .device-screen,.device-universe[data-count="1"] .browser .device-screen{height:230px}.device-universe[data-count="1"] .distribution{opacity:.2}.device-universe[data-count="2"] .phone .device-screen{width:130px;height:230px}
.milestone-stage{position:relative}.milestone-stage:before{content:'';position:absolute;width:min(90%,600px);height:240px;top:calc(50% - 150px);background:#ffffffb0;border:1px solid #dce4ec;border-radius:22px;box-shadow:0 24px 50px #11151c0a}.milestone-stage>div{position:relative}
.device-label{font-size:32px}.editor-window pre{font-size:31px}.architecture-part,.adoption-case,.comparison-half,.semantic-object{font-size:32px}.source-code{font-size:32px}.phone-surface{font-size:31px}.code-outcome{font-size:32px}
.evidence-chart{display:flex;flex-direction:column;gap:38px;justify-content:center;height:100%;padding:0 8%}.metric-caption{display:flex;justify-content:space-between;font-size:32px;margin-bottom:15px;gap:25px}.metric-caption strong{color:#027dfd}.metric-bar{height:25px;background:#027dfd;border-radius:6px}
.date-object{display:flex;position:relative;gap:10px;perspective:900px;font-size:130px;line-height:1.1;font-weight:750;font-variant-numeric:tabular-nums;color:#303431;transform-style:preserve-3d}.date-character{display:inline-block}.date-split-flap{padding:22px;background:#e3e5e4;border:1px solid #fff;border-radius:22px;box-shadow:0 25px 30px #11151c26}.flip-digit{width:105px;height:145px;position:relative;text-align:center;background:#f5f5f0;border:2px solid #646b78;border-radius:8px;overflow:hidden}.flip-face{position:absolute;inset:0;transform-origin:center center;background:linear-gradient(#fafafa,#d5d8d4);backface-visibility:hidden}.flip-digit i{position:absolute;top:50%;left:0;right:0;height:2px;background:#646b78}.date-calendar-leaf{display:block;min-width:470px;text-align:center;padding:65px 45px 35px;background:#fff;border-radius:14px;box-shadow:0 25px 40px #11151c20;border-top:24px solid #027dfd;transform-origin:top center}.calendar-rings{position:absolute;top:-45px;left:18%;right:18%;display:flex;justify-content:space-between}.calendar-rings i{height:42px;width:15px;background:#64748b;border:2px solid #cbd5e1;border-radius:9px}.date-type-sweep{overflow:hidden;border-bottom:3px solid #027dfd;padding-bottom:12px}.date-ceramic-stamp .date-character{background:#fff;padding:15px 10px;box-shadow:5px 15px 20px #11151c20;border-radius:10px}.date-card-turn{background:#fff;border-radius:22px;padding:45px;box-shadow:0 25px 35px #11151c20}.date-digit-cascade .date-character{background:#e0f2fe;border-radius:9px;padding:15px}.date-slot-reveal{overflow:hidden;background:#e2e8f0;padding:25px;border-radius:18px}.date-baseline-build{border-bottom:5px solid #027dfd;overflow:hidden}.date-paper-unfold{background:linear-gradient(90deg,#fff 49.5%,#e2e8f0 50%,#fff 50.5%);padding:40px;box-shadow:10px 20px 30px #11151c20;transform-origin:left center}
'''


def synchronized_object_cues(shot):
    cues=shot.get('visual_cues',{});code=''
    selectors={'device-stage':'.device','architecture':'.architecture-part','adoption':'.adoption-case','concept-focus':'.semantic-object','metric-chart':'.metric-row'}
    selector=selectors.get(shot['graphic'])
    if selector:
        for i,cue in enumerate(cues.get('objects',[])):
            if not cue:continue
            code+=f'{{const el=root.querySelectorAll({json.dumps(selector)})[{i}];if(el){{tl.fromTo(el,{{opacity:.45}},{{opacity:1,duration:.18,ease:"power2.out"}},{cue["start"]});const label=el.querySelector(".device-label")||el.querySelector(":scope > span");if(label){{tl.set(label,{{opacity:0}},0);tl.to(label,{{opacity:1,duration:.12}},{cue["start"]});}}}}}}'
    if shot['graphic']=='milestone' and cues.get('year'):
        year_at=cues['year']['start']
        code+='tl.fromTo(root.querySelectorAll(".digit-tape,.date-character,.calendar-year,.flip-digit>span"),{opacity:0},{opacity:1,duration:.12},'+str(year_at)+');'
        captions=[c['start'] for c in cues.get('objects',[]) if c]
        if captions:code+='tl.fromTo(root.querySelector(".milestone-caption"),{opacity:0},{opacity:1,duration:.15},'+str(max(captions))+');'
    return code


def choreography(shot):
    """Choreograph the explanation itself, independently of a camera move."""
    duration=shot['duration'];hold=max(.25,min(1.1,duration-1.85));kind=shot['graphic']
    camera=shot.get('production',{}).get('camera_movement',shot.get('camera','dolly-in'))
    recipe=shot.get('production',{}).get('motion_recipe',{})
    paths={
        'dolly-in':({'scale':.9,'y':15},{'scale':1.04,'y':0}),
        'pull-back':({'scale':1.08,'y':0},{'scale':.97,'y':0}),
        'truck-right':({'x':-65,'rotationY':-4},{'x':40,'rotationY':3}),
        'crane-up':({'y':45,'rotationX':7},{'y':-20,'rotationX':0}),
        'orbit-left':({'x':-25,'rotationY':-16,'rotationX':5},{'x':20,'rotationY':10,'rotationX':0}),
        'overhead-dive':({'y':-40,'rotationX':26,'scale':.92},{'y':10,'rotationX':0,'scale':1.03})}
    begin,end=paths.get(camera,paths['dolly-in'])
    common='tl.fromTo(root.querySelector(".world"),'+json.dumps(begin)+','+json.dumps({**end,'duration':max(.5,duration-1.2),'ease':'power3.inOut'})+',0);'
    entry=recipe.get('entry','rise')
    starts={'rise':{'opacity':.65,'y':35},'drop':{'opacity':.65,'y':-35},'left':{'opacity':.65,'x':-65},'right':{'opacity':.65,'x':65},
        'depth':{'opacity':.65,'z':-90,'scale':.85},'hinge':{'opacity':.65,'rotationX':25,'transformOrigin':'top'},
        'fan':{'opacity':.65,'rotationZ':-12,'scale':.75},'scatter':{'opacity':.65,'x':45,'y':-30,'rotationY':20}}
    common+='if(root.querySelector(".item"))tl.fromTo(root.querySelectorAll(".item"),'+json.dumps(starts[entry])+','+json.dumps({'opacity':1,'x':0,'y':0,'z':0,'scale':1,'rotationX':0,'rotationY':0,'rotationZ':0,'duration':.6,'stagger':.1,'ease':'power3.out'})+',0);'
    settle={'recede':{'scale':.97},'left':{'x':-15},'right':{'x':15},'lift':{'y':-12},'fold':{'rotationX':5},'hold':None}[recipe.get('exit','hold')]
    if settle:common+='tl.to(root.querySelector(".world"),'+json.dumps({**settle,'duration':.22,'ease':'power2.inOut'})+','+str(max(.3,duration-.25))+');'
    if shot.get('spoken_words'):
        common+=synchronized_object_cues(shot)
    year_cue=shot.get('visual_cues',{}).get('year')
    year_at=year_cue['start'] if year_cue else .12
    object_cues=[c for c in shot.get('visual_cues',{}).get('objects',[]) if c]
    caption_at=max((c['start'] for c in object_cues),default=min(.8,duration*.25))
    if kind=='milestone':
        style=recipe.get('content','odometer')
        if style!='odometer':
            moves={
                'split-flap':(".flip-face",{'rotationX':-100},{'rotationX':0}),
                'calendar-leaf':('.date-object',{'rotationX':-25,'opacity':.65},{'rotationX':0,'opacity':1}),
                'type-sweep':('.date-character',{'yPercent':110},{'yPercent':0}),
                'ceramic-stamp':('.date-character',{'z':350,'scale':2,'opacity':0},{'z':0,'scale':1,'opacity':1}),
                'card-turn':('.date-object',{'rotationY':-30,'opacity':.65},{'rotationY':0,'opacity':1}),
                'digit-cascade':('.date-character',{'y':-130,'rotationZ':-16,'opacity':0},{'y':0,'rotationZ':0,'opacity':1}),
                'slot-reveal':('.date-character',{'yPercent':-120},{'yPercent':0}),
                'baseline-build':('.date-character',{'scaleY':0,'transformOrigin':'bottom'},{'scaleY':1}),
                'paper-unfold':('.date-object',{'rotationY':-28,'scaleX':.8},{'rotationY':0,'scaleX':1})}
            selector,begin,end=moves[style]
            return common+'tl.fromTo(root.querySelectorAll('+json.dumps(selector)+'),'+json.dumps(begin)+','+json.dumps({**end,'duration':min(.45,max(.2,(year_cue['end']-year_cue['start'])*.5)) if year_cue else min(.85,max(.25,duration-1.5)),'stagger':.04,'ease':'power3.out'})+','+str(year_at if selector in {'.date-character','.flip-face'} else 0)+');'
        return common+f"""root.querySelectorAll('.digit-tape').forEach((el,i)=>{{tl.fromTo(el,{{y:-Number(el.dataset.digit)*144}},{{y:-(10+Number(el.dataset.digit))*144,duration:{min(.35,hold)}+i*.02,ease:'power3.inOut'}},{max(0,year_at-.08)}+i*.025)}});
        tl.fromTo(root.querySelector('.ceramic-counter'),{{rotationY:-12,rotationX:8,scale:.9}},{{rotationY:0,rotationX:0,scale:1,duration:.9,ease:'power3.out'}},0);
        tl.fromTo(root.querySelector('.milestone-caption'),{{opacity:0,y:12}},{{opacity:1,y:0,duration:.4,ease:'power2.out'}},{caption_at});"""
    if kind=='device-stage':return common+"tl.to(root.querySelectorAll('.flow-path'),{strokeDashoffset:0,duration:1.1,stagger:.08,ease:'power2.inOut'},.4);tl.fromTo(root.querySelectorAll('.device'),{x:(i)=>(i%2?-1:1)*100,rotationY:(i)=>(i%2?-1:1)*24,scale:.6},{x:0,rotationY:0,scale:1,duration:1,stagger:.1,ease:'back.out(1.1)'},.6);"
    if kind=='code-change':
        action_at=(shot.get('visual_cues',{}).get('action') or {}).get('start',min(.7,duration*.25))
        if shot.get('semantic',{}).get('code_mode')=='result':return common+'tl.fromTo(root.querySelector(".app-tile"),{backgroundColor:"#e0f2fe",scale:.95},{backgroundColor:"#b8e5d2",scale:1,duration:.35,ease:"power2.out"},'+str(action_at)+');'
        return common+f"tl.set(root.querySelectorAll('.code-after,.preview-after'),{{opacity:0}},0);tl.to(root.querySelectorAll('.code-before'),{{opacity:0,duration:.25}},{min(action_at+0,max(.1,duration-.5))});tl.to(root.querySelectorAll('.code-after'),{{opacity:1,duration:.35,stagger:.08}},{min(action_at+0.12,max(.1,duration-.5))});if(root.querySelector('.preview-before')){{tl.to(root.querySelector('.preview-before'),{{opacity:0,duration:.15}},{min(action_at+0.25,max(.1,duration-.5))});tl.to(root.querySelector('.preview-after'),{{opacity:1,duration:.3}},{min(action_at+0.35,max(.1,duration-.5))});}}tl.fromTo(root.querySelector('.reload-trace'),{{scaleX:0,transformOrigin:'left'}},{{scaleX:1,duration:.35,ease:'power2.inOut'}},{min(action_at+0.18,max(.1,duration-.5))});"
    if kind=='brand-reveal' and not shot.get('semantic',{}).get('illustration_kind'):return common+f"tl.fromTo(root.querySelector('.brand-plaque'),{{rotationY:-38,rotationX:14,z:-220}},{{rotationY:5,rotationX:-3,z:40,duration:{max(.6,duration-1.2)},ease:'power3.inOut'}},0);"
    if kind=='architecture':return common+"tl.fromTo(root.querySelectorAll('.flow-pulse'),{x:0,opacity:0},{x:60,opacity:1,duration:1.2,stagger:.25,ease:'power2.inOut'},.8);"
    if kind=='comparison':return common+"tl.fromTo(root.querySelectorAll('.compare-tile'),{scaleY:.1,transformOrigin:'bottom'},{scaleY:1,duration:.8,stagger:.15,ease:'power3.out'},.6);"
    if kind=='journey' and not shot.get('semantic',{}).get('illustration_kind'):return common+f"tl.to(root.querySelector('.journey-path'),{{strokeDashoffset:0,duration:{max(.7,duration-1.3)},ease:'power2.inOut'}},.25);"
    if kind=='metric-chart':return common+"tl.fromTo(root.querySelectorAll('.metric-bar'),{scaleX:0,transformOrigin:'left'},{scaleX:1,duration:1,stagger:.15,ease:'power3.out'},.3);"
    return common
