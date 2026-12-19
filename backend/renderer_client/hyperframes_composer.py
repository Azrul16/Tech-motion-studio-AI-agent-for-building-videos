"""Editable, deterministic multi-shot HTML/GSAP authoring for local HyperFrames."""
import html
import json
import shutil
import subprocess
import hashlib
from pathlib import Path

from ..config import settings
from ..media.asset_catalog import style_profile
from .creative_graphics import graphic as semantic_graphic, CSS as CREATIVE_CSS, choreography


def escape(value):
    return html.escape(str(value), quote=True)


def graphic_markup(shot, sid):
    original=semantic_graphic(shot)
    if original is not None:return original
    kind = shot['graphic']
    if kind in {'brand-reveal','concept-focus'}:raise ValueError(f"No related non-text visual is available for {sid}: {shot['narration']}")
    pattern=shot.get('graphic_pattern','default')
    labels = shot['keywords'][:5] or ['idea', 'context', 'result']
    if kind == 'containers':
        text=shot['narration'].lower()
        if 'virtual machine' in text or 'guest operating' in text:
            groups=[('Virtual machine',['Application','Guest OS','Hypervisor']),('Container',['Application','Dependencies','Shared kernel'])]
        elif 'backend' in text or 'database' in text or 'frontend' in text:
            groups=[('Backend',['Application']),('Database',['Data service']),('Frontend',['Web interface'])]
        elif 'image' in text or 'dependencies' in text or 'libraries' in text:
            groups=[('Docker image',['Code','Libraries','Dependencies'])]
        else:
            groups=[('Container A',['Application','Dependencies']),('Container B',['Application','Dependencies'])]
        size=900/len(groups)
        cards=''
        for i,(title,items) in enumerate(groups):
            x=40+i*size
            cards+=f'<g class="item"><rect x="{x}" y="60" width="{size-25}" height="330" rx="28" fill="#fff" stroke="#0055ff" stroke-width="3"/><text x="{x+24}" y="112" fill="#0055ff" font-size="30" font-weight="700">{escape(title)}</text>'
            for j,label in enumerate(items):
                cards+=f'<rect x="{x+20}" y="{145+j*70}" width="{size-65}" height="54" rx="12" fill="{["#dbeafe","#e0e7ff","#d1fae5"][j%3]}"/><text x="{x+36}" y="{181+j*70}" fill="#11151c" font-size="26">{escape(label)}</text>'
            cards+='</g>'
        if not ('virtual machine' in text or 'guest operating' in text):
            cards+='<g class="item"><rect x="40" y="425" width="875" height="70" rx="18" fill="#0055ff"/><text x="477" y="470" text-anchor="middle" fill="#fff" font-size="30">Host operating system / kernel</text></g>'
        return f'<svg class="container-diagram" viewBox="0 0 960 550" style="width:100%;height:100%;font-family:MotionInter,sans-serif">{cards}</svg>'
    if kind == 'tokens':
        words = shot['narration'].split()[:4 if pattern=='radial' else 8]
        return f'<div class="token-field token-{escape(pattern)}">' + ''.join(
            f'<div class="token item" style="--accent:{["#b9ff66","#9d8dff","#74d8ff"][i%3]}">{escape(word)}</div>'
            for i, word in enumerate(words)) + '</div>'
    if kind == 'network':
        lines = ''.join(f'<line class="connection" x1="{100+c*250}" y1="{70+r*95}" x2="{350+c*250}" y2="{70+n*95}"/>'
                        for c in range(3) for r in range(5) for n in range(5))
        nodes = ''.join(f'<circle class="node" cx="{100+c*250}" cy="{70+r*95}" r="{10 if c in (0,3) else 15}"/>'
                        for c in range(4) for r in range(5))
        packets = ''.join(f'<circle class="packet packet-{i}" cx="0" cy="0" r="5" fill="#fff"/>' for i in range(10))
        return f'<svg class="network" viewBox="0 0 1000 540">{lines}{nodes}{packets}</svg><div class="object-label">CONCEPTUAL CONNECTIONS</div>'
    if kind == 'matrix':
        cells = ''.join(f'<span class="cell item" style="background:hsl({160+(i%7)*14} 65% {19+(i*7%34)}%)"></span>' for i in range(56))
        return f'<div class="matrix matrix-{escape(pattern)}">{cells}</div>'
    if kind == 'bars':
        return f'<div class="chart chart-{escape(pattern)}">' + ''.join(f'<div class="bar-wrap"><div class="bar" style="height:{v}%;background:{"#0055ff" if i==0 else "#a5b4cf"}"></div><span>{escape(labels[i%len(labels)])}</span></div>' for i,v in enumerate([83,61,44,28,15])) + '</div>'
    if kind == 'layers':
        return '<div class="stack">' + ''.join(f'<div class="slab item" style="top:{i*55}px;z-index:{8-i};background:{["#b9ff66","#9d8dff","#74d8ff"][i%3]}"><span>{escape(labels[i%len(labels)])}</span><b>0{i+1}</b></div>' for i in range(5)) + '</div>'
    return f'<div class="constellation constellation-{escape(pattern)}">' + ''.join(f'<div class="concept item concept-{i}">{escape(label)}</div>' for i,label in enumerate(labels[:3 if pattern in ('chain','stack','path') else 4])) + '<div class="orbit-ring"></div></div>'


