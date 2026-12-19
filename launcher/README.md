# TechMotion Studio V2 launcher

Open the root TechMotionStudioLauncher.exe. Keep its command window open while using V2. Closing that window stops its backend, Ollama, and render subprocesses through Windows Job Object ownership.

V2 uses http://127.0.0.1:8012 and a private Ollama instance on port 11436. It refuses to connect to existing servers on occupied ports.

Build with project.bat python scripts/build_local_launcher.py, or run launcher/build_launcher.ps1. Builds use this project's venv. Startup never installs global components or imports a previous product's data.

See ../docs/V2_INDEPENDENCE.md and ../docs/LOCAL_SETUP.md.
