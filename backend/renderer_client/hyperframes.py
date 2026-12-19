"""Local HyperFrames adapter. No hosted renderer, paid media APIs or global installs."""
import json
import os
import hashlib
import re

from ..config import settings
from ..media.library import acquire_media
from .editorial import plan_shots
from .hyperframes_composer import build_composition
from ..media.asset_catalog import build_catalog


def configure_environment():
    paths = {'HYPERFRAMES_BROWSER_PATH': settings.CHROMIUM_PATH,
             'HYPERFRAMES_FFMPEG_PATH': settings.FFMPEG_PATH,
             'HYPERFRAMES_FFPROBE_PATH': settings.FFPROBE_PATH,
             'HYPERFRAMES_CACHE_DIR': str(settings.CACHE_DIR/'hyperframes'),
             'HYPERFRAMES_FONT_CACHE_DIR': str(settings.CACHE_DIR/'hyperframes/fonts'),
             'HYPERFRAMES_EXTRACT_CACHE_DIR': str(settings.CACHE_DIR/'hyperframes/frames'),
             'PRODUCER_LOW_MEMORY_MODE': '1', 'HYPERFRAMES_TELEMETRY_DISABLED':'1'}
    os.environ.update({k:str(v) for k,v in paths.items() if v})
    bins = [str(settings.RUNTIME_DIR/'node'), str(settings.RUNTIME_DIR/'ffmpeg/bin')]
    os.environ['PATH'] = os.pathsep.join(bins + [os.environ.get('PATH','')])


def visual_plan_key(context,scenes,fps,catalog):
    return hashlib.sha256(json.dumps({'scenes':scenes, 'script':context.script, 'fps':fps,
        'auto_media':context.settings.get('auto_media',True), 'version':19,
        'creative_direction':context.settings.get('creative_direction',True),
        'director_model':settings.OLLAMA_MODEL,
        'asset_library':[(e['relative'],e['size'],e['mtime_ns']) for e in catalog['entries']],
        'uploads':[(p.name,p.stat().st_size,p.stat().st_mtime_ns) for p in (context.project_dir/'media').glob('upload-*')]},sort_keys=True).encode()).hexdigest()


def resolve_visual_plan(context,shots,fps,catalog,callback):
    from ..director.production_blueprint import build_blueprint,resolve_blueprint,save_blueprint
    from ..media.artwork import resolve_artwork
    blueprint=build_blueprint(context.script,shots,fps,context.settings)
    save_blueprint(context.project_dir,blueprint)
    callback('Blueprint ready: searching the local asset library before free online sources')
    names=[r['name'] for r in blueprint['requirements'] if r['type']=='logo']
    artwork,artwork_events=resolve_artwork(names,catalog,
        online=context.settings.get('auto_media',True),callback=callback)
    from .creative_graphics import graphic as semantic_graphic
    from collections import Counter
    illustration_counts=Counter()
    for shot in shots:
        visual=semantic_graphic(shot)
        illustration_kind=shot.get('semantic',{}).get('illustration_kind')
        if illustration_kind:
            shot['semantic']['illustration_variant']=illustration_counts[illustration_kind]
            illustration_counts[illustration_kind]+=1
        if shot['graphic'] in {'brand-reveal','concept-focus'} and visual is None:
            shot['kind']='image'  # Search for real evidence instead of authoring a text-only placeholder.
    shots = acquire_media(context.project_dir, shots,
        enabled=context.settings.get('auto_media', True), callback=callback)
    blueprint=resolve_blueprint(blueprint,shots,build_catalog(),artwork)
    from ..director.uniqueness import assign_motion_recipes,reserve_artwork,enforce_unique_media,uniqueness_report
    media_uniqueness=enforce_unique_media(shots)
    reserve_artwork(shots,artwork)
    assign_motion_recipes(shots)
    illustration_counts=Counter()
    for shot in shots:
        visual=semantic_graphic(shot) if not shot.get('media') else None
        kind=shot.get('semantic',{}).get('illustration_kind') if not shot.get('media') else None
        if kind:
            shot['semantic']['illustration_variant']=illustration_counts[kind]
            illustration_counts[kind]+=1
        if not shot.get('media') and shot['graphic'] in {'brand-reveal','concept-focus'} and visual is None:
            raise ValueError(f"No related non-text visual found for {shot['id']}: {shot['narration']}. Refusing a blank/text-only scene.")
    # Re-resolve after reservations: removed duplicates must never count as ready.
    blueprint=build_blueprint(context.script,shots,fps,context.settings)
    blueprint=resolve_blueprint(blueprint,shots,build_catalog(),artwork)
    for scene,shot in zip(blueprint['scenes'],shots):
        scene['motion_recipe']=shot['production']['motion_recipe']
        scene['artwork_allowed']=shot['production']['artwork_allowed']
    blueprint['uniqueness']=uniqueness_report(shots,media_uniqueness)
    blueprint['artwork_search_events']=artwork_events
    analysis_file=context.project_dir/'plans/script-analysis.json'
    if context.settings.get('creative_direction',True) and analysis_file.is_file():
        blueprint['script_analysis']=json.loads(analysis_file.read_text(encoding='utf-8'))
    if context.settings.get('music_provider')=='uploaded':
        track=next((p for p in (context.project_dir/'media').glob('upload-*') if p.suffix.lower() in {'.wav','.mp3','.aac','.m4a','.flac','.ogg'}),None)
        for item in blueprint['requirements']:
            if item['type']=='music':item.update(status='resolved' if track else 'unresolved',assets=[{'path':str(track),'source':'User supplied'}] if track else [])
    save_blueprint(context.project_dir,blueprint)
    return shots