def build_composition(directory, shots, width, height, fps, duration, narration=None, caption_transcription=None):
    directory.mkdir(parents=True, exist_ok=True)
    assets = directory/'assets'
    assets.mkdir(exist_ok=True)
    shutil.copytree(settings.FONTS_DIR, assets/'fonts', dirs_exist_ok=True)
    gsap = settings.PROJECT_ROOT/'tools/node_modules/gsap/dist/gsap.min.js'
    if not gsap.exists():
        raise RuntimeError('Local GSAP is missing; run setup.bat')
    shutil.copy2(gsap, assets/'gsap.min.js')
    runtime = settings.ASSETS_DIR/'vendor/cinematic.js'
    sources = [settings.PROJECT_ROOT/'renderer-free/cinematic.mjs', settings.PROJECT_ROOT/'renderer-free/build-runtime.mjs']
    if not runtime.exists() or runtime.stat().st_mtime < max(p.stat().st_mtime for p in sources):
        subprocess.run([str(settings.RUNTIME_DIR/'node/node.exe'),str(sources[1])],cwd=settings.PROJECT_ROOT,check=True,timeout=60)
    shutil.copy2(runtime,assets/'cinematic.js')
    shutil.copy2(runtime.parent/'three.umd.js',assets/'three.umd.js')
    shutil.copy2(runtime.parent/'THREE-LICENSE.txt',assets/'THREE-LICENSE.txt')
    portrait = height > width
    style=style_profile()
    light=style['light']
    virtual_width, virtual_height = (1080,1920) if portrait else (1920,1080)
    hosts = []
    media_durations = {}
    composition_dir = directory/'compositions'
    composition_dir.mkdir(exist_ok=True)
    for index, shot in enumerate(shots):
        sid = shot['id']
        d = shot['duration']
        visual = '' if shot.get('media') else graphic_markup(shot, sid)
        has_3d = shot['graphic'] in ('network','layers') and not shot.get('media')
        if has_3d:
            visual = f'<canvas class="cinematic-canvas" width="{virtual_width}" height="{virtual_height}" style="width:100%;height:100%"></canvas>'
        media = shot.get('media')
        background = '<div class="backdrop"></div>'
        credit = 'PROCEDURAL MOTION / CONCEPTUAL ILLUSTRATION'
        if media:
            source = Path(media['path'])
            target = assets/(hashlib.sha256(str(source.resolve()).encode()).hexdigest()[:14]+source.suffix.lower())
            if not target.exists():
                shutil.copy2(source, target)
            src = 'assets/' + target.name
            if media['kind'] == 'video':
                if str(source) not in media_durations:
                    result = subprocess.run([settings.FFPROBE_PATH,'-v','error','-show_entries','format=duration','-of','json',str(source)],capture_output=True,text=True,timeout=20,check=True)
                    media_durations[str(source)] = float(json.loads(result.stdout).get('format',{}).get('duration',d))
                available = media_durations[str(source)]
                offset = min((index%7)*3,max(0,available-d-.1))
                background = f'<video id="{sid}-media" class="clip footage" data-start="0" data-duration="{d}" data-media-start="{offset}" data-track-index="0" src="{escape(src)}" muted playsinline></video>'
            else:
                background = f'<div class="photo-stage"><img id="{sid}-media" class="clip photo" data-start="0" data-duration="{d}" data-track-index="0" src="{escape(src)}" alt="{escape(media.get("title",""))}"></div>'
                if shot.get('background_media'):
                    back=Path(shot['background_media']['path'])
                    back_target=assets/(hashlib.sha256(str(back.resolve()).encode()).hexdigest()[:14]+back.suffix.lower())
                    if not back_target.exists():shutil.copy2(back,back_target)
                    background=f'<video id="{sid}-background" class="clip backplate" data-start="0" data-duration="{d}" data-track-index="0" src="assets/{escape(back_target.name)}" muted playsinline></video><div class="layer-wash"></div>'+background
            credit = f'{media.get("creator", "")} / {media.get("license", "")} / illustrative B-roll'
            visual = ''
        semantic = semantic_graphic(shot) is not None and not media
        heading = '' if semantic and shot['graphic']=='milestone' else (shot['headline'] or 'Inside the story')
        heading_words = ' '.join(f'<span class="word">{escape(w)}</span>' for w in heading.split())
        immersive = not media and index % 3 != 2
        camera = shot['camera']
        x0, x1 = (-120, 95) if camera in ('truck-right','orbit-left') else (40,-40)
        ry0, ry1 = (-28,18) if camera == 'orbit-left' else (16,-13)
        parameter=(shot.get('seed',index)%1009)/1009
        x0+=(parameter-.5)*38
        x1-=(parameter-.5)*23
        ry0+=(parameter-.5)*8
        reveal=shot.get('reveal','cascade')
        reveal_from={
            'rise':"{opacity:0,y:55}",
            'drop':"{opacity:0,y:-55}",
            'left':"{opacity:0,x:-120}",
            'right':"{opacity:0,x:120}",
            'hinge':"{opacity:0,rotationX:75,transformOrigin:'top'}",
            'cascade':"{opacity:0,x:0,y:70,z:0,scale:.92,rotationX:20,rotationY:0,rotationZ:0}",
            'fan':"{opacity:0,x:(i)=>140-i*35,y:20,z:0,scale:.4,rotationX:0,rotationY:0,rotationZ:(i)=>i*4-14}",
            'depth':"{opacity:0,x:0,y:0,z:-500,scale:.35,rotationX:0,rotationY:50,rotationZ:0}",
            'lateral':"{opacity:0,x:-150,y:0,z:0,scale:1,rotationX:0,rotationY:0,rotationZ:0}",
            'unfold':"{opacity:0,x:0,y:20,z:0,scale:.15,rotationX:65,rotationY:0,rotationZ:0}",
            'scatter':"{opacity:0,x:(i)=>Math.sin(i*2.1)*130,y:(i)=>Math.cos(i*1.8)*100,z:0,scale:.65,rotationX:0,rotationY:0,rotationZ:(i)=>(i%3-1)*30}",
        }[reveal]
        media_from={'scale':1.04,'x':0,'y':0}
        media_to={'scale':1.14,'x':0,'y':0}
        if camera=='pull-back':media_from,media_to=media_to,media_from
        if camera=='truck-right':media_from={'scale':1.12,'x':-virtual_width*.035,'y':0};media_to={'scale':1.12,'x':virtual_width*.035,'y':0}
        if camera in ('crane-up','overhead-dive'):media_from={'scale':1.12,'x':0,'y':virtual_height*.03};media_to={'scale':1.12,'x':0,'y':-virtual_height*.03}
        layout=shot.get('layout','hero-center')
        # Layered movement is independent of type; text lands while the explanatory object acts.
        script = f"""
        const tl = gsap.timeline({{paused:true}});
        const root = document.querySelector('#{sid}');
        {'window.TechMotion3D.mount(root.querySelector("canvas"),'+json.dumps(dict(kind=shot['graphic'],duration=d,start=shot['start'],variant=shot.get('variant',index),width=virtual_width,height=virtual_height,light=light,pattern=shot.get('graphic_pattern','flow'),layout=layout,camera=camera,seed=shot.get('seed',index)))+');' if has_3d else ''}
        tl.fromTo(root.querySelectorAll('.word'), {{opacity:0,y:46}}, {{opacity:1,y:0,duration:.55,stagger:.055,ease:'power4.out'}}, .08);
        tl.fromTo(root.querySelector('.world'), {{x:{x0},y:18,rotationY:{ry0},rotationX:7,scale:.88}}, {{x:{x1},y:-22,rotationY:{ry1},rotationX:-5,scale:1.06,duration:{max(.45,d-1.2)},ease:'power2.inOut'}}, 0);
        if(root.querySelector('.item')) tl.fromTo(root.querySelectorAll('.item'), {reveal_from}, {{opacity:1,x:0,y:0,z:0,scale:1,rotationX:0,rotationY:0,rotationZ:0,duration:.65,stagger:.025,ease:'power3.out'}}, .28);
        if(root.querySelector('.connection')) tl.fromTo(root.querySelectorAll('.connection'), {{strokeDashoffset:1200,opacity:0}}, {{strokeDashoffset:0,opacity:.45,duration:{max(.4,d*.65)},stagger:.004,ease:'power2.out'}}, .4);
        if(root.querySelector('.node')) tl.fromTo(root.querySelectorAll('.node'), {{opacity:.15,scale:.3,transformOrigin:'center center'}}, {{opacity:1,scale:1,duration:.5,stagger:.035,ease:'back.out(1.4)'}}, .25);
        if(root.querySelector('.bar')) tl.fromTo(root.querySelectorAll('.bar'), {{scaleY:.02,transformOrigin:'center bottom'}}, {{scaleY:1,duration:1.2,stagger:.12,ease:'power3.out'}}, .4);
        root.querySelectorAll('.packet').forEach((el,i)=>{{
          tl.fromTo(el,{{attr:{{cx:100,cy:70+(i%5)*95}},opacity:0}},{{attr:{{cx:850,cy:70+((i*3)%5)*95}},opacity:1,duration:{max(.25,d*.56)},ease:'power1.inOut'}},.65+(i%3)*.12);
        }});
        if(root.querySelector('.token-field')) tl.fromTo(root.querySelector('.token-field'),{{rotationY:-12,z:-140}},{{rotationY:15,z:60,duration:{d},ease:'power2.inOut'}},0);
        if(root.querySelector('.stack')) tl.fromTo(root.querySelector('.stack'),{{rotationX:16,rotationY:-14}},{{rotationX:-5,rotationY:16,duration:{d},ease:'power2.inOut'}},0);
        {'tl.fromTo(root.querySelector(".photo"), {scale:1.14,x:-20}, {scale:1.02,x:25,duration:'+str(d)+',ease:"power1.inOut"},0);' if media and media['kind']=='image' else ''}
        {'tl.fromTo(root.querySelector(".footage"),'+json.dumps(media_from)+','+json.dumps(dict(media_to,duration=d,ease='power2.inOut'))+',0);' if media and media['kind']=='video' else ''}
        {'tl.fromTo(root.querySelector(".photo-stage"),{x:100,rotationY:-22,scale:.88},{x:0,rotationY:5,scale:1,duration:'+str(max(.6,d-1.2))+',ease:"power3.out"},0);' if shot.get('background_media') else ''}
        window.__timelines = window.__timelines || {{}};
        window.__timelines['{sid}'] = tl;
        """
        if semantic:
            # Semantic objects own their action; do not apply the same world orbit to all.
            script=f"""const tl=gsap.timeline({{paused:true}});const root=document.querySelector('#{sid}');
            {'tl.fromTo(root.querySelectorAll(".word"),{opacity:0,y:30},{opacity:1,y:0,duration:.5,stagger:.05,ease:"power3.out"},.05);' if heading_words and index else ''}
            {choreography(shot)}
            window.__timelines=window.__timelines||{{}};window.__timelines['{sid}']=tl;"""
        scene = f'''<template><style>
        @font-face{{font-family:MotionInter;src:url('assets/fonts/Inter[opsz,wght].ttf')}}
        #root{{position:absolute;inset:0;overflow:hidden;color:#f4f5ef;font-family:MotionInter,sans-serif;background:#090b0e}}
        *{{box-sizing:border-box}} .scene-content{{position:absolute;inset:0;perspective:1400px}}
        .backdrop{{position:absolute;inset:0;background:radial-gradient(ellipse at 72% 34%,#283042 0%,#10141e 46%,#090b0e 80%)}}
        .grid{{position:absolute;inset:0;background-image:linear-gradient(#ffffff07 1px,transparent 1px),linear-gradient(90deg,#ffffff07 1px,transparent 1px);background-size:80px 80px}}
        .footage,.photo-stage{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}}
        .backplate{{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}}.layer-wash{{position:absolute;inset:0;background:#fafafad9}}
        .photo{{position:absolute;width:100%;height:100%;object-fit:cover}}
        .shade{{position:absolute;inset:0;background:linear-gradient(90deg,#090b0ee8,#090b0e10 85%),linear-gradient(0deg,#090b0eed,transparent 55%)}}
        .kicker{{position:absolute;left:6%;top:8%;font-size:{24 if portrait else 21}px;letter-spacing:5px;color:#b9ff66;font-weight:600}}
        .accent-rule{{position:absolute;top:15%;left:6%;height:4px;width:90px;background:#b9ff66}}
        h1{{position:absolute;left:6%;top:{'19%' if portrait else '20%'};width:{'88%' if portrait else ('76%' if media else ('85%' if immersive else '41%'))};font-size:{82 if portrait else (105 if media else (67 if immersive else 78))}px;line-height:1.08;letter-spacing:-3px;margin:0;font-weight:700;z-index:3}}
        .word{{display:inline-block;margin-right:.16em}} .word:last-child{{color:{'#70b8ff' if light and media else '#b9ff66'}}}
        .world{{position:absolute;left:{'10%' if portrait else ('16%' if immersive else '49%')};top:{'43%' if portrait else ('38%' if immersive else '20%')};width:{'80%' if portrait else ('68%' if immersive else '45%')};height:{'33%' if portrait else ('40%' if immersive else '57%')};transform-style:preserve-3d}}
        {'.world{left:0;top:12%;width:100%;height:76%}.cinematic-canvas{display:block}' if has_3d else ''}
        .token-field{{display:flex;flex-wrap:wrap;gap:18px;align-content:center;height:100%;justify-content:center}}
        .token-columns,.token-keycaps,.token-scatter{{display:grid;grid-template-columns:repeat(3,1fr);align-content:center;gap:20px}}.token-columns{{grid-template-columns:repeat(2,1fr)}}.token-strip,.token-ribbon{{flex-wrap:nowrap;gap:16px}}.token-radial{{position:relative;display:block}}.token-radial .token{{position:absolute;min-width:0;width:220px;margin-left:-110px;margin-top:-40px;text-align:center;font-size:27px;padding:20px}}.token-radial .token:nth-child(1){{left:50%;top:12%}}.token-radial .token:nth-child(2){{left:82%;top:50%}}.token-radial .token:nth-child(3){{left:50%;top:88%}}.token-radial .token:nth-child(4){{left:18%;top:50%}}
        .token-ribbon .token:nth-child(even){{margin-top:50px}}
        .token{{border:1px solid var(--accent);background:#151c24;box-shadow:8px 12px 0 #0004;border-radius:10px;padding:24px 27px;color:var(--accent);font-size:33px;min-width:110px}}
        .token small{{display:block;font-size:13px;color:#8d97a6;margin-bottom:12px;letter-spacing:2px}}
        .network{{width:100%;height:100%;overflow:visible}}.connection{{stroke:#9d8dff;stroke-width:2;stroke-dasharray:1200}}.node{{fill:#b9ff66;stroke:#e5ffb0;stroke-width:2}}
        .matrix{{display:grid;grid-template-columns:repeat(8,1fr);gap:8px;width:100%;height:87%}} .cell{{display:flex;justify-content:center;align-items:center;font-size:21px;border:1px solid #ffffff12;border-radius:4px;color:#edfff6}}
        .matrix-raster{{grid-template-columns:repeat(14,1fr);height:68%;margin-top:10%}}.matrix-column-scan{{grid-template-columns:repeat(7,1fr);gap:14px}}.matrix-split{{column-gap:22px;row-gap:6px}}.matrix-diagonal .cell:nth-child(9n+1){{border:3px solid #0055ff}}.matrix-sparse .cell:nth-child(3n){{opacity:.12}}
        .object-label{{margin-top:24px;font-size:15px;letter-spacing:2px;color:#b7c0cf;text-align:center}}
        .chart{{display:flex;align-items:flex-end;gap:30px;height:90%;padding:20px}}.bar-wrap{{height:100%;flex:1;display:flex;flex-direction:column;justify-content:flex-end;gap:16px}}.bar-wrap span{{font-size:16px;color:#dbe2ef}}.bar{{width:100%;border-radius:8px 8px 0 0;min-height:5px}}
        .chart-horizontal,.chart-comparison{{transform:rotate(-90deg);width:70%;height:100%;margin:auto}}.chart-selection{{gap:14px}}.chart-selection .bar{{border-radius:24px}}
        .stack{{position:relative;top:50px;left:8%;width:84%;height:100%;transform-style:preserve-3d}}.slab{{position:absolute;width:100%;height:120px;border:1px solid #ffffff5c;box-shadow:20px 30px 45px #0009;border-radius:10px;color:#0c1418;padding:22px 30px;font-size:32px;transform:skewY(-9deg)}}.slab b{{float:right;font-size:22px}}
        .constellation{{position:relative;width:100%;height:100%}}.concept{{position:absolute;background:#131b29;border:1px solid #8c7aff80;padding:24px 30px;border-radius:60px;color:#f5f2ff;font-size:30px;z-index:2}}.concept small{{color:#b9ff66;margin-right:20px;font-size:18px}}.concept-0{{left:2%;top:12%}}.concept-1{{right:0;top:33%}}.concept-2{{left:7%;top:55%}}.concept-3{{right:8%;top:74%}}.concept-4{{left:30%;top:92%}}.orbit-ring{{position:absolute;inset:0;border:1px solid #b9ff6655;border-radius:50%}}
        .constellation-chain .concept{{top:42%;right:auto;max-width:27%;font-size:25px}}.constellation-chain .concept-0{{left:0}}.constellation-chain .concept-1{{left:36%}}.constellation-chain .concept-2{{left:72%}}.constellation-stack .concept{{left:24%;right:auto;width:52%;text-align:center}}.constellation-stack .concept-0{{top:4%}}.constellation-stack .concept-1{{top:38%}}.constellation-stack .concept-2{{top:72%}}.constellation-hub .concept-0{{left:36%;top:40%}}.constellation-hub .concept-1{{right:0;top:0}}.constellation-hub .concept-2{{left:0;top:0}}.constellation-hub .concept-3{{right:10%;top:78%}}.constellation-path .concept-0{{left:2%;top:5%}}.constellation-path .concept-1{{right:2%;top:40%}}.constellation-path .concept-2{{left:12%;top:75%}}
        .constellation-radial .concept-0{{left:34%;top:0}}.constellation-radial .concept-1{{right:0;top:48%}}.constellation-radial .concept-2{{left:34%;top:92%}}.constellation-radial .concept-3{{left:0;top:48%}}
        .bottom{{position:absolute;left:6%;right:6%;bottom:12%;display:flex;justify-content:space-between;font-size:16px;letter-spacing:1px;color:#b9c1cc}}
        .credit{{max-width:75%;font-size:13px;line-height:1.5}}.progress{{position:absolute;bottom:8%;left:6%;right:6%;height:2px;background:#ffffff20}}.progress-fill{{height:100%;background:#b9ff66}}
        {f'''#root{{background:{style['background']};color:{style['text']}}}.backdrop{{background:{style['background']}}}.grid{{background-image:linear-gradient(#11151c09 1px,transparent 1px),linear-gradient(90deg,#11151c09 1px,transparent 1px);background-size:72px 72px}}.shade{{display:none}}.word:last-child{{color:{style['accent']}}}.token,.concept{{background:#fff;color:{style['text']};border-color:#cbd5e1;box-shadow:0 20px 40px #11151c0a}}.token small,.concept small{{color:{style['accent']}}}.orbit-ring{{border-color:#0055ff30}}.object-label,.bar-wrap span{{color:#475569}}.cell{{background:#dbeafe!important;border-color:#fff}}''' if light and not media else ''}
        {f'''#root{{color:{style['text']};background:{style['background']}}}.photo-stage{{inset:auto;left:48%;top:21%;width:44%;height:58%;border:14px solid #fff;box-shadow:0 24px 70px #11151c26;border-radius:16px;overflow:hidden}}.shade{{display:none}}h1{{width:38%;top:35%}}.word:last-child{{color:{style['accent']}}}''' if shot.get('background_media') and not portrait else ''}
        {f'''#root{{color:{style['text']};background:{style['background']}}}.photo-stage{{inset:auto;left:12%;top:44%;width:76%;height:34%;border:12px solid #fff;box-shadow:0 24px 70px #11151c26;border-radius:16px;overflow:hidden}}.shade{{display:none}}h1{{width:80%;top:19%}}.word:last-child{{color:{style['accent']}}}''' if shot.get('background_media') and portrait else ''}
        {'h1{left:56%;width:38%;top:28%}' if layout=='split-left' and not portrait and not media else ''}
        {'.world{left:6%;width:43%;top:22%;height:55%}' if layout=='split-left' and not portrait and not media and not has_3d else ''}
        {'h1{top:12%;left:8%;width:80%}' if layout=='wide-stage' and not portrait else ''}
        {'.world{left:8%;width:84%;top:34%;height:44%}' if layout=='wide-stage' and not portrait and not media and not has_3d else ''}
        {'h1{top:18%;left:12%;width:76%}' if layout=='diagonal' and not portrait else ''}
        {CREATIVE_CSS if semantic else ''}
        </style><div id="root" data-family="{escape(shot['graphic'])}" data-phase="{shot.get('semantic',{}).get('phase',0)}" data-orientation="{'portrait' if portrait else 'landscape'}" data-composition-id="{sid}" data-width="{virtual_width}" data-height="{virtual_height}">
        <div class="scene-content">{background}<div class="grid" data-layout-ignore="true"></div><div class="shade" data-layout-ignore="true"></div>
        {('<h1>'+heading_words+'</h1>') if heading_words else ''}<div class="world" data-layout-allow-overflow="true">{visual}</div>
        </div></div>
        <script>{script}</script></template>'''
        (composition_dir/f'{sid}.html').write_text(scene, encoding='utf-8')
        scale = width/virtual_width
        hosts.append(f'<div id="{sid}" class="clip" data-composition-id="{sid}" data-composition-src="compositions/{sid}.html" data-start="{shot["start"]}" data-duration="{d}" data-track-index="1" data-track-kind="graphics" data-width="{virtual_width}" data-height="{virtual_height}" style="position:absolute;left:0;top:0;width:{virtual_width}px;height:{virtual_height}px;transform:scale({scale});transform-origin:0 0"></div>')
    audio = ''
    if narration:
        shutil.copy2(narration, assets/'narration.wav')
        audio = f'<audio id="narration" class="clip" data-start="0" data-duration="{duration}" data-track-index="2" src="assets/narration.wav" data-volume="1"></audio>'
    if caption_transcription:
        from ..captions import build_caption_preview
        hosts.append(build_caption_preview(directory,caption_transcription,width,height,duration))
    index_html = f'''<!DOCTYPE html><html><head><meta charset="utf-8"><script src="assets/gsap.min.js"></script><script src="assets/three.umd.js"></script><script src="assets/cinematic.js"></script></head><body style="margin:0;background:#090b0e"><div id="main" data-composition-id="main" data-start="0" data-duration="{duration}" data-width="{width}" data-height="{height}" data-fps="{fps}">{''.join(hosts)}{audio}</div><script>window.__timelines=window.__timelines||{{}};window.__timelines.main=gsap.timeline({{paused:true}});</script></body></html>'''
    (directory/'index.html').write_text(index_html, encoding='utf-8')
    (directory/'shot-plan.json').write_text(json.dumps(shots, indent=2, ensure_ascii=False), encoding='utf-8')
    (directory/'style-profile.json').write_text(json.dumps(style,indent=2),encoding='utf-8')
    icon_sources=settings.ASSETS_DIR/'topic-icons/sources.json'
    if icon_sources.is_file():
        from ..media.artwork import asset_key
        slugs={asset_key(name) for shot in shots for name in
            ([shot.get('semantic',{}).get('subject')]+shot.get('semantic',{}).get('entities',[])) if name}
        sources=json.loads(icon_sources.read_text(encoding='utf-8'))
        (directory/'artwork-credits.json').write_text(json.dumps({k:v for k,v in sources.items() if k in slugs},indent=2),encoding='utf-8')
    signatures=[s.get('visual_signature') for s in shots if s.get('visual_signature')]
    (directory/'variety-report.json').write_text(json.dumps({'shots':len(shots),'unique_treatments':len(set(signatures)),
        'duplicate_treatments':sorted({s for s in signatures if signatures.count(s)>1}),
        'graphic_patterns':sorted({s.get('graphic_pattern','default') for s in shots}),
        'camera_paths':sorted({s['camera'] for s in shots}),
        'scope':'Parameter and structure audit; human visual review remains necessary'},indent=2),encoding='utf-8')
    (directory/'SPEC.md').write_text(f'''# Editorial motion specification
{len(shots)} shots; {duration:.3f}s; {width}x{height}; {fps}fps.
Shots capped at 4.5 seconds and timed to narration. Scene objects and media choices derive from the script's meaning.
Camera moves: dolly, truck, crane and perspective orbit. Word stagger 55ms, entrance 550ms, exit 160ms.
Palette: {style['background']}, text {style['text']}, accent {style['accent']}. Local Inter fonts.
Banned: full-film still-image zoom, bullet slides, unrelated stock footage, unsupported factual values.
See shot-plan.json for frame bounds, search queries, sources, graphic choices and camera directions.
''', encoding='utf-8')
    return directory/'index.html'
