"""Correct ASR spelling against the supplied script while retaining monotonic timing."""
from difflib import SequenceMatcher
import re
import unicodedata

from ..transcription.whisper import ASRWord,ASRSegment,TranscriptionResult


def align_caption_words(script,result):
    expected=[word.strip('*_`') for word in script.split() if word.strip('*_`')]
    actual=[w for s in result.segments for w in s.words]
    if not expected or not actual:
        return result,{'method':'asr','warnings':['Word timestamps unavailable; segment captions used']}
    def key(value):
        return ''.join(c for c in unicodedata.normalize('NFKC',value).casefold() if unicodedata.category(c)[0] in 'LNM')
    matcher=SequenceMatcher(None,[key(w) for w in expected],[key(w.word) for w in actual],autojunk=False)
    coverage=sum(block.size for block in matcher.get_matching_blocks())/max(1,len(expected))
    if coverage<.55:
        return result,{'method':'asr','requires_review':True,'script_match_coverage':coverage,
                       'warnings':['Script differs substantially from the recording; original ASR captions retained']}
    words=[];decisions=[];timed=[]
    def append(word,index,decision):
        words.append(word);decisions.append(decision)
        timed.append({'text':word.word.strip(),'start':word.start,'end':word.end,
            'script_index':index,'timing':decision['timing'],'confidence':word.confidence})
    for operation,a,b,c,d in matcher.get_opcodes():
        if operation=='equal' or (operation=='replace' and b-a==d-c):
            for i,j in zip(range(a,b),range(c,d)):
                source=actual[j]
                append(ASRWord(expected[i],source.start,source.end,source.confidence),i,
                    {'word':expected[i],'timing':'asr-word','corrected':operation=='replace'})
        elif operation=='replace' and b-a==1 and d>c:
            append(ASRWord(expected[a],actual[c].start,actual[d-1].end,min(w.confidence for w in actual[c:d])),a,
                {'word':expected[a],'timing':'merged-asr-span','asr':' '.join(w.word.strip() for w in actual[c:d])})
        elif operation=='replace' and d>c:
            # Preserve ASR boundaries where possible; ambiguous boundaries are explicitly reported.
            begin,end=actual[c].start,actual[d-1].end
            weights=[max(1,len(key(w))) for w in expected[a:b]]
            total=sum(weights);offset=0
            for index,weight in enumerate(weights):
                start=begin+(end-begin)*offset/total
                offset+=weight
                finish=begin+(end-begin)*offset/total
                append(ASRWord(expected[a+index],start,finish,.35),a+index,
                    {'word':expected[a+index],'timing':'estimated-within-asr-span','review':True})
        elif operation=='delete':
            decisions.extend({'word':w,'timing':'not-detected','review':True} for w in expected[a:b])
        elif operation=='insert':
            # Actual extra speech remains subtitled; it is not silently erased to match a document.
            for word in actual[c:d]:append(word,None,{'word':word.word.strip(),'timing':'extra-asr-word','review':True})
    if not words:return result,{'method':'asr','warnings':['Script did not align to detected words']}
    segment=ASRSegment(words[0].start,words[-1].end,' '.join(w.word for w in words),
                       sum(w.confidence for w in words)/len(words),words)
    corrected=TranscriptionResult(result.language,result.language_probability,[segment],result.duration,result.model,result.compute_type)
    return corrected,{'method':'script-spelling-with-asr-anchors','words':decisions,'timed_words':timed,'script_match_coverage':coverage,
                      'requires_review':any(d.get('review') for d in decisions)}
