"""Unit tests for caption system"""
import pytest
from backend.transcription.whisper import format_srt, format_vtt, TranscriptionResult, ASRSegment, ASRWord
from backend.captions import (
    srtToCaptions,
    vttToCaptions,
    alignmentToCaptions,
    CaptionSegment,
)


def test_colored_captions_follow_real_word_timestamps():
    from backend.captions import make_word_ass
    segment=ASRSegment(1,3,'I feel great',.99,[ASRWord('I',1,1.3,.99),ASRWord('feel',1.7,2.1,.99),ASRWord('great',2.3,3,.99)])
    transcription=TranscriptionResult('en',.99,[segment],3,'test','int8')
    text=make_word_ass(transcription,1080,1920)
    assert 'Dialogue: 1,0:00:01.70,0:00:02.10' in text
    assert 'Dialogue: 1,0:00:02.30,0:00:03.00' in text
    assert '\\c&H0000E5FF&' in text
    assert 'feel' in text and 'PlayResY: 1920' in text


def test_caption_spelling_uses_script_and_preserves_merged_name_timing():
    from backend.alignment.caption_words import align_caption_words
    segment=ASRSegment(0,2,'How Chert Gputty works',.9,[ASRWord('How',0,.3,.9),ASRWord('Chert',.3,.7,.3),ASRWord('Gputty',.7,1.2,.3),ASRWord('works',1.2,2,.9)])
    result=TranscriptionResult('en',.99,[segment],2,'test','int8')
    fixed,report=align_caption_words('How ChatGPT works',result)
    name=fixed.segments[0].words[1]
    assert name.word=='ChatGPT' and name.start==.3 and name.end==1.2
    assert report['words'][1]['timing']=='merged-asr-span'


def test_srt_to_captions():
    """Test SRT to caption segments conversion"""
    srt_content = """1
00:00:01,500 --> 00:00:04,200
When you type a URL in your browser

2
00:00:04,500 --> 00:00:07,800
and press Enter, a journey begins"""

    segments = srtToCaptions(srt_content, fps=30)

    assert len(segments) == 2
    assert segments[0].start_frame == 45  # 1.5 * 30
    assert segments[0].end_frame == 126   # 4.2 * 30
    assert "When you type" in segments[0].text
    assert segments[1].start_frame == 135  # 4.5 * 30
    assert segments[1].end_frame == 234    # 7.8 * 30


def test_vtt_to_captions():
    """Test VTT to caption segments conversion"""
    vtt_content = """WEBVTT

00:00:01.500 --> 00:00:04.200
When you type a URL in your browser

00:00:04.500 --> 00:00:07.800
and press Enter, a journey begins"""

    segments = vttToCaptions(vtt_content, fps=30)

    assert len(segments) == 2
    assert segments[0].start_frame == 45
    assert segments[0].end_frame == 126
    assert "When you type" in segments[0].text


def test_vtt_multiline_captions():
    """Test VTT with multi-line captions"""
    vtt_content = """WEBVTT

00:00:01.500 --> 00:00:04.200
When you type a URL
in your browser and press Enter"""

    segments = vttToCaptions(vtt_content, fps=30)

    assert len(segments) == 1
    assert "When you type a URL" in segments[0].text
    assert "in your browser" in segments[0].text


def test_alignment_to_captions():
    """Test alignment data to caption segments"""
    alignment = {
        "aligned_clauses": [
            {
                "start_frame": 0,
                "end_frame": 90,
                "script_text": "When you type a URL in your browser",
                "asr_text": "When you type a URL in your browser",
                "matched_words": ["When", "you", "type", "URL", "browser"],
                "confidence": 0.95,
            },
            {
                "start_frame": 90,
                "end_frame": 180,
                "script_text": "and press Enter",
                "asr_text": "and press Enter",
                "matched_words": ["press", "Enter"],
                "confidence": 0.92,
            },
        ]
    }

    segments = alignmentToCaptions(alignment, fps=30)

    assert len(segments) == 2
    assert segments[0].start_frame == 0
    assert segments[0].end_frame == 90
    assert segments[0].text == "When you type a URL in your browser"
    assert "URL" in segments[0].highlight_words
    assert segments[1].highlight_words == ["press", "Enter"]


def test_srt_format():
    """Test SRT formatting from transcription"""
    result = TranscriptionResult(
        language="en",
        language_probability=0.99,
        segments=[
            ASRSegment(
                start=1.5,
                end=4.2,
                text="Hello world",
                confidence=-0.2,
                words=[
                    ASRWord(word="Hello", start=1.5, end=2.0, confidence=0.99),
                    ASRWord(word="world", start=2.0, end=4.2, confidence=0.98),
                ],
            ),
        ],
        duration=5.0,
        model="base",
        compute_type="int8",
    )

    srt = format_srt(result.segments)

    assert "00:00:01,500 --> 00:00:04,200" in srt
    assert "Hello world" in srt


def test_vtt_format():
    """Test VTT formatting from transcription"""
    result = TranscriptionResult(
        language="en",
        language_probability=0.99,
        segments=[
            ASRSegment(
                start=1.5,
                end=4.2,
                text="Hello world",
                confidence=-0.2,
                words=[],
            ),
        ],
        duration=5.0,
        model="base",
        compute_type="int8",
    )

    vtt = format_vtt(result.segments)

    assert "WEBVTT" in vtt
    assert "00:00:01.500 --> 00:00:04.200" in vtt
    assert "Hello world" in vtt


def test_caption_segment_structure():
    """Test CaptionSegment structure"""
    segment = CaptionSegment(
        start_frame=0,
        end_frame=90,
        text="Test caption",
        highlight_words=["Test", "caption"],
    )

    assert segment.start_frame == 0
    assert segment.end_frame == 90
    assert segment.text == "Test caption"
    assert segment.highlight_words == ["Test", "caption"]




def test_empty_srt():
    """Test empty SRT handling"""
    segments = srtToCaptions("", fps=30)
    assert segments == []

    segments = srtToCaptions("   \n\n  ", fps=30)
    assert segments == []


def test_malformed_srt():
    """Test malformed SRT handling"""
    srt_content = """1
00:00:01,500 --> 00:00:04,200
Valid caption

2
invalid timestamp
Invalid caption

3
00:00:05,000 --> 00:00:08,000
Another valid caption"""

    segments = srtToCaptions(srt_content, fps=30)

    # Should skip invalid block
    assert len(segments) == 2
    assert segments[0].text == "Valid caption"
    assert segments[1].text == "Another valid caption"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
