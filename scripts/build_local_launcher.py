"""Build the root launcher using only this project's venv and temp folder."""
import os
from pathlib import Path
import shutil
import subprocess
import sys

root = Path(__file__).resolve().parents[1]
os.environ['TEMP'] = os.environ['TMP'] = str(root / 'temp')
os.environ['PYINSTALLER_CONFIG_DIR'] = str(root / '.cache/pyinstaller')
build_env=os.environ.copy()
system_root=Path(os.environ.get('SystemRoot',r'C:\Windows'))
build_env['PATH']=os.pathsep.join(str(p) for p in (
    root/'.venv/Scripts',root/'.runtime/python',system_root/'System32',system_root))
backup = root / 'logs/localization/original-files/TechMotionStudioLauncher.exe'
current = root / 'TechMotionStudioLauncher.exe'
if current.exists() and not backup.exists():
    shutil.copy2(current, backup)
subprocess.run([
    sys.executable, '-m', 'PyInstaller', '--noconfirm', '--onefile',
    '--name', 'TechMotionStudioLauncher', '--noupx', '--runtime-tmpdir', str(root / 'temp'),
    '--distpath', str(root / 'dist'), '--workpath', str(root / 'build/local-launcher'),
    '--specpath', str(root / 'build'), '--paths', str(root),
    str(root / 'launcher/entry.py'),
], cwd=root, env=build_env, check=True)
shutil.copy2(root / 'dist/TechMotionStudioLauncher.exe', current)
print('Project-local launcher rebuilt')
