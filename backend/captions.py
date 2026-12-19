"""Caption parsing shared by validation and the native renderer."""
from dataclasses import dataclass, field
import re


@dataclass
class CaptionSegment:
    start_frame: int
    end_frame: int
    text: str
    highlight_words: list = field(default_factory=list)


def parse_captions(content, fps=30):
    timestamp = r'(\d{2}):(\d{2}):(\d{2})[,.](\d{3})'
    result = []
    for block in re.split(r'\n\s*\n', content.replace('\r', '').strip()):
        lines = block.splitlines()
        for index, line in enumerate(lines):
            match = re.match(timestamp + r'\s+-->\s+' + timestamp, line)
            if not match:
                continue
            numbers = [int(v) for v in match.groups()]
            def seconds(parts):
                h, m, s, ms = parts
                return h * 3600 + m * 60 + s + ms / 1000
            start, end = seconds(numbers[:4]), seconds(numbers[4:])
            if end > start:
                result.append(CaptionSegment(round(start * fps), round(end * fps), '\n'.join(lines[index + 1:])))
            break
    return result


def alignment_to_captions(alignment, fps=30):
    return [CaptionSegment(c['start_frame'], c['end_frame'], c['script_text'], c.get('matched_words', []))
            for c in alignment.get('aligned_clauses', [])]


srtToCaptions = parse_captions
vttToCaptions = parse_captions
alignmentToCaptions = alignment_to_captions


def make_ass(captions, width, height, fps):
    size = round(height * (.028 if height > width else .05))
    margin = round(width * .08)
    header = f'''[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
WrapStyle: 0

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,Inter,{size},&H00FFFFFF,&H00FFFFFF,&H00100804,&H80000000,0,0,0,0,100,100,0,0,1,2,1,2,{margin},{margin},{round(height * (.12 if height>width else .08))},1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
'''
    def clock(frame):
        cs = round(frame / fps * 100)
        return f'{cs // 360000}:{cs // 6000 % 60:02}:{cs // 100 % 60:02}.{cs % 100:02}'
    lines = []
    for caption in captions:
        text = caption.text.replace('\\', '').replace('{', '').replace('}', '').replace('\n', '\\N')
        lines.append(f'Dialogue: 0,{clock(caption.start_frame)},{clock(caption.end_frame)},Default,,0,0,0,,{text}\n')
    return header + ''.join(lines)


def word_groups(transcription, max_words=4, max_chars=34):
    """Keep ASR word timings; never spread a sentence evenly over guessed times."""
    groups=[]
    group=[]
    for segment in transcription.segments:
        words=segment.words
        if not words:
            words=[type('Word',(),dict(word=segment.text,start=segment.start,end=segment.end))()]
        for word in words:
            if not word.word.strip() or word.end<=word.start:continue
            if group and (len(group)>=max_words or len(' '.join(w.word.strip() for w in group))+len(word.word)>max_chars or word.start-group[-1].end>.65 or re.search(r'[.!?;]["\'*]*$',group[-1].word.strip())):
                groups.append(group);group=[]
            group.append(word)
        if group:groups.append(group);group=[]
    return groups


def word_caption_data(transcription):
    return [[dict(text=w.word.strip(),start=w.start,end=w.end) for w in group] for group in word_groups(transcription)]


def make_word_ass(transcription,width,height,fps=30):
    """Stable phrases with only the currently spoken word colored at its ASR time."""
    header=make_ass([],width,height,fps)
    # Strong outline and bold type stay readable on light reference-inspired scenes.
    header=header.replace(',0,0,0,0,100,100,0,0,1,2,1,2,',',-1,0,0,0,100,100,0,0,1,3,1,2,')
    def clock(seconds):
        value=round(seconds*100)
        return f'{value//360000}:{value//6000%60:02}:{value//100%60:02}.{value%100:02}'
    def clean(text):return text.strip().replace('\\','').replace('{','').replace('}','').replace('\n',' ')
    colors=['&H0000E5FF&','&H00FFD34D&','&H0088A6FF&']
    lines=[]
    for group_index,group in enumerate(word_groups(transcription)):
        phrase=' '.join(clean(w.word) for w in group)
        lines.append(f'Dialogue: 0,{clock(group[0].start)},{clock(group[-1].end)},Default,,0,0,0,,{phrase}\n')
        for i,word in enumerate(group):
            end=min(word.end,group[i+1].start) if i+1<len(group) else word.end
            if end<=word.start:continue
            phrase=' '.join((f'{{\\c{colors[group_index%3]}}}'+clean(w.word)+'{\\c&H00FFFFFF&}' if index==i else clean(w.word)) for index,w in enumerate(group))
            lines.append(f'Dialogue: 1,{clock(word.start)},{clock(end)},Default,,0,0,0,,{phrase}\n')
    return header+''.join(lines)


def build_caption_preview(directory,transcription,width,height,duration):
    """Editable preview captions share the delivery renderer's exact ASR word times."""
    import html
    groups=word_caption_data(transcription)
    paragraphs=[];tweens=[]
    colors=['#ffe500','#4dd3ff','#ffa688']
    for gi,group in enumerate(groups):
        spans=[]
        for wi,word in enumerate(group):
            ident=f'cap-{gi}-{wi}'
            spans.append(f'<span id="{ident}">{html.escape(word["text"])}</span>')
            tweens.append(f"tl.fromTo('#{ident}',{{color:'#ffffff'}},{{color:'{colors[gi%3]}',duration:.025,ease:'power2.out'}},{word['start']});tl.to('#{ident}',{{color:'#ffffff',duration:.025,ease:'power2.out'}},{word['end']});")
        paragraphs.append(f'<p id="cap-line-{gi}" class="clip cap-line" data-start="{group[0]["start"]}" data-duration="{group[-1]["end"]-group[0]["start"]}" data-track-index="0" data-layout-allow-caption-zone="true">{" ".join(spans)}</p>')
    size=round(height*(.028 if height>width else .05))
    source=f'''<template><style>
    @font-face{{font-family:CaptionInter;src:url('assets/fonts/Inter[opsz,wght].ttf')}}
    #root{{position:absolute;inset:0;pointer-events:none}}.cap-line{{position:absolute;left:8%;width:84%;bottom:8%;margin:0;text-align:center;font-family:CaptionInter,sans-serif;font-size:{size}px;font-weight:700;line-height:1.35;color:#fff;-webkit-text-stroke:2px #11151c;paint-order:stroke fill;text-shadow:0 2px 3px #000}}.cap-line span{{display:inline-block}}
    </style><div id="root" data-composition-id="hfcaptions" data-width="{width}" data-height="{height}">{''.join(paragraphs)}</div><script>const tl=gsap.timeline({{paused:true}});{''.join(tweens)}window.__timelines.hfcaptions=tl;</script></template>'''
    path=directory/'compositions/hfcaptions.html'
    path.write_text(source,encoding='utf-8')
    return f'<div id="hfcaptions" class="clip" data-composition-id="hfcaptions" data-composition-src="compositions/hfcaptions.html" data-start="0" data-duration="{duration}" data-track-index="4" data-track-kind="captions" data-width="{width}" data-height="{height}" style="position:absolute;inset:0;z-index:100"></div>'
