# Project-local installation

The active installation lives entirely under `D:/Github/TechMotion Studio V2`.

| Component | Location |
|---|---|
| Standalone Python 3.12 | `.runtime/python/` |
| Python packages and PyInstaller | `.venv/` |
| Node.js and npm | `.runtime/node/` |
| FFmpeg/FFprobe | `.runtime/ffmpeg/bin/` |
| Ollama | `.runtime/ollama/` |
| Renderer dependencies and Remotion CLI | `renderer/node_modules/` |
| HyperFrames SDK/CLI and create-video | `tools/node_modules/` |
| Headless Chromium | `.remotion/` |
| Ollama and Whisper models | `models/ollama/`, `models/whisper/` |
| Package/model caches | `.cache/` |
| Temporary files | `temp/` |

Use `start.bat` or the rebuilt root launcher to run the app at `http://127.0.0.1:8012`.
Keep the command window open; closing it stops the services owned by that launch.
The private Ollama port is 11436. V2 refuses to attach to occupied ports.
Use `setup.bat` to reinstall from the Python and npm lock files. Use `check.bat` to verify package/runtime/cache paths and API health.

For maintenance, run commands through the project wrapper:

```bat
project.bat python -m pip list
project.bat python -m pip install -r requirements.lock.txt
project.bat npm --prefix renderer run dev
project.bat npm --prefix tools exec -- hyperframes --help
project.bat python scripts/build_local_launcher.py
```

In PowerShell, dot-source `project-env.ps1` before running local tools directly. The batch wrappers invoke Windows PowerShell with a process-local execution-policy bypass; no permanent policy or user PATH changes were made. The venv also has its own pip cache configuration. The backend sets local model/temp destinations when launched directly.

## Cleanup performed

- Removed global npm packages: `@remotion/cli`, `remotion`, `create-video`, `hyperframes`, and `@hyperframes/sdk` (413 packages including their dependencies).
- Removed the pip-installed global PyInstaller stack: `pyinstaller`, `pyinstaller-hooks-contrib`, `altgraph`, and `pefile`.
- Preserved Anaconda, its conda-owned dependencies, system Node.js, and system FFmpeg as requested. The project uses its own runtime copies.
- Relocated 95,307,239 bytes of wheel-cache entries created during this migration from the C: pip cache to `.cache/pip`.
- Preserved pre-existing shared Hugging Face caches, credentials, unrelated datasets/models, and other projects.
- The initial Ollama runtime copy has now been replaced with an independently downloaded, checksum-verified official release. Qwen model blobs were independently verified against the public registry. Existing Whisper base assets are stored locally; no previous application's source or project data is imported.

No claim is made that every file on C: with a matching library name belongs to this project. Shared tools and older shared caches remain deliberately.

## Verification and limits

The standalone runtime and checked Python packages resolve within this folder. All configured package/model/temp paths resolve here. Python dependency checks pass locally and in the preserved Anaconda environment. The API health endpoint responds from the local environment, and root PowerShell scripts parse on Windows PowerShell 5.1. Headless Chromium was downloaded into the project.

The renderer's typecheck exposes existing application-source errors (including duplicate identifiers, invalid JSX attributes, and incorrect composition registration). This migration installs its dependencies but does not repair the entire rendering application. Demucs, Denoiser, and WhisperX were not installed globally and remain optional/uninstalled; the installed audio profile uses CPU PyTorch, TorchAudio, TorchCodec, and Silero VAD.

Exact inventories, original configuration backups, install logs, and the environment verification report are in `logs/localization/`. The rebuilt launcher extracts its temporary files under this project's absolute `temp` path; rebuild it after relocating the project folder.

The inactive original venv is retained at `.venv-before-localization/` on D: as a rollback copy. Automatic command review blocked its recursive deletion; it is not used by the app.
