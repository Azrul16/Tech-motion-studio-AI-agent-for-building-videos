import hashlib
import subprocess
from backend.config import settings
from backend.director.uniqueness import enforce_unique_media


def test_the_same_broll_cannot_return_as_a_different_encode(tmp_path):
    paths=[]
    for name,crf in [('first',18),('reencoded',30)]:
        path=tmp_path/(name+'.mp4')
        subprocess.run([settings.FFMPEG_PATH,'-v','error','-y','-f','lavfi','-i',
            'testsrc2=size=160x90:rate=10','-t','1.2','-c:v','libx264','-threads','1',
            '-crf',str(crf),str(path)],check=True)
        paths.append(path)
    assert hashlib.sha256(paths[0].read_bytes()).digest()!=hashlib.sha256(paths[1].read_bytes()).digest()
    shots=[{'id':f'shot-{i}','kind':'footage','media':{'kind':'video','path':str(path)}} for i,path in enumerate(paths)]
    report=enforce_unique_media(shots)
    assert report['unique_media']==1
    assert report['duplicates_removed'][0]['duplicate_of']=='shot-0'
    assert shots[1]['kind']=='graphic' and 'media' not in shots[1]
