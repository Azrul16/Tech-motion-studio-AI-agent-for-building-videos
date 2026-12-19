"""Bounded free-media acquisition with attribution and explicit missing-asset reports."""
import hashlib
import html
import ipaddress
import json
import re
import socket
import subprocess
from pathlib import Path
from urllib.parse import urlparse

import httpx
from ..renderer_client.editorial import keywords

ALLOWED_LICENSES = {'by', 'by-sa', 'cc0', 'pdm'}
HEADERS = {'User-Agent': 'TechMotionStudioV2/2.0 (local open-source video editor; media attribution retained)'}


def public_url(url):
    parsed = urlparse(url)
    if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError('Media must use a public HTTPS URL')
    addresses = socket.getaddrinfo(parsed.hostname, 443, type=socket.SOCK_STREAM)
    if not addresses or any(not ipaddress.ip_address(item[4][0]).is_global for item in addresses):
        raise ValueError('Private/local media downloads are blocked')


def download(client, url, target, limit=24*1024*1024):
    # Validate every redirect; never follow a provider URL into a private service.
    for _ in range(5):
        public_url(url)
        with client.stream('GET', url, follow_redirects=False) as response:
            if response.is_redirect:
                from urllib.parse import urljoin
                url = urljoin(url, response.headers['location'])
                continue
            response.raise_for_status()
            if int(response.headers.get('content-length', 0)) > limit:
                raise ValueError('Media exceeds the download limit')
            staging = target.with_suffix(target.suffix + '.part')
            try:
                size = 0
                with staging.open('wb') as output:
                    for chunk in response.iter_bytes():
                        size += len(chunk)
                        if size > limit:
                            raise ValueError('Media exceeds the download limit')
                        output.write(chunk)
                if size < 100:
                    raise ValueError('Empty media download')
                staging.replace(target)
            finally:
                staging.unlink(missing_ok=True)
            return
    raise ValueError('Too many media redirects')


def openverse(client, query):
    response = client.get('https://api.openverse.org/v1/images/', params={
        'q': query, 'page_size': 8, 'license': 'by,by-sa,cc0,pdm', 'mature': 'false'})
    response.raise_for_status()
    terms = set(keywords(query, 8))
    candidates = []
    for item in response.json().get('results', []):
        if item.get('license') not in ALLOWED_LICENSES:
            continue
        tags = ' '.join(t.get('name', '') for t in item.get('tags', []))
        overlap = terms & set(keywords(item.get('title', '') + ' ' + tags, 100))
        if not overlap or (len(terms) >= 3 and len(overlap) < 2):
            continue
        candidates.append(dict(url=item['url'], title=item.get('title', query),
            creator=item.get('creator', 'Unknown'), license=item['license'],
            license_url=item.get('license_url'), source=item.get('foreign_landing_url'),
            kind='image', score=len(overlap)))
    return sorted(candidates, key=lambda item: item['score'], reverse=True)


def commons_video(client, query):
    response = client.get('https://commons.wikimedia.org/w/api.php', params={
        'action':'query', 'generator':'search', 'gsrsearch':f'filetype:video {query}',
        'gsrnamespace':6, 'gsrlimit':5, 'prop':'imageinfo', 'iiprop':'url|extmetadata', 'format':'json'})
    response.raise_for_status()
    candidates = []
    for page in response.json().get('query', {}).get('pages', {}).values():
        info = page.get('imageinfo', [{}])[0]
        meta = info.get('extmetadata', {})
        clean = lambda key: html.unescape(re.sub('<[^>]+>', '', meta.get(key, {}).get('value', '')))
        license_name = clean('LicenseShortName').lower()
        if not any(label in license_name for label in ('cc by', 'cc0', 'public domain')) or any(x in license_name for x in ('-nc', '-nd')):
            continue
        title = page.get('title', '')
        if not set(keywords(query, 8)) & set(keywords(title + ' ' + clean('ImageDescription'), 100)):
            continue
        url = info.get('url', '')
        if not url.lower().endswith(('.webm', '.mp4', '.ogv')):
            continue
        candidates.append(dict(url=url, title=title, creator=clean('Artist'), license=license_name,
            license_url=clean('LicenseUrl'), source=info.get('descriptionurl'), kind='video'))
    return candidates


