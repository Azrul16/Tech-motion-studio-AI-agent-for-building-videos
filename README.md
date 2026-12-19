# TechMotion Studio V2

An independent local application for creating narrated technology explainers.
V2 owns its source, database, projects, models, runtimes, and caches in this folder.
It does not import a previous application's projects or attach to its running server.

Open `TechMotionStudioLauncher.exe` or `start.bat`. The V2 interface is at
`http://127.0.0.1:8012`; its private Ollama service uses port `11436`.
Keep the command window open while working. Closing it stops the services and
rendering subprocesses owned by that launch. Other applications remain running.

Saved video cards include **Delete permanently**. Confirmation removes that video
from disk without using the Recycle Bin. Other project files are preserved.

See [local setup](docs/LOCAL_SETUP.md) and [V2 independence and launcher behavior](docs/V2_INDEPENDENCE.md).
See CLAUDE.md for hardware constraints and the project audit for known rendering gaps.

The default renderer uses local HyperFrames, seekable GSAP motion and Three.js
camera dives, with downloaded or uploaded B-roll/images, faster-whisper
transcription and ONNX voice activity detection. PyAV is pinned
to 18.1.1 to fix the `metadata_errors` decoder failure. Remotion is not required
by this rendering path or installed by setup. Every generation gets a script-based
editorial plan. Each image can be assigned only once in a video, including
duplicates uploaded under different filenames. Missing free media is reported;
the renderer uses a relevant graphic rather than unrelated filler.

The supplied `test2.txt` and `test2.aac` are copied into ignored `test-data/`.
The current audio review exports are in `output/studio-audio-preview/`.
Listening and visual review remain manual.

Voice enhancement, script-conditioned ACE-Step instrumental music, speech ducking and transition
effects are enabled by default and can be disabled. Add your own music through
the background-media input. Credits are separate files, not on-screen metadata.
HyperFrames checks layout/runtime/motion before rendering; exports are validated
with ffprobe and published atomically.

See [the current editorial pipeline](docs/EDITORIAL_PIPELINE.md) and
[free tools research](docs/FREE_VIDEO_STACK_RESEARCH.md). Manim, Blender and
photorealistic diffusion video remain future integrations.

Scene planning now uses narration-grounded objects, dates, topic artwork and local
AI creative direction rather than cycling through generic diagrams. See
[creative direction and its current limits](docs/CREATIVE_DIRECTION.md).
The [production blueprint workflow](docs/PRODUCTION_BLUEPRINT.md) resolves assets
before music/rendering and reserves media and motion recipes once per video.
# Optional original instrumental music

New generations include local neural voice isolation for traffic/background noise,
voice mastering, separate scene effects and music that rises during pauses. The
voice-isolation and voice-polish controls can be switched independently. See
[audio processing and its limits](docs/AUDIO_PIPELINE.md).

ACE-Step 1.5 can generate local background music in its own environment. Run
`powershell -ExecutionPolicy Bypass -File .\setup-ace.ps1`; this downloads the
reviewed source and required models to this folder and runs a real generation
test. ACE-Step is selected by default after validation succeeds. Uploaded
music is used when explicitly selected. Sound effects use the supplied local library.

See [research, hardware limits and pipeline order](docs/ACE_STEP_RESEARCH.md).


# Tech-motion-studio-AI-agent-for-building-videos
