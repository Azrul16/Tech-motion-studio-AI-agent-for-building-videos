"""Decode real libass frames to prove that highlight timing changes the spoken word."""
import subprocess
import shutil
import numpy as np
from backend.config import settings
from backend.captions import make_word_ass
from backend.transcription.whisper import ASRWord,ASRSegment,TranscriptionResult


def test_real_word_highlight_moves_at_the_audio_timestamps(tmp_path):
    words=[ASRWord('Hello',.1,.9,.99),ASRWord('world',1,1.8,.99)]
    source=TranscriptionResult('en',.99,[ASRSegment(.1,1.8,'Hello world',.99,words)],2,'test','int8')
    (tmp_path/'captions.ass').write_text(make_word_ass(source,640,360),encoding='utf-8')
    shutil.copytree(settings.FONTS_DIR,tmp_path/'fonts')
    output=tmp_path/'subtitles.mp4'
    subprocess.run([settings.FFMPEG_PATH,'-v','error','-y','-f','lavfi','-i','color=c=white:s=640x360:r=30:d=2',
        '-vf','ass=captions.ass:fontsdir=fonts','-c:v','libx264','-threads','2',str(output)],cwd=tmp_path,check=True)
    centers=[]
    for second in (.4,1.3):
        raw=subprocess.run([settings.FFMPEG_PATH,'-v','error','-ss',str(second),'-i',str(output),'-frames:v','1','-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True,check=True).stdout
        frame=np.frombuffer(raw,dtype=np.uint8).reshape(360,640,3)
        yellow=(frame[:,:,0]>170)&(frame[:,:,1]>150)&(frame[:,:,2]<100)
        ys,xs=np.where(yellow)
        assert len(xs)>5
        centers.append(float(xs.mean()))
    assert centers[1]>centers[0]+10
