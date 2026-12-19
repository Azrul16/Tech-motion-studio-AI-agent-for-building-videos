"""On-demand isolated ACE-Step worker; never imports Torch into the video server."""
import hashlib
import json
from pathlib import Path

from ..config import settings

SOURCE_COMMIT = '2e59c9d00d62c86ddb3d3b779203a20663f001f7'
MODEL = 'acestep-v15-turbo'


def ensure_music_cache(renderer,request_file,log,callback=None):
    folder=settings.MODELS_DIR/'ace-step'
    manifest=folder/'optimized/dit-int8.json'
    checkpoint=folder/'optimized/dit-int8.pt'
    if manifest.is_file() and checkpoint.is_file():
        try:
            saved=json.loads(manifest.read_text())
            source=json.loads((folder/'model-source.json').read_text())
            if saved.get('version')==1 and saved.get('source_revision')==source['revision'] and saved.get('bytes')==checkpoint.stat().st_size:
                return  # The isolated worker verifies the full checkpoint hash before loading.
        except (OSError,ValueError,KeyError):pass
    renderer._run([settings.PROJECT_ROOT/'.tools/ace-venv/Scripts/python.exe',
        settings.PROJECT_ROOT/'scripts/ace_worker.py',request_file,'--build-cache'],
        settings.PROJECT_ROOT,log,callback,timeout=1800)


def readiness():
    root = settings.PROJECT_ROOT
    python = root/'.tools/ace-venv/Scripts/python.exe'
    model = root/'models/ace-step'
    validation = model/'validation.json'
    source = model/'model-source.json'
    try:
        revision = json.loads(source.read_text()).get('revision') if source.is_file() else None
    except (OSError,ValueError):
        revision = None
    verified = False
    if validation.is_file():
        try:
            proof=json.loads(validation.read_text())
            verified = proof.get('source_commit') == SOURCE_COMMIT and proof.get('model_revision') == revision
        except (OSError, ValueError):
            pass
    return {'installed': python.is_file(), 'models_present': all(
        (model/name).is_dir() and any((model/name).rglob('*.safetensors'))
        for name in (MODEL, 'vae', 'Qwen3-Embedding-0.6B')),
        'verified': verified, 'model': MODEL, 'source_commit': SOURCE_COMMIT,'model_revision':revision,
        'profile': 'DiT only, INT8, CPU offload, one sample; no language model'}


def music_prompt(script, requested=None):
    return score_brief(script,requested)['prompt']


def score_brief(script,requested=None,seed=0,duration=30):
    from ..renderer_client.editorial import keywords
    lower = script.lower()
    if any(w in lower for w in ('tragedy','grief','death','disaster','memorial')):
        mood='reflective felt piano and soft strings';bpm=72;key='A Minor'
    elif any(w in lower for w in ('nature','ocean','forest','travel','landscape')):
        mood='warm acoustic guitar and delicate piano';bpm=78;key='D Major'
    else:
        mood=['warm neo-soul electric piano, brushed drums and light guitar',
              'soft acoustic piano, muted plucked guitar and gentle shaker groove',
              'mellow jazz piano, delicate mallets and restrained brushed percussion'][seed%3]
        bpm=[82,86,90][seed%3];key=['D Major','C Major','G Major'][seed%3]
    topic=', '.join(w for w in keywords(script,8) if w not in {'confidential','private','narration','script','video','about'})[:70]
    direction=requested.strip()[:120] if requested else mood
    prompt=(f'Smooth polished instrumental underscore for an explainer about {topic or "ideas"}. '
        f'{direction}. Evolving chords and a gentle musical groove, light melodic phrases, '
        'intimate opening, subtle development, resolved ending. No vocals, no horns, no heavy sub-bass or sustained drone. Leave space for spoken narration.')[:510]
    return {'prompt':prompt,'topic':topic,'mood':mood,'bpm':bpm,'key_scale':key,
        'duration':duration,'structure':{'intro_end':min(8,duration*.12),'resolution_start':max(0,duration-8)}}


