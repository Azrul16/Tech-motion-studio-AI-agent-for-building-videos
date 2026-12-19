"""Transcription module using faster-whisper and whisperx for enhanced ASR"""
import json
from pathlib import Path
from dataclasses import dataclass, asdict
from typing import List, Optional, Dict, Any
import logging
import re

from ..config import settings

logger = logging.getLogger(__name__)


def vocabulary_hint(script):
    """Hint names, not entire narrated sentences that Whisper may treat as past speech."""
    ignored={'Have','Behind','When','These','Through','The','This','That','One','But','Billions','Then','There','Their'}
    names=list(dict.fromkeys(name for name in re.findall(r'\b(?:[A-Z][a-z]+[A-Z][A-Za-z0-9]*|[A-Z]{2,}|[A-Z][a-z]{3,})\b',script) if name not in ignored))
    return 'Vocabulary: '+', '.join(names[:24])+'.' if names else None


@dataclass
class ASRWord:
    word: str
    start: float
    end: float
    confidence: float
    speaker: Optional[str] = None


@dataclass
class ASRSegment:
    start: float
    end: float
    text: str
    confidence: float
    words: List[ASRWord]
    speaker: Optional[str] = None


@dataclass
class TranscriptionResult:
    language: str
    language_probability: float
    segments: List[ASRSegment]
    duration: float
    model: str
    compute_type: str
    # Enhanced fields
    speaker_count: Optional[int] = None


class WhisperTranscriber:
    def __init__(
        self,
        model_name: str = "base",
        device: str = "cpu",
        compute_type: str = "int8",
        download_root: Optional[Path] = None,
        use_whisperx: bool = False,
    ):
        self.model_name = model_name
        self.device = device
        self.compute_type = compute_type
        self.download_root = download_root or settings.MODELS_DIR / "whisper"
        self._model = None
        self._whisperx_model = None
        self.use_whisperx = use_whisperx

    def _load_model(self):
        """Lazy load the model"""
        if self._model is None:
            from faster_whisper import WhisperModel

            logger.info(f"Loading Whisper model: {self.model_name} on {self.device} ({self.compute_type})")
            model_source=self.model_name
            cache=self.download_root/f'models--Systran--faster-whisper-{self.model_name}'
            revision=cache/'refs/main'
            if revision.is_file():
                snapshot=cache/'snapshots'/revision.read_text(encoding='utf-8').strip()
                if (snapshot/'model.bin').is_file() and (snapshot/'tokenizer.json').is_file():
                    model_source=str(snapshot.resolve())
            self._model = WhisperModel(
                model_source,
                device=self.device,
                compute_type=self.compute_type,
                download_root=str(self.download_root),
            )
            logger.info("Whisper model loaded")

    def _load_whisperx(self):
        """Lazy load whisperx model for enhanced features"""
        if self._whisperx_model is None:
            try:
                import whisperx
                import torch

                logger.info(f"Loading WhisperX model: {self.model_name} on {self.device}")
                self._whisperx_model = whisperx.load_model(
                    self.model_name,
                    device=self.device,
                    compute_type=self.compute_type,
                    download_root=str(self.download_root),
                )
                # Load alignment model for word-level timestamps
                self._whisperx_align_model, self._whisperx_align_metadata = whisperx.load_align_model(
                    language_code="en", device=self.device
                )
                # Load diarization model
                self._whisperx_diarize_model = whisperx.DiarizationPipeline(
                    device=self.device,
                    use_auth_token=None
                )
                logger.info("WhisperX models loaded")
            except Exception as e:
                logger.warning(f"WhisperX load failed, falling back to faster-whisper: {e}")
                self.use_whisperx = False

    def transcribe(
        self,
        audio_path: Path,
        language: Optional[str] = 'en',
        beam_size: int = 5,
        word_timestamps: bool = True,
        vad_filter: bool = True,
        initial_prompt: Optional[str] = None,
    ) -> TranscriptionResult:
        """Transcribe audio file with enhanced features if available"""
        if self.use_whisperx:
            return self._transcribe_whisperx(audio_path, language, word_timestamps, vad_filter)
        else:
            return self._transcribe_faster_whisper(audio_path, language, beam_size, word_timestamps, vad_filter,initial_prompt)

    def _transcribe_faster_whisper(
        self,
        audio_path: Path,
        language: Optional[str] = None,
        beam_size: int = 5,
        word_timestamps: bool = True,
        vad_filter: bool = True,
        initial_prompt: Optional[str] = None,
    ) -> TranscriptionResult:
        """Transcribe using faster-whisper"""
        self._load_model()

        segments, info = self._model.transcribe(
            str(audio_path),
            language=language,
            beam_size=beam_size,
            word_timestamps=word_timestamps,
            vad_filter=vad_filter,
            vad_parameters=dict(min_silence_duration_ms=500),
            initial_prompt=initial_prompt,
        )

        result_segments = []
        for segment in segments:
            words = []
            if segment.words:
                for w in segment.words:
                    words.append(ASRWord(
                        word=w.word,
                        start=w.start,
                        end=w.end,
                        confidence=w.probability,
                    ))

            result_segments.append(ASRSegment(
                start=segment.start,
                end=segment.end,
                text=segment.text.strip(),
                confidence=segment.avg_logprob,
                words=words,
            ))

        return TranscriptionResult(
            language=info.language,
            language_probability=info.language_probability,
            segments=result_segments,
            duration=info.duration,
            model=self.model_name,
            compute_type=self.compute_type,
        )

    def _transcribe_whisperx(
        self,
        audio_path: Path,
        language: Optional[str] = None,
        word_timestamps: bool = True,
        vad_filter: bool = True,
    ) -> TranscriptionResult:
        """Transcribe using whisperx with alignment and diarization"""
        self._load_whisperx()

        import whisperx
        import torch

        # Load audio
        audio = whisperx.load_audio(str(audio_path))

        # Transcribe with whisperx
        result = self._whisperx_model.transcribe(audio, batch_size=16, language=language)

        # Align for word-level timestamps
        if word_timestamps:
            result = whisperx.align(
                result["segments"],
                self._whisperx_align_model,
                self._whisperx_align_metadata,
                audio,
                self.device,
                return_char_alignments=False
            )

        # Diarization for speaker identification
        try:
            diarize_segments = self._whisperx_diarize_model(audio)
            result = whisperx.assign_word_speakers(diarize_segments, result)
        except Exception as e:
            logger.warning(f"Diarization failed: {e}")

        # Convert to our format
        result_segments = []
        speakers = set()

        for segment in result["segments"]:
            words = []
            for w in segment.get("words", []):
                words.append(ASRWord(
                    word=w["word"],
                    start=w["start"],
                    end=w["end"],
                    confidence=w.get("score", 0.0),
                    speaker=w.get("speaker")
                ))
                if w.get("speaker"):
                    speakers.add(w["speaker"])

            result_segments.append(ASRSegment(
                start=segment["start"],
                end=segment["end"],
                text=segment["text"].strip(),
                confidence=segment.get("avg_logprob", 0.0),
                words=words,
                speaker=segment.get("speaker")
            ))

        return TranscriptionResult(
            language=result.get("language", "en"),
            language_probability=1.0,
            segments=result_segments,
            duration=segment["end"] if result_segments else 0.0,
            model=self.model_name,
            compute_type=self.compute_type,
            speaker_count=len(speakers) if speakers else None,
        )

    def transcribe_with_progress(
        self,
        audio_path: Path,
        progress_callback=None,
        **kwargs,
    ) -> TranscriptionResult:
        """Transcribe with progress updates"""
        return self.transcribe(audio_path, **kwargs)


