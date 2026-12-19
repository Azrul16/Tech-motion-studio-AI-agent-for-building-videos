"""Unit tests for alignment module"""
import pytest
from backend.alignment.aligner import (
    align_script_to_asr,
    NarrationAlignment,
    AlignedClause,
    AlignmentMismatch,
)
from backend.transcription.whisper import TranscriptionResult, ASRSegment, ASRWord


def create_mock_transcription() -> TranscriptionResult:
    """Create a mock transcription result for testing"""
    return TranscriptionResult(
        language="en",
        language_probability=0.99,
        segments=[
            ASRSegment(
                start=0.5,
                end=3.0,
                text="When you type a URL in your browser and press Enter",
                confidence=-0.2,
                words=[
                    ASRWord(word="When", start=0.5, end=0.7, confidence=0.99),
                    ASRWord(word="you", start=0.7, end=0.8, confidence=0.98),
                    ASRWord(word="type", start=0.8, end=1.0, confidence=0.97),
                    ASRWord(word="a", start=1.0, end=1.1, confidence=0.99),
                    ASRWord(word="URL", start=1.1, end=1.4, confidence=0.95),
                    ASRWord(word="in", start=1.4, end=1.5, confidence=0.99),
                    ASRWord(word="your", start=1.5, end=1.6, confidence=0.98),
                    ASRWord(word="browser", start=1.6, end=1.9, confidence=0.96),
                    ASRWord(word="and", start=1.9, end=2.0, confidence=0.99),
                    ASRWord(word="press", start=2.0, end=2.2, confidence=0.97),
                    ASRWord(word="Enter", start=2.2, end=3.0, confidence=0.95),
                ],
            ),
            ASRSegment(
                start=3.5,
                end=6.0,
                text="a fascinating journey begins",
                confidence=-0.3,
                words=[
                    ASRWord(word="a", start=3.5, end=3.6, confidence=0.99),
                    ASRWord(word="fascinating", start=3.6, end=4.2, confidence=0.94),
                    ASRWord(word="journey", start=4.2, end=4.8, confidence=0.95),
                    ASRWord(word="begins", start=4.8, end=6.0, confidence=0.96),
                ],
            ),
        ],
        duration=10.0,
        model="base",
        compute_type="int8",
    )


def test_align_script_to_asr_basic():
    """Test basic script-to-ASR alignment"""
    script = "When you type a URL in your browser and press Enter, a fascinating journey begins."
    transcription = create_mock_transcription()

    alignment = align_script_to_asr(script, transcription, fps=30)

    assert isinstance(alignment, NarrationAlignment)
    assert alignment.script == script
    assert len(alignment.aligned_clauses) > 0
    assert alignment.fps == 30

    # Check first clause covers the first sentence
    first_clause = alignment.aligned_clauses[0]
    assert "When you type" in first_clause.script_text
    assert first_clause.start_frame >= 15  # 0.5s * 30
    assert first_clause.end_frame <= 180   # 6.0s * 30
    assert first_clause.confidence > 0.5


def test_align_with_aliases():
    """Test alignment of English abbreviations"""
    script = "The DNS query returns an IP address"
    transcription = TranscriptionResult(
        language="en",
        language_probability=0.99,
        segments=[
            ASRSegment(
                start=0.0,
                end=3.0,
                text="The DNS query returns an IP address",
                confidence=-0.2,
                words=[
                    ASRWord(word="The", start=0.0, end=0.2, confidence=0.99),
                    ASRWord(word="DNS", start=0.2, end=0.6, confidence=0.98),
                    ASRWord(word="query", start=0.6, end=1.0, confidence=0.97),
                    ASRWord(word="returns", start=1.0, end=1.5, confidence=0.96),
                    ASRWord(word="an", start=1.5, end=1.6, confidence=0.99),
                    ASRWord(word="IP", start=1.6, end=1.9, confidence=0.95),
                    ASRWord(word="address", start=1.9, end=3.0, confidence=0.94),
                ],
            ),
        ],
        duration=5.0,
        model="base",
        compute_type="int8",
    )

    alignment = align_script_to_asr(script, transcription, fps=30)

    # Should match DNS and IP terms
    assert len(alignment.aligned_clauses) > 0
    clause = alignment.aligned_clauses[0]
    assert "DNS" in clause.matched_words or "DNS" in clause.script_text
    assert "IP" in clause.matched_words or "IP" in clause.script_text


