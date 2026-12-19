"""Finish the in-progress local installation and verify real audio automatically."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time
import psutil

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from launcher.service import local_environment


def main():
    env=local_environment(ROOT)
    state=ROOT/'logs/ace-setup-state.json'
    deadline=time.monotonic()+24*3600
    def status(stage,**extra):
        state.write_text(json.dumps({'stage':stage,**extra},indent=2),encoding='utf-8')
        print(stage,flush=True)
    status('waiting_for_existing_downloads')
    while time.monotonic()<deadline:
        active=False
        for process in psutil.process_iter(['pid','exe','cmdline']):
            if process.pid==os.getpid():continue
            try:
                executable=process.info['exe'] or ''
                command=' '.join(process.info['cmdline'] or [])
                owned=Path(executable).resolve().is_relative_to(ROOT) if executable else False
                if owned and ('download_ace_models.py' in command or ('uv.exe' in executable and ' sync ' in ' '+command+' ')):
                    active=True
            except (psutil.Error,OSError):pass
        if not active:break
        time.sleep(15)
    else:raise TimeoutError('ACE-Step downloads exceeded the 24-hour installation window')
    python=ROOT/'.tools/ace-venv/Scripts/python.exe'
    if not (python.parent.parent/'Lib/site-packages/torch/__init__.py').is_file():
        raise RuntimeError('Music dependency download did not finish; inspect ace-install-local.log')
    model=ROOT/'models/ace-step/model-source.json'
    if not model.exists() or json.loads(model.read_text()).get('status')=='downloading':
        raise RuntimeError('Music weights are incomplete; inspect ace-model-ranged-download.log')
    status('installing_windows_quantizer')
    subprocess.run([str(python.parent/'uv.exe'),'pip','install','--python',str(python),
        '--no-deps','torchao==0.11.0'],cwd=ROOT,env=env,check=True,timeout=600)
    status('waiting_for_video_engine_idle')
    from backend.db import get_db
    while time.monotonic()<deadline:
        with get_db() as connection:
            active=connection.execute("SELECT COUNT(*) FROM jobs WHERE status IN ('pending','running','cancelling')").fetchone()[0]
        if not active:break
        time.sleep(15)
    if active:raise TimeoutError('No idle generation window became available')
    status('testing_real_instrumental_generation')
    subprocess.run([str(ROOT/'.venv/Scripts/python.exe'),str(ROOT/'scripts/test_ace_music.py')],
        cwd=ROOT,env=env,check=True,timeout=3700)
    status('verified',sample=str(ROOT/'output/ace-music-test/ace-music.wav'))


if __name__=='__main__':
    try:main()
    except Exception as error:
        (ROOT/'logs/ace-setup-state.json').write_text(json.dumps({'stage':'failed','error':str(error)}),encoding='utf-8')
        raise
