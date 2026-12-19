import json
import wave
import numpy as np
from backend.audio.speech_cleanup import clean_speech,write_pcm
from backend.audio.sound_design import create_sound_mix


def read(path):
    with wave.open(str(path),'rb') as stream:
        values=np.frombuffer(stream.readframes(stream.getnframes()),dtype='<i2').astype(np.float32)/32768
        return values.reshape(-1,stream.getnchannels()).mean(axis=1),stream.getframerate()


def test_neural_cleanup_reduces_horn_like_noise_without_changing_duration(tmp_path):
    sr=16000;t=np.arange(sr*3)/sr
    noise=.07*(np.sin(2*np.pi*430*t)+.6*np.sin(2*np.pi*860*t))
    noise+=np.random.default_rng(7).normal(0,.012,len(t))
    source=tmp_path/'traffic.wav';target=tmp_path/'voice.wav'
    write_pcm(source,noise,sr);clean_speech(source,target,profile='light')
    cleaned,rate=read(target)
    assert rate==sr and len(cleaned)==len(noise)
    reduction=20*np.log10(np.sqrt(np.mean(noise[sr:]**2))/max(1e-9,np.sqrt(np.mean(cleaned[sr:]**2))))
    assert reduction>8


def test_music_rises_in_pauses_and_scene_effects_use_a_separate_stem(tmp_path):
    (tmp_path/'audio').mkdir();(tmp_path/'media').mkdir()
    sr=24000;duration=8;t=np.arange(sr*duration)/sr
    music=np.stack((.1*np.sin(2*np.pi*330*t),.1*np.sin(2*np.pi*550*t)),axis=1)
    write_pcm(tmp_path/'media/upload-music.wav',music,sr)
    voice=.06*np.sin(2*np.pi*180*t)*(((t>=1)&(t<3))|((t>=5)&(t<7)))
    write_pcm(tmp_path/'audio/voice.wav',voice,sr)
    shots=[{'start':0},{'start':2,'id':'scene-b','graphic':'network'},{'start':4,'id':'scene-c','media':{'kind':'image'}}]
    create_sound_mix(tmp_path,tmp_path/'audio/voice.wav',duration,shots,voice_regions=[(1,3),(5,7)])
    stem,_=read(tmp_path/'audio/music-stem.wav')
    with wave.open(str(tmp_path/'audio/music-stem.wav'),'rb') as stream:
        assert stream.getnchannels()==2
        channels=np.frombuffer(stream.readframes(stream.getnframes()),dtype='<i2').reshape(-1,2)
        assert np.mean(np.abs(channels[:,0].astype(float)-channels[:,1]))>20
    def rms(a,b):return np.sqrt(np.mean(stem[int(a*sr):int(b*sr)]**2))
    lift=20*np.log10(rms(4,4.6)/rms(1.5,2.5))
    assert 6<lift<10
    sfx,_=read(tmp_path/'audio/effects-stem.wav')
    assert np.max(np.abs(sfx[int(2.6*sr):int(3*sr)]))>.001
    assert np.max(np.abs(sfx[:sr]))==0
    report=json.loads((tmp_path/'audio/sound-design.json').read_text())
    assert len(report['effect_cues'])==2
    assert report['effect_cues'][0]['source']!=report['effect_cues'][1]['source']
