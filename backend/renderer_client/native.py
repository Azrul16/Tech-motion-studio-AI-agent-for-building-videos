"""Free, local Chromium/SVG scene rendering and FFmpeg assembly."""
import json
import math
from pathlib import Path
import shutil
import subprocess
import time
from fractions import Fraction

import psutil

from ..config import settings
from ..audio.processing import get_audio_info
from ..transcription.whisper import ASRSegment, format_srt,format_vtt
from ..captions import make_word_ass,word_caption_data


class NativeRenderer:
    def _run(self, command, cwd, log_path, callback=None, timeout=600):
        started = time.monotonic()
        with log_path.open('a', encoding='utf-8') as log:
            process = subprocess.Popen([str(x) for x in command], cwd=cwd,
                                       stdout=log, stderr=subprocess.STDOUT)
            try:
                while process.poll() is None:
                    if time.monotonic() - started > timeout:
                        raise TimeoutError(f'Render command exceeded {timeout}s; see {log_path}')
                    if callback:
                        callback()
                    time.sleep(1)
                if process.returncode:
                    tail = log_path.read_text(encoding='utf-8', errors='replace')[-1800:]
                    raise RuntimeError(f'Render failed ({process.returncode}): {tail}')
            except BaseException:
                try:
                    parent = psutil.Process(process.pid)
                    for child in parent.children(recursive=True):
                        child.kill()
                    parent.kill()
                except psutil.NoSuchProcess:
                    pass
                process.wait()
                raise

    @staticmethod
    def caption_segments(transcription):
        result = []
        for segment in transcription.segments:
            if not segment.words:
                result.append(segment)
                continue
            for index in range(0, len(segment.words), 7):
                words = segment.words[index:index + 7]
                result.append(ASRSegment(words[0].start, words[-1].end,
                                         ' '.join(w.word.strip() for w in words),
                                         segment.confidence, words))
        return result

    def render(self, context, callback):
        fps = int(context.settings.get('fps', 30))
        duration = get_audio_info(context.processed_audio.mix_path).duration
        total_frames = math.ceil(duration * fps)
        output = context.project_dir / 'output'
        output.mkdir(exist_ok=True)
        from ..alignment.caption_words import align_caption_words
        caption_transcription,caption_alignment=align_caption_words(context.script,context.transcription)
        (output / 'captions.srt').write_text(format_srt(self.caption_segments(caption_transcription)), encoding='utf-8')
        (output / 'captions.vtt').write_text(format_vtt(self.caption_segments(caption_transcription)), encoding='utf-8')
        (output/'word-captions.json').write_text(json.dumps(word_caption_data(caption_transcription),ensure_ascii=False),encoding='utf-8')
        (output/'caption-alignment-report.json').write_text(json.dumps(caption_alignment,ensure_ascii=False,indent=2),encoding='utf-8')
        quality = context.settings.get('quality', 'final')
        requested = context.settings.get('orientations', ['landscape', 'portrait'])
        if not requested or any(o not in ('landscape', 'portrait') for o in requested):
            raise ValueError('Select landscape and/or portrait')
        browser = settings.CHROMIUM_PATH
        if not browser or not Path(browser).is_file():
            raise RuntimeError('Project-local Chromium is missing. Run setup.bat first.')
        results = {}
        final_audio = None
        from ..alignment.spoken_timeline import spoken_scenes
        scenes=spoken_scenes(caption_transcription,caption_alignment,fps,duration)
        (output/'spoken-timeline.json').write_text(json.dumps({'fps':fps,'duration':duration,'scenes':scenes},indent=2,ensure_ascii=False),encoding='utf-8')
        if not scenes or sum(s['frames'] for s in scenes) != total_frames:
            raise RuntimeError('Scene timing does not cover the narration exactly')
        if context.settings.get('renderer','hyperframes')=='hyperframes':
            from .hyperframes import prepare_visual_plan
            prepare_visual_plan(self,context,scenes,fps,lambda message,p=0:callback(p,message))
        from ..audio.ace_step import prepare_music
        generated_music = prepare_music(self, context, duration,
            lambda message, p=0: callback(p, message))
        for orientation_index, orientation in enumerate(requested):
            width, height = ((2560, 1440) if orientation == 'landscape' else (1440, 2560))
            if quality == 'draft':
                width, height = ((1280, 720) if orientation == 'landscape' else (720, 1280))
            assets = output / f'render-{orientation}'
            assets.mkdir(exist_ok=True)
            payload = {'width': width, 'height': height, 'fps': fps, 'scenes': scenes,
                       'topic_text': context.script,
                       'browser': browser, 'fonts': str(settings.FONTS_DIR.resolve())}
            props = assets / 'scenes.json'
            props.write_text(json.dumps(payload, ensure_ascii=False), encoding='utf-8')
            log = assets / 'render.log'
            base = orientation_index / len(requested)
            if context.settings.get('renderer', 'hyperframes') == 'hyperframes':
                from .hyperframes import render_visual
                segments = []
                joined = render_visual(self, context, scenes, payload, assets, log,
                                       lambda message, p=.4: callback(base + p / len(requested), message))
            else:
                joined, segments = self._render_stills(scenes, payload, assets, log,
                    lambda message: callback(base, message))
            if final_audio is None:
                from ..audio.sound_design import create_sound_mix
                plan_file = context.project_dir/'plans/editorial-shots.json'
                sound_shots = json.loads(plan_file.read_text(encoding='utf-8')) if plan_file.exists() else [
                    {'start':scene['start_frame']/fps,'id':f'scene-{i}','graphic':'layers'} for i,scene in enumerate(scenes)]
                final_audio = create_sound_mix(context.project_dir,context.processed_audio.mix_path,duration,sound_shots,
                    music=context.settings.get('enable_music',True),effects=context.settings.get('enable_sfx',True),
                    generated_music=generated_music,voice_regions=getattr(context.processed_audio,'vad_segments',None))
                shutil.copy2(context.project_dir/'audio/sound-design.json',output/'soundtrack-credits.json')
                shutil.copy2(final_audio,output/'audio_master.wav')
                cleanup=context.project_dir/'audio/voice_enhanced-isolated.cleanup.json'
                if context.settings.get('noise_cancellation',True) and cleanup.is_file():
                    shutil.copy2(cleanup,output/'voice-cleanup.json')
                if context.settings.get('clean_audio', True) or context.settings.get('noise_cancellation',True):
                    shutil.copy2(context.processed_audio.mix_path,output/'voice_enhanced.wav')
            filename = 'youtube_2k.mp4' if orientation == 'landscape' else 'facebook_2k.mp4'
            if quality == 'draft':
                filename = f'{orientation}_preview.mp4'
            target = output / filename
            staging = output / ('.' + filename + '.encoding.mp4')
            font_dir = output / 'fonts'
            shutil.copytree(settings.FONTS_DIR, font_dir, dirs_exist_ok=True)
            (output / f'captions-{orientation}.ass').write_text(make_word_ass(caption_transcription,width,height,fps), encoding='utf-8')
            filters = [f'ass=captions-{orientation}.ass:fontsdir=fonts'] if context.settings.get('enable_captions', True) else []
            command = [settings.FFMPEG_PATH, '-hide_banner', '-loglevel', 'error', '-y',
                       '-i', str(joined.resolve()), '-i', str(final_audio.resolve())]
            if filters:
                command += ['-vf', ','.join(filters), '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20', '-threads', '2']
            else:
                command += ['-c:v', 'copy']
            command += ['-map', '0:v:0', '-map', '1:a:0', '-c:a', 'aac', '-b:a', '192k',
                        '-t', str(duration), '-movflags', '+faststart', staging.name]
            callback(base + .9 / len(requested), f'{orientation}: adding narration and captions')
            self._run(command, output, log,
                      lambda: callback(base + .9 / len(requested), f'{orientation}: adding narration and captions'), timeout=1800)
            validation = self.validate_output(staging, width, height, fps, duration)
            if not validation['valid']:
                raise RuntimeError(f'{orientation} output validation failed: {validation}')
            staging.replace(target)
            for temporary in [*segments, joined]:
                temporary.unlink(missing_ok=True)
            results[orientation] = {'path': str(target), 'width': width, 'height': height, 'validation': validation,
                                    'renderer': context.settings.get('renderer', 'hyperframes')}
            callback((orientation_index + 1) / len(requested), f'{orientation}: export validated')
        return results

    def _render_stills(self, scenes, payload, assets, log, callback):
            """Explicit lightweight fallback; never silently replace the motion renderer."""
            width, height, fps = payload['width'], payload['height'], payload['fps']
            props = assets / 'scenes.json'
            callback(f'Drawing {len(scenes)} static scenes')
            self._run([settings.RUNTIME_DIR / 'node/node.exe',
                       settings.PROJECT_ROOT / 'renderer-free/snapshot.mjs', props.resolve()],
                      settings.PROJECT_ROOT, log,
                      lambda: callback('Drawing static scenes'))
            segments = []
            for index, scene in enumerate(scenes):
                callback(f'Encoding static scene {index + 1}/{len(scenes)}')
                segment = assets / f'clip-{index:03d}.mp4'
                self._run([settings.FFMPEG_PATH, '-hide_banner', '-loglevel', 'error', '-y',
                           '-loop', '1', '-i', f'scene-{index:03d}.png',
                           '-vf', f"zoompan=z='min(zoom+0.000025,1.025)':x='iw/2-iw/zoom/2':y='ih/2-ih/zoom/2':d={scene['frames']}:s={width}x{height}:fps={fps}",
                           '-frames:v', scene['frames'], '-c:v', 'libx264', '-preset', 'ultrafast',
                           '-crf', '20', '-threads', '2', '-pix_fmt', 'yuv420p', '-an', segment.name],
                          assets, log, lambda: callback(f'Encoding static scene {index + 1}/{len(scenes)}'))
                segments.append(segment)
            listing = assets / 'concat.txt'
            listing.write_text(''.join(f"file '{p.name}'\n" for p in segments), encoding='utf-8')
            joined = assets / 'visual.mp4'
            self._run([settings.FFMPEG_PATH, '-hide_banner', '-loglevel', 'error', '-y',
                       '-f', 'concat', '-safe', '0', '-i', listing.name, '-c', 'copy', joined.name], assets, log)
            return joined, segments

    def validate_output(self, path, width, height, fps, duration):
        result = subprocess.run([settings.FFPROBE_PATH, '-v', 'error', '-show_streams', '-show_format',
                                 '-of', 'json', str(path)], capture_output=True, text=True, timeout=30, check=True)
        data = json.loads(result.stdout)
        video = next((s for s in data['streams'] if s['codec_type'] == 'video'), {})
        audio = next((s for s in data['streams'] if s['codec_type'] == 'audio'), {})
        actual_duration = float(data['format']['duration'])
        valid = bool(video and audio and video['width'] == width and video['height'] == height
                     and video.get('codec_name') == 'h264' and audio.get('codec_name') == 'aac'
                     and abs(float(Fraction(video['r_frame_rate'])) - fps) < .01
                     and abs(actual_duration - duration) <= max(.15, 2 / fps)
                     and path.stat().st_size > 1000)
        return {'valid': valid, 'duration': actual_duration, 'expected_duration': duration,
                'video': {'width': video.get('width'), 'height': video.get('height'), 'codec': video.get('codec_name')},
                'audio': {'codec': audio.get('codec_name')}, 'fps': fps, 'size': path.stat().st_size}
