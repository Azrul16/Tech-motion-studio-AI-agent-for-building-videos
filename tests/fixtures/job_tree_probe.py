"""Process tree used only by the Windows launcher ownership regression test."""
import json
import os
from pathlib import Path
import subprocess
import sys
import time

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root))
mode, state = sys.argv[1], Path(sys.argv[2])
if mode == 'owner':
    from launcher.windows_job import WindowsJob
    job = WindowsJob()
    job.spawn([sys.executable, __file__, 'child', str(state)], cwd=root, env=os.environ.copy())
elif mode == 'child':
    descendant = subprocess.Popen([sys.executable, __file__, 'grandchild', str(state)])
    state.write_text(json.dumps({'child': os.getpid(), 'grandchild': descendant.pid}))
while True:
    time.sleep(1)
