"""Apply the final resolution-aware captions to the real export's original visual masters."""
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from backend.config import settings
from backend.captions import parse_captions, make_ass
from backend.audio.processing import get_audio_info
from backend.renderer_client.native import NativeRenderer


def main():
    project_id = json.loads((ROOT / 'logs/real-test-project.json').read_text())['project_id']
    project = settings.PROJECTS_DIR / project_id
    output = project / 'output'
    narration = project / 'audio/mix.wav'
    duration = get_audio_info(narration).duration
    renderer = NativeRenderer()
    manifest = json.loads((output / 'manifest.json').read_text(encoding='utf-8'))
    captions = parse_captions((output / 'captions.srt').read_text(encoding='utf-8'))
    for orientation, width, height, filename in [
        ('landscape', 2560, 1440, 'youtube_2k.mp4'), ('portrait', 1440, 2560, 'facebook_2k.mp4'),
    ]:
        ass = output / f'captions-{orientation}.ass'
        ass.write_text(make_ass(captions, width, height, 30), encoding='utf-8')
        visual = output / f'render-{orientation}/visual.mp4'
        staging = output / f'.{filename}.refining.mp4'
        print('Refining', orientation, flush=True)
        renderer._run([settings.FFMPEG_PATH, '-hide_banner', '-loglevel', 'error', '-y',
            '-i', visual.resolve(), '-i', narration.resolve(), '-map', '0:v:0', '-map', '1:a:0',
            '-vf', f'ass={ass.name}:fontsdir=fonts', '-c:v', 'libx264', '-preset', 'veryfast',
            '-crf', '20', '-threads', '2', '-c:a', 'aac', '-b:a', '192k', '-t', str(duration),
            '-movflags', '+faststart', staging.name], output, output / 'caption-refinement.log', timeout=1200)
        validation = renderer.validate_output(staging, width, height, 30, duration)
        if not validation['valid']:
            raise RuntimeError(validation)
        staging.replace(output / filename)
        manifest['outputs'][orientation]['validation'] = validation
    (output / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    print('REAL_CAPTIONS_REFINED_AND_VALIDATED', project_id, flush=True)


if __name__ == '__main__':
    main()
