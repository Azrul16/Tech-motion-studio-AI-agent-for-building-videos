"""Local neural speech cleanup, voice mastering and speech activity detection."""
import subprocess
import json
import shutil
import tempfile
from pathlib import Path
from dataclasses import dataclass
from typing import Optional, Tuple, List
import numpy as np

from ..config import settings


@dataclass
class AudioInfo:
    duration: float
    sample_rate: int
    channels: int
    format: str
    bitrate: Optional[int]
    codec: str


@dataclass
class ProcessedAudio:
    original_path: Path
    cleaned_path: Path
    asr_path: Path
    mix_path: Path
    info: AudioInfo
    loudness_lufs: Optional[float] = None
    true_peak_db: Optional[float] = None
    # Enhanced fields
    vocals_path: Optional[Path] = None
    vad_segments: Optional[List[Tuple[float, float]]] = None


def get_audio_info(audio_path: Path) -> AudioInfo:
    """Get audio metadata using ffprobe"""
    cmd = [
        settings.FFPROBE_PATH or "ffprobe",
        "-v", "quiet",
        "-print_format", "json",
        "-show_format",
        "-show_streams",
        str(audio_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    data = json.loads(result.stdout)

    stream = data["streams"][0]
    format_info = data["format"]

    return AudioInfo(
        duration=float(format_info.get("duration", 0)),
        sample_rate=int(stream.get("sample_rate", 0)),
        channels=int(stream.get("channels", 0)),
        format=format_info.get("format_name", ""),
        bitrate=int(format_info.get("bit_rate", 0)) if format_info.get("bit_rate") else None,
        codec=stream.get("codec_name", ""),
    )


def decode_to_wav(input_path: Path, output_path: Path, sample_rate: int = 48000, channels: int = 2) -> None:
    """Decode any audio to WAV at specified sample rate"""
    # Use explicit resampling filter to avoid AAC decoder issues
    cmd = [
        settings.FFMPEG_PATH or "ffmpeg",
        "-y",
        "-i", str(input_path),
        "-af", f"aresample={sample_rate}:resampler=soxr",
        "-ac", str(channels),
        "-c:a", "pcm_s16le",
        str(output_path),
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=120)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"Audio decoding timed out for {input_path}")
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"Audio decoding failed for {input_path}: {e.stderr.decode() if e.stderr else str(e)}")


def create_asr_wav(input_path: Path, output_path: Path) -> None:
    """Create 16kHz mono WAV for ASR"""
    cmd = [
        settings.FFMPEG_PATH or "ffmpeg",
        "-y",
        "-i", str(input_path),
        "-af", "aresample=16000:resampler=soxr",
        "-ac", "1",
        "-c:a", "pcm_s16le",
        str(output_path),
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=120)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"ASR WAV creation timed out for {input_path}")
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"ASR WAV creation failed for {input_path}: {e.stderr.decode() if e.stderr else str(e)}")


def measure_loudness(audio_path: Path) -> Tuple[Optional[float], Optional[float]]:
    """Measure integrated loudness (LUFS) and true peak (dBTP) using ffmpeg"""
    # First convert to WAV to avoid AAC decoder issues with filter chains
    import tempfile
    with tempfile.NamedTemporaryFile(suffix='.wav', dir=settings.TEMP_DIR, delete=False) as tmp:
        tmp_wav = Path(tmp.name)

    try:
        # Convert to WAV first to avoid AAC decoder issues
        decode_to_wav(audio_path, tmp_wav, 48000, 2)

        cmd = [
            settings.FFMPEG_PATH or "ffmpeg",
            "-i", str(tmp_wav),
            "-af", "loudnorm=I=-16:TP=-1.5:LRA=9:print_format=json",
            "-f", "null",
            "-",
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=60)

        result.check_returncode()
        report = json.loads(result.stderr[result.stderr.rfind('{'):result.stderr.rfind('}')+1])
        import math
        lufs, true_peak = float(report['input_i']), float(report['input_tp'])
        return (lufs,true_peak) if math.isfinite(lufs) and math.isfinite(true_peak) else (None,None)
    except subprocess.TimeoutExpired:
        print(f"Warning: Loudness measurement timed out for {audio_path}")
        return None, None
    except Exception as e:
        print(f"Warning: Loudness measurement failed for {audio_path}: {e}")
        return None, None
    finally:
        # Clean up temp file
        try:
            if tmp_wav.exists():
                tmp_wav.unlink()
        except Exception:
            pass