def commons_images(client,query,logos=False):
    """Independent free image provider when Openverse is unavailable."""
    parameters={
        'action':'query','generator':'search','gsrsearch':query if logos else f'filetype:bitmap {query}',
        'gsrnamespace':6,'gsrlimit':8,'prop':'imageinfo','iiprop':'url|extmetadata',
        'iiurlwidth':1600,'format':'json'}
    if logos and query.casefold()=='windows logo':
        # Reviewed canonical Commons file, avoiding fan art and old wordmarks.
        parameters={k:v for k,v in parameters.items() if k not in {'generator','gsrsearch','gsrnamespace','gsrlimit'}}
        parameters['titles']='File:Windows logo - 2021.svg'
    response=client.get('https://commons.wikimedia.org/w/api.php',params=parameters)
    response.raise_for_status();candidates=[];terms=set(keywords(query,8))
    for page in response.json().get('query',{}).get('pages',{}).values():
        info=page.get('imageinfo',[{}])[0];meta=info.get('extmetadata',{})
        clean=lambda key:html.unescape(re.sub('<[^>]+>','',meta.get(key,{}).get('value','')))
        license_name=clean('LicenseShortName').lower()
        if not any(label in license_name for label in ('cc by','cc0','public domain')) or any(label in license_name for label in ('-nc','-nd')):continue
        title=page.get('title','');overlap=terms&set(keywords(title+' '+clean('ImageDescription'),100))
        if not overlap or len(terms)>=3 and len(overlap)<2:continue
        if logos and 'logo' not in (title+' '+clean('ImageDescription')).lower():continue
        if logos:
            name=re.sub(r'\s+logo$','',query,flags=re.I).strip()
            if not re.search(r'(?<!\w)'+re.escape(name)+r'(?!\w)',title+' '+clean('ImageDescription'),re.I):continue
            if re.search(r'fan[ -]?made|unofficial|parody|redesign|reimagined|mockup|fictional',title+' '+clean('ImageDescription'),re.I):continue
            if not re.search(r'\d',name) and re.search(re.escape(name)+r'\s+\d+(?:\.\d+)*\s+(?:logo|icon)',title,re.I):continue
        url=info.get('thumburl') or info.get('url','')
        if Path(urlparse(url).path).suffix.lower() not in ('.jpg','.jpeg','.png','.webp'):continue
        candidates.append(dict(url=url,title=title,creator=clean('Artist'),license=license_name,
            license_url=clean('LicenseUrl'),source=info.get('descriptionurl'),kind='image',score=len(overlap)))
    return sorted(candidates,key=lambda item:item['score'],reverse=True)


