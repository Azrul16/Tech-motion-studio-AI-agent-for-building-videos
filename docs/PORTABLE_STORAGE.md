# Self-contained project storage

The application resolves its working paths from this folder. Active Python environments use `.runtime/python` with system site packages disabled. Node, FFmpeg, Chromium and the private Ollama executable are local. The server uses its own Ollama port, 11436, and `models/ollama`; it does not use the system Ollama service or a previous project.

| Content | Folder |
|---|---|
| Application Python | `.venv` |
| Music Python and reviewed source | `.tools/ace-venv`, `.tools/ace-step` |
| Executables | `.runtime` |
| Headless Chromium | `.remotion` |
| HyperFrames, GSAP and Three.js packages | `tools/node_modules` |
| Ollama, speech and optional music weights | `models` |
| Projects, uploads, generated media | `projects`, `output` |
| Render scratch files, EXE extraction | `temp` |
| Package/model/browser/GPU caches and app data | `.cache` |
| Isolated child-process user profile | `.runtime/user-home` |
| Audit and generation logs | `logs` |

`project-env.ps1`, the EXE supervisor and backend configuration set local storage paths. External executable overrides for FFmpeg, FFprobe and Chromium are rejected. Missing local tools produce setup errors instead of using global fallback installs. Setup may download free software and media over the internet; it stores them here.

Windows, its system libraries and the installed GPU driver remain operating-system dependencies. OS-managed paging and driver internals are not application render scratch files. The project does not need globally installed Python, Node, FFmpeg, Remotion, HyperFrames or Ollama for normal operation.

`logs/portable-audit.json` records the inspected interpreter, package, tool, model and cache paths. `.removed-components` is an inactive archive of disconnected test components whose deletion was blocked by automatic review. It is not searched for runtime models, fonts or assets.

Close the EXE's console to stop its owned server and child processes. Setup/download commands are separate installation jobs. Restart the EXE after changing installed Python application code.
