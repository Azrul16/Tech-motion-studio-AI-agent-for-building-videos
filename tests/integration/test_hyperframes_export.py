"""Exercise the actual app adapter, local CLI, Chromium, FFmpeg and narration mux."""
from pathlib import Path
from types import SimpleNamespace
import subprocess
import shutil

from backend.config import settings
from backend.renderer_client.native import NativeRenderer
from backend.scene_graph.compiler import CompiledScene, CompiledStoryboard
from backend.transcription.whisper import ASRSegment, ASRWord, TranscriptionResult


def test_real_hyperframes_motion_export_both_orientations(tmp_path):
    (tmp_path/'audio').mkdir()
    (tmp_path/'transcription').mkdir()
    audio = tmp_path/'audio/mix.wav'
    subprocess.run([settings.FFMPEG_PATH,'-v','error','-y','-f','lavfi','-i','sine=frequency=440:sample_rate=16000','-t','3',str(audio)],check=True)
    (tmp_path/'media').mkdir()
    subprocess.run([settings.FFMPEG_PATH,'-v','error','-y','-f','lavfi','-i','testsrc2=size=320x180:rate=30','-t','3','-c:v','libx264','-threads','2',str(tmp_path/'media/upload-a.mp4')],check=True)
    shutil.copy2(settings.ASSETS_DIR/'media/nasa-supercomputer.jpg',tmp_path/'media/upload-b.jpg')
    (tmp_path/'transcription/captions.vtt').write_text('WEBVTT\n',encoding='utf-8')
    segment = ASRSegment(0,1.5,'A neural network connects information.',.99,[ASRWord(word,i*.3,(i+1)*.3,.99) for i,word in enumerate('A neural network connects information.'.split())])
    context = SimpleNamespace(project_dir=tmp_path,script=segment.text,
        settings={'renderer':'hyperframes','auto_media':False,'creative_direction':False,'quality':'draft','orientations':['landscape','portrait'],'enable_music':False},
        processed_audio=SimpleNamespace(mix_path=audio),
        transcription=TranscriptionResult('en',.99,[segment],1.5,'test','int8'),
        scene_graph=CompiledStoryboard(90,30,[CompiledScene(duration_frames=30,narration_text=segment.text,start_frame=i*30,end_frame=(i+1)*30) for i in range(3)]))
    exports = NativeRenderer().render(context,lambda *_:None)
    for orientation,result in exports.items():
        assert result['renderer'] == 'hyperframes'
        assert result['validation']['valid']
        composition = tmp_path/f'output/render-{orientation}/hyperframes'
        assert (composition/'index.html').is_file()
        assert (composition/'shot-plan.json').is_file()
        assert Path(result['path']).is_file()
        # Decoded frames must differ within the animated shot; metadata alone cannot prove motion.
        import hashlib
        hashes = []
        for at in (1.15,1.8):
            frame = subprocess.run([settings.FFMPEG_PATH,'-v','error','-ss',str(at),'-i',result['path'],'-frames:v','1','-f','rawvideo','-pix_fmt','rgb24','-'],capture_output=True,check=True).stdout
            hashes.append(hashlib.sha256(frame).hexdigest())
        assert hashes[0] != hashes[1]
