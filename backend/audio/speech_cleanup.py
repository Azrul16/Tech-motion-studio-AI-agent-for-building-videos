"""Local GTCRN neural noise suppression and speech-aware pause attenuation.

STFT convention follows MIT-licensed Xiaobin-Rong/gtcrn (see model LICENSE).
No Torch, GPU, hosted service, or microphone access is needed.
"""
import hashlib
import json
from pathlib import Path
import wave
import numpy as np
from ..config import settings

MODEL_SHA256='b4718df6228e7bdf1a8a435cf98f838636eb2fd331acabf86ba87c5192ebcb87'


def speech_regions(samples, sample_rate=16000):
    from faster_whisper.vad import get_speech_timestamps,VadOptions
    regions=get_speech_timestamps(np.asarray(samples,dtype=np.float32),VadOptions(
        threshold=.55,min_speech_duration_ms=100,min_silence_duration_ms=120,speech_pad_ms=70))
    return [(p['start']/sample_rate,p['end']/sample_rate) for p in regions]


def activity_envelope(count,sr,regions,floor=0.,attack=.06,release=.18,join_gap=.4):
    """Look ahead before speech; join short breaths to avoid music pumping."""
    env=np.full(count,floor,dtype=np.float32)
    joined=[]
    for start,end in sorted(regions):
        if joined and start-joined[-1][1]<join_gap:joined[-1][1]=max(end,joined[-1][1])
        else:joined.append([start,end])
    for start,end in joined:
        a=max(0,min(count,round(start*sr)));b=max(a,min(count,round(end*sr)))
        left=max(0,a-round(attack*sr));right=min(count,b+round(release*sr))
        env[a:b]=1
        if a>left:env[left:a]=np.maximum(env[left:a],np.linspace(floor,1,a-left,dtype=np.float32))
        if right>b:env[b:right]=np.maximum(env[b:right],np.linspace(1,floor,right-b,dtype=np.float32))
    return env


def write_pcm(path,samples,sr):
    with wave.open(str(path),'wb') as output:
        output.setnchannels(samples.shape[1] if samples.ndim==2 else 1);output.setsampwidth(2);output.setframerate(sr)
        output.writeframes((np.clip(samples,-1,1)*32767).astype('<i2').tobytes())