def prepare_visual_plan(renderer, context, scenes, fps, callback):
    configure_environment()
    catalog=build_catalog()
    plan_file = context.project_dir/'plans/editorial-shots.json'
    key=visual_plan_key(context,scenes,fps,catalog)
    key_file = plan_file.with_suffix('.key')
    if plan_file.exists():
        shots = json.loads(plan_file.read_text(encoding='utf-8'))
        # A retry with changed timing must rebuild; orientation changes can reuse the same plan.
        valid = shots and (context.project_dir/'plans/production-blueprint.json').is_file() and key_file.exists() and key_file.read_text() == key and all(
            not s.get('media') or os.path.isfile(s['media']['path']) for s in shots)
    else:
        valid = False
    if not valid:
        shots = plan_shots(scenes, fps, context.script)
        plan_file.parent.mkdir(exist_ok=True)
        plan_file.write_text(json.dumps(shots,indent=2,ensure_ascii=False),encoding='utf-8')
        if context.settings.get('creative_direction',True):
            callback('Local creative director: designing topic-specific scenes')
            renderer._run([settings.PROJECT_ROOT/'.venv/Scripts/python.exe',
                settings.PROJECT_ROOT/'scripts/plan_creative.py',plan_file.resolve()],settings.PROJECT_ROOT,
                plan_file.parent/'creative-director.log',lambda:callback('Local model is directing scene objects and actions',.02),timeout=1800)
            shots=json.loads(plan_file.read_text(encoding='utf-8'))
        shots=resolve_visual_plan(context,shots,fps,catalog,callback)
        if any(s.get('spoken_words') for s in shots):
            from ..alignment.spoken_timeline import sync_report
            report=sync_report(shots,fps,scenes[-1]['end_frame']/fps)
            (context.project_dir/'output/synchronization-report.json').write_text(json.dumps(report,indent=2),encoding='utf-8')
            if report['errors']:raise ValueError('Scene synchronization audit failed; see synchronization-report.json')
        plan_file.parent.mkdir(exist_ok=True)
        plan_file.write_text(json.dumps(shots, indent=2, ensure_ascii=False), encoding='utf-8')
        key_file.write_text(visual_plan_key(context,scenes,fps,build_catalog()))
    return shots


def render_visual(renderer, context, scenes, payload, assets, log, callback):
    configure_environment()
    fps=payload["fps"]
    shots=prepare_visual_plan(renderer,context,scenes,fps,callback)
    plan_file=context.project_dir/"plans/editorial-shots.json"
    media_records=[s[k] for s in shots for k in ('media','background_media') if s.get(k)]
    used = list({(m.get('source'),m.get('path')):m for m in media_records}.values())
    (context.project_dir/'output/media-credits.json').write_text(json.dumps(used,indent=2,ensure_ascii=False),encoding='utf-8')
    director_report=plan_file.parent/'creative-direction-report.json'
    if director_report.exists():
        from shutil import copy2
        copy2(director_report,context.project_dir/'output/creative-direction-report.json')
    report = context.project_dir/'media/search-report.json'
    if report.exists():
        from shutil import copy2
        copy2(report,context.project_dir/'output/media-search-report.json')
    duration = scenes[-1]['end_frame']/fps
    composition = assets/'hyperframes'
    build_composition(composition, shots, payload['width'], payload['height'], fps, duration)
    callback('HyperFrames: checking layout, animation, contrast and runtime')
    renderer._run([settings.RUNTIME_DIR/'node/node.exe',
                   settings.PROJECT_ROOT/'tools/node_modules/hyperframes/dist/cli.js',
                   'check',str(composition.resolve()),'--json'],settings.PROJECT_ROOT,
                  assets/'visual-check.log',lambda:callback('Checking scene layout and motion',.04),timeout=900)
    joined = assets/'visual.mp4'
    log.write_text('',encoding='utf-8')
    callback(f'HyperFrames: animating {len(shots)} shots, camera moves and media')
    def progress():
        pct = 0
        if log.exists():
            with log.open('rb') as stream:
                stream.seek(max(0,log.stat().st_size-8192))
                reports = re.findall(rb'@hf-progress (\{[^\r\n]+\})',stream.read())
            if reports:
                pct = json.loads(reports[-1]).get('pct',0)
        callback(f'HyperFrames: animated frames {pct}%',.08+.77*pct/100)
    renderer._run([settings.RUNTIME_DIR/'node/node.exe',
                   settings.PROJECT_ROOT/'tools/node_modules/hyperframes/dist/cli.js',
                   'render', str(composition.resolve()), '--output', str(joined.resolve()),
                   '--fps', str(fps), '--quality', 'looks', '--workers', '1',
                   '--low-memory-mode',
                   '--frames-cache-dir', str(settings.CACHE_DIR/'hyperframes/frames')],
                  settings.PROJECT_ROOT, log, progress, timeout=7200)
    if not joined.is_file() or joined.stat().st_size < 1000:
        raise RuntimeError('HyperFrames did not produce a visual master')
    return joined