def save_transcription(result: TranscriptionResult, output_path: Path) -> None:
    """Save transcription to JSON"""
    data = {
        "language": result.language,
        "language_probability": result.language_probability,
        "duration": result.duration,
        "model": result.model,
        "compute_type": result.compute_type,
        "speaker_count": result.speaker_count,
        "segments": [
            {
                "start": s.start,
                "end": s.end,
                "text": s.text,
                "confidence": s.confidence,
                "speaker": s.speaker,
                "words": [
                    {
                        "word": w.word,
                        "start": w.start,
                        "end": w.end,
                        "confidence": w.confidence,
                        "speaker": w.speaker,
                    }
                    for w in s.words
                ],
            }
            for s in result.segments
        ],
    }
    output_path.write_text(json.dumps(data, ensure_ascii=False, indent=2),encoding='utf-8')


def load_transcription(input_path: Path) -> TranscriptionResult:
    """Load transcription from JSON"""
    data = json.loads(input_path.read_text())
    segments = [
        ASRSegment(
            start=s["start"],
            end=s["end"],
            text=s["text"],
            confidence=s["confidence"],
            speaker=s.get("speaker"),
            words=[ASRWord(**w) for w in s.get("words", [])],
        )
        for s in data["segments"]
    ]
    return TranscriptionResult(
        language=data["language"],
        language_probability=data["language_probability"],
        segments=segments,
        duration=data["duration"],
        model=data["model"],
        compute_type=data["compute_type"],
        speaker_count=data.get("speaker_count"),
    )


def format_srt(segments: List[ASRSegment], max_chars_per_line: int = 42) -> str:
    """Format segments as SRT subtitles"""
    lines = []
    for i, seg in enumerate(segments, 1):
        text = seg.text
        if len(text) > max_chars_per_line:
            words = text.split()
            wrapped_lines = []
            current = []
            current_len = 0
            for word in words:
                if current_len + len(word) + 1 > max_chars_per_line:
                    wrapped_lines.append(" ".join(current))
                    current = [word]
                    current_len = len(word)
                else:
                    current.append(word)
                    current_len += len(word) + 1
            if current:
                wrapped_lines.append(" ".join(current))
            text = "\n".join(wrapped_lines)

        lines.append(str(i))
        lines.append(f"{format_timestamp(seg.start)} --> {format_timestamp(seg.end)}")
        lines.append(text)
        lines.append("")

    return "\n".join(lines)


def format_vtt(segments: List[ASRSegment]) -> str:
    """Format segments as WebVTT"""
    lines = ["WEBVTT", ""]
    for seg in segments:
        lines.append(f"{format_timestamp(seg.start, vtt=True)} --> {format_timestamp(seg.end, vtt=True)}")
        lines.append(seg.text)
        lines.append("")
    return "\n".join(lines)


def format_timestamp(seconds: float, vtt: bool = False) -> str:
    """Format seconds as timestamp"""
    hours = int(seconds // 3600)
    minutes = int((seconds % 3600) // 60)
    secs = int(seconds % 60)
    ms = int((seconds % 1) * 1000)

    if vtt:
        return f"{hours:02d}:{minutes:02d}:{secs:02d}.{ms:03d}"
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{ms:03d}"