def score_seed(context):
    if context.settings.get('music_seed') is not None:
        seed=int(context.settings['music_seed'])
    else:
        identity=f'{context.project_dir.name}|{getattr(context,"job_id","preview")}|{context.script}'
        seed=int(hashlib.sha256(identity.encode()).hexdigest()[:8],16) % (2**31)
    if not 0<=seed<2**31:raise ValueError('Music seed must be between 0 and 2147483647')
    return seed


def prepare_music(renderer, context, duration, callback):
    if not context.settings.get('enable_music', True):
        return None
    if context.settings.get('music_provider')=='uploaded':
        return None
    if context.settings.get('music_provider', 'ace_step') not in ('ace_step','procedural'):
        return None
    state = readiness()
    if not state['installed'] or not state['models_present'] or not state['verified']:
        raise RuntimeError('ACE-Step is not ready. Finish setup-ace.ps1, upload an instrumental track, or turn music off.')
    seed=score_seed(context)
    brief=score_brief(context.script,context.settings.get('music_prompt'),seed,duration)
    blueprint_file=context.project_dir/'plans/production-blueprint.json'
    if blueprint_file.is_file():
        blueprint=json.loads(blueprint_file.read_text(encoding='utf-8'))
        brief['visual_structure']=[{'start':s['start_frame']/blueprint['fps'],
            'graphic':s['graphic'],'transition':s['transition']} for s in blueprint['scenes']]
    request = {'prompt': brief['prompt'], 'seed': seed, 'duration': max(10,duration),
               'brief':brief,'bpm':brief['bpm'],'key_scale':brief['key_scale'],
               'job_id':getattr(context,'job_id','preview'),
               'source_commit': SOURCE_COMMIT, 'model': MODEL,'model_revision':state['model_revision']}
    key = hashlib.sha256(json.dumps(request, sort_keys=True).encode()).hexdigest()
    folder = context.project_dir/'audio'
    target = folder/'ace-music.wav'
    metadata = folder/'ace-music.json'
    if target.is_file() and metadata.is_file() and json.loads(metadata.read_text()).get('cache_key') == key:
        if blueprint_file.is_file():
            from ..director.production_blueprint import save_blueprint
            for item in blueprint['requirements']:
                if item['type']=='music':item.update(status='resolved',assets=[{'path':str(target),'source':'ACE-Step local generation'}])
            save_blueprint(context.project_dir,blueprint)
        return target
    request.update(output=str(target.resolve()), cache_key=key)
    request_file = folder/'ace-request.json'
    request_file.write_text(json.dumps(request), encoding='utf-8')
    (folder/'music-brief.json').write_text(json.dumps(brief,indent=2),encoding='utf-8')
    if context.settings.get('enable_llm',False) or context.settings.get('creative_direction',True):
        import httpx
        # Only the application's private Ollama endpoint; release its GPU allocation.
        response=httpx.post(f'http://{settings.OLLAMA_HOST}:{settings.OLLAMA_PORT}/api/generate',
            json={'model':settings.OLLAMA_MODEL,'keep_alive':0},timeout=30)
        response.raise_for_status()
    callback('Generating original instrumental music with ACE-Step', .01)
    ensure_music_cache(renderer,request_file.resolve(),folder/'ace-cache.log',
        lambda:callback('Preparing low-memory music runtime',.01))
    renderer._run([settings.PROJECT_ROOT/'.tools/ace-venv/Scripts/python.exe',
        settings.PROJECT_ROOT/'scripts/ace_worker.py', request_file.resolve()],
        settings.PROJECT_ROOT, folder/'ace-worker.log',
        lambda: callback('ACE-Step: generating the instrumental bed', .01), timeout=3600)
    if not target.is_file() or not metadata.is_file():
        raise RuntimeError('ACE-Step did not produce a verified soundtrack; see audio/ace-worker.log')
    if blueprint_file.is_file():
        from ..director.production_blueprint import save_blueprint
        for item in blueprint['requirements']:
            if item['type']=='music':item.update(status='resolved',assets=[{'path':str(target),'source':'ACE-Step local generation'}])
        save_blueprint(context.project_dir,blueprint)
    return target