def normalize_loudness(
    input_path: Path,
    output_path: Path,
    target_lufs: float = -14.0,
    target_tp: float = -1.0,
) -> None:
    """Two-pass loudness normalization"""
    first = subprocess.run([settings.FFMPEG_PATH,'-hide_banner','-i',str(input_path),'-af',
        f'loudnorm=I={target_lufs}:TP={target_tp}:LRA=9:print_format=json','-f','null','-'],
        capture_output=True,text=True,check=True,timeout=180)
    measured = json.loads(first.stderr[first.stderr.rfind('{'):first.stderr.rfind('}')+1])
    import math
    if not math.isfinite(float(measured['input_i'])):
        shutil.copy2(input_path,output_path)
        return
    normalization = (f'loudnorm=I={target_lufs}:TP={target_tp}:LRA=9:linear=true:'
        f'measured_I={measured["input_i"]}:measured_TP={measured["input_tp"]}:'
        f'measured_LRA={measured["input_lra"]}:measured_thresh={measured["input_thresh"]}:'
        f'offset={measured["target_offset"]}')

    # Second pass: apply gain with limiter - use explicit resampling
    cmd = [
        settings.FFMPEG_PATH or "ffmpeg",
        "-y",
        "-i", str(input_path),
        "-af", normalization,
        "-ar", "48000",
        "-c:a", "pcm_s16le",
        str(output_path),
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=120)
    except subprocess.TimeoutExpired as error:
        raise RuntimeError('Voice normalization timed out') from error
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f'Voice normalization failed: {e.stderr.decode(errors="replace")[-800:]}') from e


def enhance_voice(input_path: Path, output_path: Path, noise_cancellation=True,polish=True) -> None:
    """Neural noise suppression, pause cleanup and voice mastering, without time edits."""
    source=input_path
    if noise_cancellation:
        from .speech_cleanup import clean_speech
        source=output_path.with_name(output_path.stem+'-isolated.wav')
        clean_speech(input_path,source)
    chain = 'highpass=f=65,lowpass=f=16000'
    if polish:chain += (','
             'equalizer=f=155:t=q:w=0.8:g=1.4,equalizer=f=380:t=q:w=0.9:g=-2,'
             'equalizer=f=2700:t=q:w=0.8:g=1.0,highshelf=f=7500:g=1,'
             'deesser=i=0.22:m=0.35:f=0.5,'
             'acompressor=threshold=0.09:ratio=2.5:attack=15:release=170:knee=2.5:makeup=1.15')
    subprocess.run([settings.FFMPEG_PATH,'-v','error','-y','-i',str(source),
                    '-af',chain,'-ar','48000','-ac','2','-c:a','pcm_s16le',str(output_path)],
                   capture_output=True,check=True,timeout=180)


def apply_denoise_denoiser(input_path: Path, output_path: Path) -> None:
    """Use Facebook Denoiser for real-time speech enhancement"""
    try:
        import denoiser
        import torch
        import torchaudio

        # Load model
        model = denoiser.pretrained.dns64().eval()

        # Load audio
        wav, sr = torchaudio.load(str(input_path))

        # Ensure mono
        if wav.shape[0] > 1:
            wav = wav.mean(dim=0, keepdim=True)

        # Resample to 16kHz if needed
        if sr != 16000:
            wav = torchaudio.functional.resample(wav, sr, 16000)
            sr = 16000

        # Denoise
        with torch.no_grad():
            denoised = model(wav[None])[0]

        # Save
        torchaudio.save(str(output_path), denoised, sr)
    except Exception as e:
        # Fallback to ffmpeg denoise
        print(f"Denoiser failed, using ffmpeg fallback: {e}")
        apply_denoise_ffmpeg(input_path, output_path)


def apply_denoise_ffmpeg(input_path: Path, output_path: Path, strength: float = 0.1) -> None:
    """Gentle denoise using ffmpeg's afftdn (fallback)"""
    cmd = [
        settings.FFMPEG_PATH or "ffmpeg",
        "-y",
        "-i", str(input_path),
        "-af", f"aresample=48000:resampler=soxr,afftdn=nr={strength}:nf=-25",
        "-c:a", "pcm_s16le",
        str(output_path),
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=120)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"FFmpeg denoise timed out for {input_path}")
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"FFmpeg denoise failed for {input_path}: {e.stderr.decode() if e.stderr else str(e)}")