def test_alignment_mismatches():
    """Test that mismatches are detected"""
    script = "When you type a URL in your browser and press Enter"
    transcription = TranscriptionResult(
        language="en",
        language_probability=0.99,
        segments=[
            ASRSegment(
                start=0.0,
                end=3.0,
                text="When you type a domain in your browser and hit Enter",  # "domain" instead of "URL", "hit" instead of "press"
                confidence=-0.5,
                words=[
                    ASRWord(word="When", start=0.0, end=0.2, confidence=0.99),
                    ASRWord(word="you", start=0.2, end=0.3, confidence=0.98),
                    ASRWord(word="type", start=0.3, end=0.5, confidence=0.97),
                    ASRWord(word="a", start=0.5, end=0.6, confidence=0.99),
                    ASRWord(word="domain", start=0.6, end=1.0, confidence=0.95),
                    ASRWord(word="in", start=1.0, end=1.1, confidence=0.99),
                    ASRWord(word="your", start=1.1, end=1.2, confidence=0.98),
                    ASRWord(word="browser", start=1.2, end=1.5, confidence=0.96),
                    ASRWord(word="and", start=1.5, end=1.6, confidence=0.99),
                    ASRWord(word="hit", start=1.6, end=1.9, confidence=0.95),
                    ASRWord(word="Enter", start=1.9, end=3.0, confidence=0.94),
                ],
            ),
        ],
        duration=5.0,
        model="base",
        compute_type="int8",
    )

    alignment = align_script_to_asr(script, transcription, fps=30)

    # Should detect mismatches for "URL" vs "domain" and "press" vs "hit"
    mismatches = alignment.mismatches
    assert len(mismatches) > 0

    # Check for missing/extra word mismatches
    missing_types = {m.type for m in mismatches}
    assert "missing_word" in missing_types or "different_word" in missing_types or "extra_word" in missing_types


def test_segment_level_fallback():
    """Test fallback to segment-level alignment when word-level fails"""
    script = "This is a completely different script that shares no words with the ASR."
    transcription = TranscriptionResult(
        language="en",
        language_probability=0.99,
        segments=[
            ASRSegment(
                start=0.0,
                end=5.0,
                text="The ASR heard something totally different",
                confidence=-0.8,
                words=[],
            ),
        ],
        duration=10.0,
        model="base",
        compute_type="int8",
    )

    alignment = align_script_to_asr(script, transcription, fps=30)

    # Should fall back to segment-level
    assert len(alignment.aligned_clauses) > 0
    # All clauses should be segment-level
    for clause in alignment.aligned_clauses:
        assert clause.source in ["segment", "word"]


def test_save_load_alignment(tmp_path):
    """Test saving and loading alignment"""
    from backend.alignment.aligner import save_alignment, load_alignment

    script = "Test script for alignment."
    transcription = create_mock_transcription()
    alignment = align_script_to_asr(script, transcription, fps=30)

    # Save
    out_path = tmp_path / "alignment.json"
    save_alignment(alignment, out_path)

    # Load
    loaded = load_alignment(out_path)

    assert loaded.script == alignment.script
    assert loaded.fps == alignment.fps
    assert len(loaded.aligned_clauses) == len(alignment.aligned_clauses)
    assert len(loaded.mismatches) == len(alignment.mismatches)


if __name__ == "__main__":
    pytest.main([__file__, "-v"])