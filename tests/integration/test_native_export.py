"""Real local decoder and renderer checks: no mocked browser or FFmpeg."""
from pathlib import Path
import subprocess
from types import SimpleNamespace

from faster_whisper.audio import decode_audio
from backend.config import settings
from backend.renderer_client.native import NativeRenderer
from backend.scene_graph.compiler import CompiledScene, CompiledStoryboard
from backend.transcription.whisper import ASRSegment, ASRWord, TranscriptionResult


def test_real_decoder_and_both_native_export_orientations(tmp_path):
    (tmp_path / 'audio').mkdir()
    (tmp_path / 'transcription').mkdir()
    audio = tmp_path / 'audio/mix.wav'
    subprocess.run([settings.FFMPEG_PATH, '-hide_banner', '-loglevel', 'error', '-y',
                    '-f', 'lavfi', '-i', 'sine=frequency=440:sample_rate=16000', '-t', '1',
                    '-ac', '1', str(audio)], check=True)
    samples = decode_audio(str(audio))
    assert len(samples) == 16000  # Exercises the formerly incompatible av.open call.
    text = 'One token at a time.'
    segment = ASRSegment(0, 1, text, .95, [ASRWord(word,i*.2,(i+1)*.2,.95) for i,word in enumerate(text.split())])
    (tmp_path / 'transcription/captions.vtt').write_text('WEBVTT\n', encoding='utf-8')
    context = SimpleNamespace(
        project_dir=tmp_path, script=text,
        settings={'quality': 'draft', 'orientations': ['landscape', 'portrait'], 'enable_captions': True, 'renderer':'native','enable_music':False},
        processed_audio=SimpleNamespace(mix_path=audio),
        transcription=TranscriptionResult('en', .99, [segment], 1, 'test', 'int8'),
        scene_graph=CompiledStoryboard(30, 30, [CompiledScene(duration_frames=30,
            narration_text=text, start_frame=0, end_frame=30)]),
    )
    outputs = NativeRenderer().render(context, lambda *_: None)
    assert set(outputs) == {'landscape', 'portrait'}
    for orientation, output in outputs.items():
        assert output['validation']['valid']
        assert Path(output['path']).is_file()
        assert output['validation']['audio']['codec'] == 'aac'
        assert not list((tmp_path / 'output').glob('.*encoding.mp4'))
        assert not list((tmp_path / f'output/render-{orientation}').glob('clip-*.mp4'))
    assert outputs['landscape']['width'] == 1280
    assert outputs['portrait']['width'] == 720
