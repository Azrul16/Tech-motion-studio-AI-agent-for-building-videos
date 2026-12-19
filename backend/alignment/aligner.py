"""Script-to-ASR alignment module for TechMotion Studio V2"""
import json
import re
from pathlib import Path
from dataclasses import dataclass, asdict
from typing import List, Optional, Tuple, Dict
from difflib import SequenceMatcher
import unicodedata

from ..transcription.whisper import ASRSegment, ASRWord, TranscriptionResult


@dataclass
class AlignedClause:
    script_text: str
    asr_text: str
    start_frame: int
    end_frame: int
    confidence: float
    matched_words: List[str]
    unmatched_script: List[str]
    unmatched_asr: List[str]
    source: str  # "word" | "segment" | "inferred"


@dataclass
class AlignmentMismatch:
    type: str  # "extra_word" | "missing_word" | "different_word" | "timing_drift"
    script_index: Optional[int]
    asr_index: Optional[int]
    details: str


@dataclass
class NarrationAlignment:
    script: str
    asr_segments: List[ASRSegment]
    aligned_clauses: List[AlignedClause]
    mismatches: List[AlignmentMismatch]
    fps: int = 30


def normalize_text(text: str) -> str:
    """Normalize text for comparison: Unicode normalization, case folding"""
    # Normalize typographic variants before comparison
    text = unicodedata.normalize("NFKC", text)
    # Lowercase for comparison (but keep original for display)
    return text.casefold()


def tokenize_words(text: str) -> List[str]:
    """Tokenize text into words"""
    # Split on whitespace and punctuation, keep punctuation with words
    # This is a simple tokenizer; for production, use a proper one
    tokens = re.findall(r'\S+', text)
    return tokens


def find_best_match(
    script_tokens: List[str],
    asr_tokens: List[str],
    threshold: float = 0.6,
) -> List[Tuple[int, int, float]]:
    """Find best matching token pairs between script and ASR"""
    matches = []
    used_asr = set()

    for i, s_token in enumerate(script_tokens):
        best_j = -1
        best_score = 0.0

        for j, a_token in enumerate(asr_tokens):
            if j in used_asr:
                continue
            score = SequenceMatcher(None, normalize_text(s_token), normalize_text(a_token)).ratio()
            if score > best_score and score >= threshold:
                best_score = score
                best_j = j

        if best_j >= 0:
            matches.append((i, best_j, best_score))
            used_asr.add(best_j)

    return matches


def align_script_to_asr(script: str, asr_result: TranscriptionResult, fps: int = 30,
                        aliases: Optional[Dict[str, str]] = None) -> NarrationAlignment:
    from .monotonic import align_narration
    return align_narration(script, asr_result, fps, aliases)


def align_by_segments(
    script: str,
    asr_result: TranscriptionResult,
    fps: int,
) -> NarrationAlignment:
    """Fallback: align by segments when word-level fails"""
    script_sentences = re.split(r'(?<=[.!?।])\s+', script)
    script_sentences = [s.strip() for s in script_sentences if s.strip()]

    aligned_clauses = []
    mismatches = []

    # Simple proportional allocation
    total_script_chars = sum(len(s) for s in script_sentences)
    total_asr_duration = asr_result.duration

    current_time = 0.0

    for i, sentence in enumerate(script_sentences):
        proportion = len(sentence) / total_script_chars if total_script_chars > 0 else 1 / len(script_sentences)
        duration = total_asr_duration * proportion

        # Find closest ASR segment
        best_seg = min(asr_result.segments, key=lambda s: abs(s.start - current_time))
        asr_text = best_seg.text

        aligned_clauses.append(AlignedClause(
            script_text=sentence,
            asr_text=asr_text,
            start_frame=int(current_time * fps),
            end_frame=int((current_time + duration) * fps),
            confidence=0.5,  # Low confidence for segment-level
            matched_words=[],
            unmatched_script=tokenize_words(sentence),
            unmatched_asr=tokenize_words(asr_text),
            source="segment",
        ))

        current_time += duration

        mismatches.append(AlignmentMismatch(
            type="timing_drift",
            script_index=i,
            asr_index=None,
            details="Segment-level alignment used (low confidence)",
        ))

    return NarrationAlignment(
        script=script,
        asr_segments=asr_result.segments,
        aligned_clauses=aligned_clauses,
        mismatches=mismatches,
        fps=fps,
    )


def save_alignment(alignment: NarrationAlignment, output_path: Path) -> None:
    """Save alignment to JSON"""
    data = {
        "script": alignment.script,
        "fps": alignment.fps,
        "aligned_clauses": [
            {
                "script_text": c.script_text,
                "asr_text": c.asr_text,
                "start_frame": c.start_frame,
                "end_frame": c.end_frame,
                "confidence": c.confidence,
                "matched_words": c.matched_words,
                "unmatched_script": c.unmatched_script,
                "unmatched_asr": c.unmatched_asr,
                "source": c.source,
            }
            for c in alignment.aligned_clauses
        ],
        "mismatches": [
            {
                "type": m.type,
                "script_index": m.script_index,
                "asr_index": m.asr_index,
                "details": m.details,
            }
            for m in alignment.mismatches
        ],
    }
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2),encoding='utf-8')


def load_alignment(input_path: Path) -> NarrationAlignment:
    """Load alignment from JSON"""
    data = json.loads(input_path.read_text())
    return NarrationAlignment(
        script=data["script"],
        asr_segments=[],  # Not stored
        aligned_clauses=[
            AlignedClause(**c) for c in data["aligned_clauses"]
        ],
        mismatches=[
            AlignmentMismatch(**m) for m in data["mismatches"]
        ],
        fps=data.get("fps", 30),
    )
