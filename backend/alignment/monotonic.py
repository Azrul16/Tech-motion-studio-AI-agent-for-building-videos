"""Order-preserving script-to-ASR matching; repeated words cannot reverse time."""
import math
import re
import unicodedata
from difflib import SequenceMatcher


def align_narration(script, result, fps=30, aliases=None):
    from .aligner import AlignedClause, AlignmentMismatch, NarrationAlignment, align_by_segments
    aliases = aliases or {}

    def clean(word):
        return ''.join(c for c in unicodedata.normalize('NFKC', word).casefold()
                       if unicodedata.category(c)[0] in 'LN' or unicodedata.category(c)[0] == 'M')

    canonical = {clean(value): clean(key) for key, value in aliases.items()}
    def key(word):
        value = clean(word)
        return canonical.get(value, value)

    tokens = script.split()
    words = [word for segment in result.segments for word in segment.words]
    if not tokens:
        raise ValueError('The narration script is empty')
    if not result.segments:
        raise ValueError('No speech was detected in the voiceover')
    if not words:
        return align_by_segments(script, result, fps)
    pairs = []
    matcher = SequenceMatcher(None, [key(t) for t in tokens], [key(w.word) for w in words], autojunk=False)
    for op, a, b, c, d in matcher.get_opcodes():
        if op == 'equal':
            pairs.extend((a + n, c + n, 1.0) for n in range(b - a))
        elif op == 'replace':
            for i, j in zip(range(a, b), range(c, d)):
                score = SequenceMatcher(None, key(tokens[i]), key(words[j].word)).ratio()
                if score >= .75:
                    pairs.append((i, j, score))
    if not pairs:
        return align_by_segments(script, result, fps)
    by_script = {i: (j, score) for i, j, score in pairs}
    matched_asr = {j for _, j, _ in pairs}
    mismatches = [AlignmentMismatch('missing_word', i, None, f'Script word not matched: {token}')
                  for i, token in enumerate(tokens) if i not in by_script]
    mismatches.extend(AlignmentMismatch('extra_word', None, j, f'Extra ASR word: {word.word}')
                      for j, word in enumerate(words) if j not in matched_asr)
    sentences = [s.strip() for s in re.split(r'(?<=[.!?।])\s+|\n+', script) if s.strip()]
    clauses = []
    offset = 0
    previous = 0
    duration_frames = math.ceil(result.duration * fps)
    for sentence in sentences:
        count = len(sentence.split())
        indices = list(range(offset, offset + count))
        matches = [(i, *by_script[i]) for i in indices if i in by_script]
        if matches:
            start = max(previous, math.floor(words[matches[0][1]].start * fps))
            end = min(duration_frames, max(start + 1, math.ceil(words[matches[-1][1]].end * fps)))
            confidence = sum(m[2] for m in matches) / max(1, count)
            asr_text = ' '.join(words[m[1]].word.strip() for m in matches)
        else:
            start = previous
            end = min(duration_frames, max(start + 1, round((offset + count) / len(tokens) * duration_frames)))
            confidence, asr_text = .25, ''
        if start >= duration_frames:
            start, end = max(0, duration_frames - 1), duration_frames
        clauses.append(AlignedClause(sentence, asr_text, start, end, confidence,
                                     [tokens[i] for i in indices if i in by_script],
                                     [tokens[i] for i in indices if i not in by_script], [],
                                     'word' if matches else 'segment'))
        previous = end
        offset += count
    return NarrationAlignment(script, result.segments, clauses, mismatches, fps)
