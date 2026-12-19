"""Verify the actual FFmpeg path for a generated instrumental and preserved voice."""
import json
from pathlib import Path
import wave
import numpy as np
from backend.audio.sound_design import create_sound_mix
from backend.audio.processing import get_audio_info


def test_generated_track_mixes_with_narration_and_records_provenance(tmp_path):
    (tmp_path/'audio').mkdir();(tmp_path/'media').mkdir()
    def tone(path,frequency):
        with wave.open(str(path),'wb') as stream:
            stream.setnchannels(1);stream.setsampwidth(2);stream.setframerate(24000)
            values=.1*np.sin(2*np.pi*frequency*np.arange(24000)/24000)
            stream.writeframes((values*32767).astype('<i2').tobytes())
    voice=tmp_path/'audio/voice.wav';music=tmp_path/'audio/ace-music.wav'
    tone(voice,220);tone(music,330)
    result=create_sound_mix(tmp_path,voice,1,[],effects=False,generated_music=music)
    info=get_audio_info(result)
    assert abs(info.duration-1)<.01
    report=json.loads((tmp_path/'audio/sound-design.json').read_text())
    assert report['music_provider']=='ace_step'
    assert report['custom_track']==str(music)
    assert report['generated_score']=='ACE-Step 1.5 instrumental'
    assert report['speech_ducking'] is True
    assert voice.is_file()
