import httpx
from backend.media.library import commons_images


def test_commons_image_fallback_keeps_relevance_and_free_license():
    def info(title,license_name,description):
        return {'title':title,'imageinfo':[{'url':'https://upload.wikimedia.org/example.jpg',
            'descriptionurl':'https://commons.wikimedia.org/wiki/'+title,
            'extmetadata':{'LicenseShortName':{'value':license_name},'ImageDescription':{'value':description},'Artist':{'value':'Example author'}}}]}
    pages={'1':info('File:car infotainment dashboard.jpg','CC BY-SA 4.0','A car infotainment dashboard'),
           '2':info('File:car dashboard.jpg','CC BY-NC 4.0','Car infotainment dashboard'),
           '3':info('File:birds.jpg','CC0','Birds in a forest')}
    with httpx.Client(transport=httpx.MockTransport(lambda _:httpx.Response(200,json={'query':{'pages':pages}}))) as client:
        results=commons_images(client,'car infotainment dashboard')
    assert len(results)==1
    assert results[0]['license']=='cc by-sa 4.0'
    assert results[0]['creator']=='Example author'


def test_logo_search_rejects_fan_art_old_version_wordmarks_and_unrelated_logos():
    pages={}
    for i,title in enumerate(['File:Unofficial fan made Windows logo.svg','File:Windows 8 logo and wordmark.svg',
            'File:Other company logo.svg','File:Windows logo - 2021.svg']):
        pages[str(i)]={'title':title,'imageinfo':[{'thumburl':'https://upload.wikimedia.org/example.png',
            'url':'https://upload.wikimedia.org/example.svg','descriptionurl':'https://commons.wikimedia.org/wiki/'+title,
            'extmetadata':{'LicenseShortName':{'value':'Public domain'},'ImageDescription':{'value':title},'Artist':{'value':'Microsoft'}}}]}
    with httpx.Client(transport=httpx.MockTransport(lambda _:httpx.Response(200,json={'query':{'pages':pages}}))) as client:
        results=commons_images(client,'Windows logo',logos=True)
    assert [r['title'] for r in results]==['File:Windows logo - 2021.svg']