def acquire_media(project_dir, shots, enabled=True, callback=None, max_downloads=None):
    media_dir = project_dir / 'media'
    media_dir.mkdir(exist_ok=True)
    if max_downloads is None:max_downloads=max(1,3*sum(s.get('kind') in {'footage','image'} for s in shots))
    manifest_file = media_dir / 'sources.json'
    records = json.loads(manifest_file.read_text(encoding='utf-8')) if manifest_file.exists() else []
    # Uploaded media is authoritative, never overwritten or deleted by search.
    uploaded = [p for p in sorted(media_dir.glob('*')) if p.suffix.lower() in ('.mp4','.webm','.mov','.jpg','.jpeg','.png','.webp') and p.name.startswith('upload-')]
    warnings = []
    queries = {}
    from .asset_catalog import build_catalog,choose_broll,choose_image
    catalog=build_catalog()
    used_broll=set()
    used_library_images=set()
    used_images = set()
    perceptual_images=[]
    used_urls = set()
    downloads = 0
    def reserve_image(path):
        with Path(path).open('rb') as source:
            digest = hashlib.file_digest(source,'sha256').hexdigest()
        if digest in used_images:
            return False
        from ..config import settings
        thumbnail=subprocess.run([settings.FFMPEG_PATH,'-v','error','-i',str(path),'-vf','scale=9:8,format=gray',
            '-frames:v','1','-f','rawvideo','-'],capture_output=True,timeout=20)
        if thumbnail.returncode or len(thumbnail.stdout)!=72:
            return False
        pixels=thumbnail.stdout
        fingerprint=0
        for row in range(8):
            for col in range(8):
                fingerprint=(fingerprint<<1)|int(pixels[row*9+col]>pixels[row*9+col+1])
        if any((fingerprint^previous).bit_count()<=3 for previous in perceptual_images):
            return False
        used_images.add(digest)
        perceptual_images.append(fingerprint)
        return True
    with httpx.Client(headers=HEADERS, timeout=18) as client:
        for index, shot in enumerate(shots):
            if callback:
                callback(f"Finding media for shot {index+1}/{len(shots)}")
            if shot['kind'] == 'graphic':
                continue
            if uploaded:
                for path in uploaded[(index//2)%len(uploaded):] + uploaded[:(index//2)%len(uploaded)]:
                    is_video = path.suffix.lower() in ('.mp4','.webm','.mov')
                    if (is_video and str(path) not in used_broll) or (not is_video and reserve_image(path)):
                        if is_video:used_broll.add(str(path))
                        shot['media'] = {'path':str(path), 'kind':'video' if is_video else 'image', 'title':'Your uploaded media', 'creator':'User supplied', 'license':'user supplied'}
                        break
                if shot.get('media'):
                    continue
            if shot['kind']=='footage':
                local=choose_broll(shot,catalog,used_broll)
                if local:
                    shot['media']=local
                    continue
            if shot['kind']=='image':
                while local:=choose_image(shot,catalog,used_library_images):
                    if reserve_image(local['path']):
                        shot['media']=local;break
                if shot.get('media'):continue
            query = shot['query']
            if shot['kind'] == 'image' and query == 'artificial intelligence':
                query = {'tokens':'computer keyboard', 'network':'neural network',
                         'matrix':'computer code', 'layers':'computer processor',
                         'bars':'data visualization', 'orbit':'computer screen'}.get(shot['graphic'],query)
                shot['query'] = query
            # A small audited local library avoids dependence on search uptime for known concepts.
            # This plate is explicitly computing B-roll, never presented as the subject's actual servers.
            if enabled and shot['kind'] == 'footage' and any(term in query for term in ('artificial intelligence','computer server','computer network','computing')):
                from ..config import settings
                curated = settings.ASSETS_DIR/'media/nasa-supercomputer.mov'
                if curated.is_file() and str(curated) not in used_broll:
                    used_broll.add(str(curated))
                    shot['media'] = dict(path=str(curated), kind='video', title='NASA NCCS supercomputer — illustrative computing B-roll',
                        creator='NASA/GSFC · Jamal Smith / Chris Smith', license='public domain',
                        source='https://science.nasa.gov/svs/nccs-video-files/',
                        license_url='https://science.nasa.gov/svs/svs-faq/')
                    records.append({**shot['media'], 'query':query, 'file':str(curated.resolve())})
                    continue
            if query not in queries:
                cached = next((r for r in records if r.get('query') == query and r.get('url') not in used_urls and 'source:'+str(r.get('source')) not in used_urls and
                    (r.get('kind') == 'image' if shot['kind'] == 'image' else True) and (media_dir/r['file']).is_file()), None)
                queries[query] = cached
                if not cached and enabled and downloads < max_downloads:
                    candidates = []
                    try:
                        if shot['kind'] == 'footage':
                            candidates = commons_video(client, query)
                    except (httpx.HTTPError, ValueError) as error:
                        warnings.append(f'{query}: search unavailable ({type(error).__name__})')
                    if not candidates:
                        try:
                            candidates = openverse(client, query)
                            if not candidates and shot.get('broad_query') != query:
                                candidates = openverse(client, shot.get('broad_query', query))
                        except (httpx.HTTPError, ValueError) as error:
                            warnings.append(f'{query}: image search unavailable ({type(error).__name__})')
                    if not candidates:
                        try:candidates=commons_images(client,query)
                        except (httpx.HTTPError,ValueError) as error:
                            warnings.append(f'{query}: Wikimedia image search unavailable ({type(error).__name__})')
                    for candidate in candidates[:3]:
                        if candidate['url'] in used_urls:
                            continue
                        if 'source:'+str(candidate.get('source')) in used_urls:
                            continue
                        suffix = Path(urlparse(candidate['url']).path).suffix.lower()
                        if suffix not in ('.jpg','.jpeg','.png','.webp','.webm','.mp4','.ogv'):
                            continue
                        filename = hashlib.sha256(candidate['url'].encode()).hexdigest()[:16] + suffix
                        try:
                            path = media_dir/filename
                            if not path.exists():
                                download(client, candidate['url'], path)
                                downloads += 1
                            from ..config import settings
                            probe = subprocess.run([settings.FFPROBE_PATH, '-v','error','-show_streams','-of','json',str(path)],
                                                   capture_output=True, text=True, timeout=20)
                            if probe.returncode or not any(s.get('codec_type') == 'video' and s.get('width',0)>0 and s.get('height',0)>0 for s in json.loads(probe.stdout).get('streams', [])):
                                raise ValueError('Downloaded asset is not readable visual media')
                            cached = {**candidate, 'query':query, 'file':filename}
                            records.append(cached)
                            queries[query] = cached
                            break
                        except (httpx.HTTPError, ValueError, OSError, subprocess.TimeoutExpired):
                            continue
            record = queries.get(query)
            if record:
                path = media_dir/record['file']
                if record['kind'] != 'image' or reserve_image(path):
                    shot['media'] = {**record, 'path': str(path)}
                    used_urls.add(record.get('url'))
                    if record['kind']=='image':used_urls.add('source:'+str(record.get('source')))
                # Every image is assigned once; the next shot may search for another candidate.
                queries.pop(query,None)
            if not shot.get('media'):
                shot['kind'] = 'graphic'
                warnings.append(f"{shot['id']}: no suitable free media for '{query}'; using {shot['graphic']} motion graphics")
    for shot in shots:
        if shot.get('media',{}).get('kind')=='image':
            background=choose_broll(shot,catalog,used_broll)
            if background:
                shot['background_media']=background
    records = list({(r.get('url',r.get('source')),r.get('query'),r.get('kind')):r for r in records}.values())
    manifest_file.write_text(json.dumps(records, indent=2, ensure_ascii=False), encoding='utf-8')
    (media_dir/'search-report.json').write_text(json.dumps({'warnings':warnings, 'queries':list(queries)}, indent=2, ensure_ascii=False), encoding='utf-8')
    return shots
