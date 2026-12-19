import subprocess
import numpy as np
import wave
from backend.config import settings
from backend.audio.processing import enhance_voice,normalize_loudness,measure_loudness,get_audio_info
from backend.audio.sound_design import create_sound_mix


def test_voice_mastering_measures_loudness_and_preserves_timing(tmp_path):
    # A varying harmonic voice-like test signal exercises dynamics and actual FFmpeg filters.
    sr=48000
    t=np.arange(sr*4)/sr
    signal=(np.sin(2*np.pi*150*t)+.3*np.sin(2*np.pi*300*t))*.08*(.6+.4*np.sin(2*np.pi*2*t)**2)
    original=tmp_path/'original.wav'
    with wave.open(str(original),'wb') as output:
        output.setnchannels(1);output.setsampwidth(2);output.setframerate(sr)
        output.writeframes((signal*32767).astype('<i2').tobytes())
    enhance_voice(original,tmp_path/'clean.wav')
    normalize_loudness(tmp_path/'clean.wav',tmp_path/'master.wav',target_lufs=-16,target_tp=-1.5)
    lufs,peak=measure_loudness(tmp_path/'master.wav')
    assert abs(lufs-(-16))<1
    assert peak<=-1.3
    assert abs(get_audio_info(original).duration-get_audio_info(tmp_path/'master.wav').duration)<.03
    (tmp_path/'audio').mkdir()
    result=create_sound_mix(tmp_path,tmp_path/'master.wav',4,[{'start':0},{'start':2}],music=False)
    assert abs(get_audio_info(result).duration-4)<.03
    assert measure_loudness(result)[1]<=-1.2