def apply_highpass(input_path: Path, output_path: Path, freq: float = 80.0) -> None:
    """High-pass filter to remove rumble"""
    cmd = [
        settings.FFMPEG_PATH or "ffmpeg",
        "-y",
        "-i", str(input_path),
        "-af", f"aresample=48000:resampler=soxr,highpass=f={freq}",
        "-c:a", "pcm_s16le",
        str(output_path),
    ]
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=120)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"High-pass filter timed out for {input_path}")
    except subprocess.CalledProcessError as e:
        raise RuntimeError(f"High-pass filter failed for {input_path}: {e.stderr.decode() if e.stderr else str(e)}")


def separate_vocals_demucs(input_path: Path, output_path: Path) -> None:
    """Separate vocals from background using Demucs"""
    try:
        from demucs import pretrained
        from demucs.apply import apply_model
        import torch
        import torchaudio

        # Load model
        model = pretrained.get_model('htdemucs').eval()

        # Load audio
        wav, sr = torchaudio.load(str(input_path))

        # Ensure stereo for demucs
        if wav.shape[0] == 1:
            wav = wav.repeat(2, 1)

        # Apply model
        with torch.no_grad():
            sources = apply_model(model, wav[None], device='cpu')[0]

        # Extract vocals (index 3 for htdemucs: drums, bass, other, vocals)
        vocals = sources[3]

        # Convert to mono
        vocals_mono = vocals.mean(dim=0, keepdim=True)

        # Save vocals
        torchaudio.save(str(output_path), vocals_mono, sr)

    except Exception as e:
        print(f"Demucs failed, using original audio: {e}")
        shutil.copy2(input_path, output_path)


def run_silero_vad(audio_path: Path) -> List[Tuple[float, float]]:
    """Use the bundled Silero ONNX model, with no TorchScript dependency."""
    from faster_whisper.audio import decode_audio
    from .speech_cleanup import speech_regions
    samples = decode_audio(str(audio_path), sampling_rate=16000)
    return speech_regions(samples)


def process_audio_pipeline(
    input_path: Path,
    project_dir: Path,
    clean: bool = True,
    normalize: bool = True,
    target_lufs: float = -14.0,
    noise_cancellation: Optional[bool] = None,
) -> ProcessedAudio:
    """Local voice mastering and ONNX VAD; preserve the original recording."""
    audio_dir = project_dir / "audio"
    audio_dir.mkdir(exist_ok=True)

    # Get original info
    info = get_audio_info(input_path)

    # Paths
    original_path = audio_dir / f"original{input_path.suffix}"
    cleaned_path = audio_dir / "cleaned.wav"
    asr_path = audio_dir / "asr.wav"
    mix_path = audio_dir / "mix.wav"
    vocals_path = audio_dir / "vocals.wav"

    # Copy original
    shutil.copy2(input_path, original_path)

    # Processing chain
    current_input = original_path

    noise_cancellation=clean if noise_cancellation is None else noise_cancellation
    if clean or noise_cancellation:
        print('Enhancing voice: denoise, EQ, de-esser and compression...')
        enhanced = audio_dir/'voice_enhanced.wav'
        enhance_voice(current_input,enhanced,noise_cancellation=noise_cancellation,polish=clean)
        current_input = enhanced

    # Create cleaned version (48kHz stereo)
    decode_to_wav(current_input, cleaned_path, 48000, 2)

    # Create ASR version (16kHz mono)
    create_asr_wav(cleaned_path, asr_path)

    # Run Silero VAD on ASR audio for better segmentation
    print("Running Silero VAD for speech segmentation...")
    vad_segments = run_silero_vad(asr_path)

    # Normalize for final mix
    if normalize:
        normalize_loudness(cleaned_path, mix_path, target_lufs=target_lufs,target_tp=-1.5)
    else:
        shutil.copy2(cleaned_path, mix_path)

    # Measure final loudness
    lufs, tp = measure_loudness(mix_path)

    return ProcessedAudio(
        original_path=original_path,
        cleaned_path=cleaned_path,
        asr_path=asr_path,
        mix_path=mix_path,
        info=info,
        loudness_lufs=lufs,
        true_peak_db=tp,
        vocals_path=None,
        vad_segments=vad_segments if vad_segments else None,
    )


def get_frame_count(duration: float, fps: int = 30) -> int:
    """Calculate exact frame count from duration"""
    import math
    return math.ceil(duration * fps)


def frames_to_time(frames: int, fps: int = 30) -> float:
    """Convert frame number to time in seconds"""
    return frames / fps


def time_to_frames(time: float, fps: int = 30) -> int:
    """Convert time in seconds to frame number"""
    import math
    return math.floor(time * fps)