def clean_speech(input_path,output_path,suppress_pauses=True,profile='studio'):
    if profile=='studio':
        return clean_studio_speech(input_path,output_path,suppress_pauses)
    if profile!='light':raise ValueError('Unknown speech cleanup profile')
    from faster_whisper.audio import decode_audio
    import onnxruntime as ort
    model=settings.MODELS_DIR/'gtcrn/gtcrn_simple.onnx'
    if not model.is_file() or hashlib.sha256(model.read_bytes()).hexdigest()!=MODEL_SHA256:
        raise RuntimeError('The local speech cleanup model is missing or invalid. Run setup.bat to restore it.')
    samples=decode_audio(str(input_path),sampling_rate=16000)
    if not len(samples):raise ValueError('The narration contains no audio samples')
    options=ort.SessionOptions();options.intra_op_num_threads=2;options.inter_op_num_threads=1
    session=ort.InferenceSession(str(model),sess_options=options,providers=['CPUExecutionProvider'])
    window=np.sqrt(.5-.5*np.cos(2*np.pi*np.arange(512)/512)).astype(np.float32)
    padded=np.pad(samples,(256,512),mode='reflect' if len(samples)>256 else 'constant')
    enhanced=np.zeros(len(padded),dtype=np.float32)
    weight=np.zeros(len(padded),dtype=np.float32)
    conv=np.zeros((2,1,16,16,33),dtype=np.float32)
    tra=np.zeros((2,3,1,1,16),dtype=np.float32)
    inter=np.zeros((2,1,33,16),dtype=np.float32)
    for start in range(0,len(padded)-511,256):
        spectrum=np.fft.rfft(padded[start:start+512]*window)
        frame=np.stack((spectrum.real,spectrum.imag),axis=-1).astype(np.float32)[None,:,None,:]
        result,conv,tra,inter=session.run(None,{'mix':frame,'conv_cache':conv,'tra_cache':tra,'inter_cache':inter})
        restored=np.fft.irfft(result[0,:,0,0]+1j*result[0,:,0,1],n=512).astype(np.float32)
        enhanced[start:start+512]+=restored*window
        weight[start:start+512]+=window**2
    enhanced=(enhanced/np.maximum(weight,1e-8))[256:256+len(samples)]
    if not np.isfinite(enhanced).all():raise RuntimeError('Neural speech cleanup returned invalid audio')
    regions=speech_regions(enhanced)
    if suppress_pauses and regions:
        enhanced*=activity_envelope(len(enhanced),16000,regions,floor=10**(-42/20),attack=.04,release=.12)
    write_pcm(output_path,enhanced,16000)
    report={'engine':'GTCRN ONNX CPU','model_sha256':MODEL_SHA256,'speech_regions':regions,
        'sample_rate':16000,'duration':len(enhanced)/16000,'pause_attenuation_db':42 if suppress_pauses and regions else 0,
        'original_preserved':True,'note':'Speech enhancement cannot guarantee removal of every sound overlapping speech.'}
    Path(output_path).with_suffix('.cleanup.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report


def clean_studio_speech(input_path,output_path,suppress_pauses=True):
    """Full-band 48 kHz enhancement, avoiding the light model's 8 kHz ceiling."""
    from faster_whisper.audio import decode_audio
    import sherpa_onnx
    model=settings.MODELS_DIR/'dpdfnet/dpdfnet2_48khz_hr.onnx'
    expected='7f0575a5cec0ba4ffd8f8bd657e06d007e4ccdd955d76faab922b9d3291dc14b'
    if not model.is_file() or hashlib.sha256(model.read_bytes()).hexdigest()!=expected:
        raise RuntimeError('Studio voice model is missing or invalid. Run setup.bat.')
    config=sherpa_onnx.OfflineSpeechDenoiserConfig(model=sherpa_onnx.OfflineSpeechDenoiserModelConfig(
        dpdfnet=sherpa_onnx.OfflineSpeechDenoiserDpdfNetModelConfig(model=str(model),attenuation_limit_db=30.),
        num_threads=2,provider='cpu',debug=False))
    if not config.validate():raise RuntimeError('Studio voice model configuration is invalid')
    source=decode_audio(str(input_path),sampling_rate=48000)
    result=sherpa_onnx.OfflineSpeechDenoiser(config)(np.ascontiguousarray(source),48000)
    enhanced=np.asarray(result.samples,dtype=np.float32)
    if result.sample_rate!=48000 or not np.isfinite(enhanced).all():raise RuntimeError('Invalid studio voice output')
    difference=len(enhanced)-len(source)
    if abs(difference)>4800:raise RuntimeError('Studio enhancement changed narration duration unexpectedly')
    enhanced=enhanced[:len(source)]
    if len(enhanced)<len(source):enhanced=np.pad(enhanced,(0,len(source)-len(enhanced)))
    write_pcm(output_path,enhanced,48000)
    regions=speech_regions(decode_audio(str(output_path),sampling_rate=16000))
    if suppress_pauses and regions:
        enhanced*=activity_envelope(len(enhanced),48000,regions,floor=10**(-30/20),attack=.05,release=.24)
        write_pcm(output_path,enhanced,48000)
    report={'engine':'DPDFNet2 48k HR / CPU','profile':'studio','model_sha256':expected,
        'sample_rate':48000,'duration':len(enhanced)/48000,'speech_regions':regions,
        'noise_attenuation_limit_db':30,'pause_attenuation_db':30 if regions and suppress_pauses else 0,
        'original_preserved':True,'note':'Full-band enhancement; source clipping and room acoustics cannot always be fully repaired.'}
    Path(output_path).with_suffix('.cleanup.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
    return report
