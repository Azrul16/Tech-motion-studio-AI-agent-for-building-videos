"""Concrete fallback objects. Unsupported subjects fail instead of becoming text slides."""
import re


def illustration(shot):
    semantic=shot.get('semantic',{});text=(shot['narration']+' '+semantic.get('subject','')).lower()
    base='<svg class="context-illustration" data-visual-object="true" viewBox="0 0 1000 560" fill="none" xmlns="http://www.w3.org/2000/svg">'
    dark='#243447';blue='#027dfd';pale='#dcefff'
    if re.search(r'keep learning|keep building|stay curious',shot['narration'],re.I):
        kind='learning'
        body=f'<g class="item"><path d="M150 155q175-80 350 0 175-80 350 0v280q-175-80-350 0-175-80-350 0Z" fill="white" stroke="{dark}" stroke-width="8"/><path d="M500 155v280M205 220l230 40m-230 25 230 40m-230 25 230 40M565 260l230-40m-230 105 230-40m-230 105 230-40" stroke="{blue}" stroke-width="7"/></g>'
    elif re.search(r'like|subscribe|share|comments|thank|goodbye|watching',shot['narration'],re.I):
        kind='conversation'
        body=f'<g class="item"><path d="M190 120h470a32 32 0 0 1 32 32v200a32 32 0 0 1-32 32H360l-100 76v-76h-70a32 32 0 0 1-32-32V152a32 32 0 0 1 32-32Z" fill="white" stroke="{dark}" stroke-width="7"/><circle cx="290" cy="250" r="22" fill="{blue}"/><circle cx="420" cy="250" r="22" fill="{blue}"/><circle cx="550" cy="250" r="22" fill="{blue}"/></g><g class="item"><circle cx="750" cy="340" r="110" fill="{pale}" stroke="{blue}" stroke-width="5"/><path d="m725 285 80 55-80 55Z" fill="{blue}"/></g>'
    elif re.search(r'flutter|dart|code|software|develop|framework|computer|program|reload|web|application|language|hello|welcome|experiment|project|ecosystem|architect|learning|chatgpt|neural|artificial|transformer|python|react|rust|docker',text):
        if re.search(r'architecture|engine|impeller|graphics|rendering',text):
            kind='rendering-pipeline'
            body=''
            for i,(x,y) in enumerate([(140,150),(410,200),(700,110)]):
                body+=f'<g class="item"><rect x="{x}" y="{y}" width="180" height="210" rx="24" fill="white" stroke="{dark}" stroke-width="6"/><rect x="{x+35}" y="{y+45}" width="110" height="100" rx="12" fill="{pale}" stroke="{blue}" stroke-width="5"/>'
                for k in range(4):body+=f'<path d="M{x+45+k*30} {y+25}v20M{x+45+k*30} {y+145}v20" stroke="{dark}" stroke-width="5"/>'
                body+='</g>'
            body+=f'<path class="illustration-trace" d="M320 260h65v45h25M590 300h60V215h50" stroke="{blue}" stroke-width="6" stroke-dasharray="900"/>'
        elif re.search(r'build|journey|ecosystem|evolution|framework|project|experiment',text):
            kind='framework-assembly'
            body=''
            for i,(x,y) in enumerate([(150,285),(360,230),(570,175)]):
                body+=f'<g class="item"><path d="m{x} {y} 190-70 135 55-190 75Z" fill="{[pale,"#b8dcff","#7cbfff"][i]}" stroke="{dark}" stroke-width="4"/><path d="m{x} {y}v70l135 60v-70Zm135 60 190-75v70l-190 75Z" fill="white" stroke="{dark}" stroke-width="4"/></g>'
        else:
            kind='developer-workbench'
            body=f'<g class="item"><rect x="175" y="85" width="590" height="325" rx="22" fill="white" stroke="{dark}" stroke-width="8"/><path d="M175 135h590" stroke="{dark}" stroke-width="5"/><circle cx="208" cy="109" r="7" fill="#fb7185"/><circle cx="235" cy="109" r="7" fill="#fbbf24"/><circle cx="262" cy="109" r="7" fill="#34d399"/><path d="m340 210-60 50 60 50M580 210l60 50-60 50M500 185l-55 150" stroke="{blue}" stroke-width="15" stroke-linecap="round"/><path d="M415 410v55m-90 0h240M105 485h790" stroke="{dark}" stroke-width="10" stroke-linecap="round"/></g><g class="item"><rect x="725" y="265" width="115" height="210" rx="22" fill="{dark}"/><rect x="735" y="280" width="95" height="174" rx="12" fill="{pale}"/><rect x="752" y="310" width="60" height="45" rx="9" fill="{blue}"/></g>'
    elif re.search(r'ocean|coral|reef|water',text):
        kind='ocean'
        body=f'<g class="item"><path d="M90 190q95-90 190 0t190 0 190 0 190 0M90 290q95-90 190 0t190 0 190 0 190 0M90 390q95-90 190 0t190 0 190 0 190 0" stroke="{blue}" stroke-width="18" stroke-linecap="round"/><path d="M445 400v-140m0 75-75-60m75 15 80-80" stroke="{dark}" stroke-width="14" stroke-linecap="round"/></g>'
    elif re.search(r'solar|energy|sun|electric',text):
        kind='solar-energy'
        body=f'<g class="item"><circle cx="740" cy="150" r="70" fill="#fbbf24"/><path d="m130 220 400-40 110 230-400 40Z" fill="{pale}" stroke="{dark}" stroke-width="7"/><path d="m265 207 107 230m30-247 108 230M175 300l397-40M205 375l400-40" stroke="{blue}" stroke-width="5"/><path d="m370 435-25 60m145-80 30 80" stroke="{dark}" stroke-width="9"/></g>'
    elif re.search(r'forest|tree|nature',text):
        kind='forest'
        body=''.join(f'<g class="item"><path d="m{x} 75-120 170h60l-110 145h125v110h90V390h125L{x+60} 245h60Z" fill="{pale if i%2 else "#b5e6d2"}" stroke="{dark}" stroke-width="5"/></g>' for i,x in enumerate([260,520,760]))
    else:return None
    variant=semantic.get('illustration_variant',0)
    if kind=='developer-workbench' and variant%3==1:
        body=f'<g class="item"><path d="M240 100h520v290H240Z" fill="white" stroke="{dark}" stroke-width="8"/><path d="m240 390-95 95h710l-95-95Z" fill="{pale}" stroke="{dark}" stroke-width="7"/><path d="m385 180-65 55 65 55m225-110 65 55-65 55M530 160l-60 155" stroke="{blue}" stroke-width="14"/><path d="M285 418h430m-460 30h490" stroke="{dark}" stroke-width="6"/></g>'
    elif kind=='developer-workbench' and variant%3==2:
        body=f'<g class="item"><rect x="210" y="70" width="370" height="420" rx="25" fill="white" stroke="{dark}" stroke-width="8"/><rect x="245" y="110" width="300" height="110" rx="15" fill="{pale}"/><rect x="245" y="255" width="135" height="160" rx="15" fill="{blue}"/><rect x="410" y="255" width="135" height="160" rx="15" fill="{pale}"/></g><g class="item"><rect x="660" y="190" width="140" height="280" rx="25" fill="white" stroke="{dark}" stroke-width="8"/><rect x="682" y="230" width="96" height="100" rx="10" fill="{blue}"/><path d="M690 365h80m-80 35h55" stroke="{dark}" stroke-width="8"/></g>'
    elif kind=='framework-assembly' and variant%3==1:
        body=f'<g class="item"><rect x="355" y="55" width="290" height="110" rx="22" fill="{blue}"/><path d="M500 165v90M225 255h550M225 255v70m275-70v70m275-70v70" stroke="{dark}" stroke-width="7"/></g>'
        for x in (115,390,665):body+=f'<g class="item"><rect x="{x}" y="325" width="220" height="150" rx="20" fill="white" stroke="{dark}" stroke-width="6"/><rect x="{x+28}" y="355" width="165" height="35" rx="8" fill="{pale}"/><rect x="{x+28}" y="410" width="100" height="35" rx="8" fill="{blue}"/></g>'
    elif kind=='framework-assembly' and variant%3==2:
        body=f'<g class="item"><path d="M140 150V95h230l55 65h440v315H140Z" fill="white" stroke="{dark}" stroke-width="7"/><path d="M140 160h725" stroke="{dark}" stroke-width="5"/></g>'
        for i,x in enumerate((240,445,650)):body+=f'<g class="item"><rect x="{x}" y="230" width="125" height="170" rx="12" fill="{pale}" stroke="{blue}" stroke-width="5"/><path d="M{x+25} 275h75M{x+25} 310h55M{x+25} 345h65" stroke="{blue}" stroke-width="6"/></g>'
    elif kind=='conversation' and variant%3==1:
        body=f'<g class="item"><path d="m280 280 420-140M280 280l420 140" stroke="{dark}" stroke-width="12"/><circle cx="260" cy="280" r="95" fill="white" stroke="{blue}" stroke-width="9"/><circle cx="730" cy="125" r="85" fill="{pale}" stroke="{blue}" stroke-width="8"/><circle cx="730" cy="435" r="85" fill="{pale}" stroke="{blue}" stroke-width="8"/></g>'
    elif kind=='conversation' and variant%3==2:
        body=f'<g class="item"><path d="M340 445V245l115-160c45-30 80 10 55 75l-25 70h220c60 0 70 35 50 80l-55 135H340Z" fill="white" stroke="{dark}" stroke-width="9"/><rect x="210" y="245" width="100" height="200" rx="18" fill="{blue}"/><circle cx="260" cy="400" r="10" fill="white"/></g>'
    shot.setdefault('semantic',{})['illustration_kind']=kind
    return '<div class="concrete-fallback" data-illustration="'+kind+'-'+str(variant)+'">'+base+body+'</svg></div>'
