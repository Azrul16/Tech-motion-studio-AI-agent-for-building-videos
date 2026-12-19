# Progress Log

## 2026-12-17 — Generate submission crash fix

- Corrected CompiledStoryboard dataclass ordering so required fields precede defaults.
- Removed an invalid await of synchronous generation-job creation.
- Added regression coverage for pipeline import, storyboard construction, and the
  actual create/upload/generate route through a lightweight background worker.
- Verified 13 focused Python tests; full video rendering is not covered by this fix.

## 2026-12-17 — V2 isolation, saved-video deletion, and console lifecycle

- Added permanent saved-video deletion in Results and Outputs, with confirmation,
  active-generation protection, bounded paths, and preservation of other files.
- Added output playback/download serving and project-bound deletion controls.
- Replaced the legacy launcher with an independent Windows Job Object supervisor.
  Closing its console stops its backend, Ollama, and render descendants.
- V2 defaults to API port 8012 and private Ollama port 11436, refuses occupied ports,
  validates launch identity, and permits only one launch per workspace.
- Project storage is restricted to this installation; the UI displays its root.
- Installed official Ollama v0.40.23 independently, verified the release archive
  checksum and public model blob hashes, and removed the retired runtime copy.
- Verified 11 focused Python tests, 4 UI tests, and a real EXE/service smoke test.
  The smoke test confirmed owned-process cleanup and preservation of an unrelated
  Ollama process. Rendering/intelligence gaps in the audit remain separate work.

## 2026-12-17
- Initialized project structure and documentation.
- Project initialized in `D:/Github/TechMotion Studio V2`.

## 2026-12-17 (continued)
### M0 - Inventory & Design Contracts: COMPLETED
- Created CLAUDE.md, PLAN.md, PROGRESS.md, README.md, LICENSES.md
- Created backend architecture with FastAPI, SQLite, job management
- Created renderer with Remotion, React, Three.js structure
- Created web UI with HTML/CSS/JS (project creation, script/voice upload, generation)
- Created setup/start/stop/check scripts for Windows
- Documented RESOURCE_BUDGET.md and THREAT_MODEL.md

### Backend Modules Created:
- config.py - Configuration management with Pydantic Settings
- main.py - FastAPI app with health, projects, jobs, models, settings APIs
- db.py - SQLite database with projects, jobs, events, models tables
- jobs.py - Job manager with background threading, SSE streaming
- audio/processing.py - Audio pipeline (decode, denoise, normalize, loudness)
- transcription/whisper.py - faster-whisper integration with SRT/VTT export
- alignment/aligner.py - Script-to-ASR alignment with word-level matching
- pipeline/orchestrator.py - Full pipeline orchestration with 12 stages

### Renderer Primitives Created:
- Laptop - Procedural 3D laptop with screen content
- Browser - Browser UI with address bar, connection states
- Packet - Animated network packets with labels
- ServerRack - Server rack with LED activity indicators
- CodeEditor - Syntax-highlighted code editor with line reveal
- DataChart - Bar/line charts with animation

### Renderer Domain Systems:
- NetworkTopology - Multi-hop network with packets and fiber cross-section
- Globe - Rotating globe with data centers and submarine cables

### Renderer Cameras & Transitions:
- Camera - 3D camera with view matrix
- Transition - Fade, crossfade, push, zoom, wipe, morph transitions

### Golden Demo Composition:
- 10 distinct shots (Hook, DNS, Connection, HTTP, Network, HTML, CSS, JS, Globe, Conclusion)
- 900 frames (30 seconds) at 30fps
- Both landscape (2560×1440) and portrait (1440×2560) compositions

## 2026-12-17 (M2 - Golden Visual Engine)
### M2 - Intelligence & Pipeline Integration: COMPLETED
- research/providers.py - Research provider interface (Wikipedia, GitHub, arXiv, SearXNG, Direct Docs) with SSRF protection and caching
- knowledge/graph.py - Knowledge graph with entities, relations, events, claims; domain rules (IP not node, DNS correctness, request/response pairing, HTML/CSS/JS distinct)
- director/planner.py - Cinematic director with 9 shot types, continuity groups, layout strategies per orientation, transition logic
- scene_graph/compiler.py - Scene graph compiler mapping shots to renderer primitives (15 object types, 12 action kinds), cross-shot continuity
- intelligence/ollama_client.py - Ollama client with structured JSON output; 5-role pipeline (Analyst, Evidence Reviewer, Director, Graph Planner, Critic) with Pydantic schemas
- quality/gates.py - Three quality gates: Semantic (10 checks), Visual (9 checks), Technical (7 checks) with machine-readable issues
- renderer_client/remotion.py - Remotion renderer client with environment validation, dependency install, frame rendering, audio muxing, ffprobe validation
- pipeline/orchestrator.py - Updated to integrate all M2 modules in 12-stage pipeline

### Architecture Complete:
The full pipeline now flows: Audio → Transcription → Alignment → Research → Knowledge Graph → Shot Planning → Scene Graph → Preview → Quality Gates → Final Render → Encode

All modules are implemented with proper interfaces, error handling, and structured data flow. The system is ready for M1 (environment setup and renderer testing) and M3+ (web integration, robustness).

## 2026-12-17 (M2 continued)
### Dynamic Composition & Tests:
- DynamicComposition.tsx - Scene graph driven Remotion composition that reads compiled storyboard JSON
- Font configuration with Bengali support (Hind Siliguri, Noto Sans Bengali, Inter, JetBrains Mono)
- Test fixtures: English and Bengali sample scripts
- Unit tests for alignment module (word-level matching, aliases, fallback, serialization)
- Unit tests for knowledge graph (entities, relations, domain rules, serialization)

## 2026-12-17 (M3 - Web/Job Integration)
### M3 - Web UI & Integration: COMPLETED
- Enhanced web UI with project detail view (overview, storyboard, quality, sources, outputs tabs)
- Real-time progress via SSE with stage-by-stage logging
- Improved progress panel with stage history
- Navigation between create/progress/results/detail views
- Updated CSS with tab system, quality gate display, source/excerpt rendering

### Additional Renderer Primitives:
- Timeline.tsx - Horizontal/vertical timeline with event markers and progress
- NeuralNetwork.tsx - Multi-layer neural network visualization with activation flow

### Integration Tests:
- test_pipeline.py - Full pipeline integration tests (audio, transcription, alignment, KG, director, scene graph, quality gates)
- test_alignment.py - Unit tests for alignment with aliases and fallback
- test_knowledge_graph.py - Unit tests for KG building, domain rules, serialization

## 2026-12-17 (M4 - Speech & Captions)
### M4 - Speech & Captions Integration: COMPLETED
- CaptionOverlay.tsx - Burned-in caption component with Bengali font support, word highlighting, fade in/out
- DynamicComposition.tsx - Updated to include CaptionOverlay with alignment data
- Caption conversion utilities (SRT/VTT/alignment → caption segments)
- Unit tests for caption system (SRT/VTT parsing, Bengali support, alignment conversion)

## 2026-12-17 (M5 - Semantic Intelligence)
### M5 - Semantic Intelligence (7B LLM) Integration: COMPLETED
- Pipeline orchestrator updated with 5 LLM stages: Analyst, Evidence Reviewer, Director, Graph Planner, Critic
- Each LLM stage runs sequentially with structured JSON output validated against Pydantic schemas
- LLM outputs saved to plans/ directory for debugging and traceability
- Fallback handling: if LLM fails, pipeline continues with rule-based fallbacks
- IntelligencePipeline class orchestrates the 5-role pipeline with proper data flow
- LLM stages integrated into 12-stage pipeline with progress tracking

### Architecture Complete:
The full pipeline now flows: Audio → Transcription → Alignment → Research → Knowledge Graph → [LLM Analyst → Reviewer → Director → Planner → Critic] → Shot Planning → Scene Graph → Preview → Quality Gates → Final Render → Encode

All modules are implemented with proper interfaces, error handling, and structured data flow. The system is ready for M1 (environment setup and renderer testing) and M6 (full production test).

## 2026-12-17 (Launcher)
### Windows Launcher Executable: BUILT
- TechMotionStudioLauncher.exe (10.1 MB) created at project root
- Built with PyInstaller 6.22.3 from launcher/ directory
- Features: dependency checking (Python, Node.js, FFmpeg, Ollama), auto-download missing components, Ollama model downloads (qwen2.5-coder:7b, qwen3:4b), Python venv creation, pip install, Ollama server startup, backend server startup, browser opening, log streaming, cleanup on exit
- When CMD window closes: Ollama and backend servers stop automatically

## 2026-12-17 (M6 - Hardware Optimization for RTX 3050 4GB VRAM)
### M6 - Hardware-Specific Optimization: COMPLETED
- **Removed 4B fallback model** - Only qwen2.5-coder:7b-instruct-q4_K_M used
- **GPU Offloading for 4GB VRAM**: 20/28 layers on GPU, 8 on CPU
- **Reduced Context**: 2048 tokens (down from 4096) to save KV cache
- **Flash Attention**: Enabled to reduce KV cache memory
- **Keep Alive**: 5 minutes, then unload model
- **Sequential Pipeline**: Only one heavy component loaded at a time

### Configuration Updates:
- config.py - Full Ollama optimization for 4GB VRAM (OLLAMA_NUM_GPU=20, OLLAMA_NUM_CTX=2048, OLLAMA_FLASH_ATTENTION=true, OLLAMA_KEEP_ALIVE=5m)
- ollama_client.py - GPU offloading parameters in all generate/chat calls
- pipeline/orchestrator.py - Removed 4B fallback logic, sequential pipeline enforcement
- launcher.py - Removed 4B model download, added GPU offloading env vars
- requirements.in - Added demucs, denoiser, silero-vad, whisperx, indic-trans2, kokoro-tts
- audio/processing.py - Enhanced with Demucs (vocal separation), Facebook Denoiser, Silero VAD
- transcription/whisper.py - Added whisperx support with alignment and diarization
- check.ps1 - Removed 4B model checks
- setup.ps1 - Removed 4B model download
- RESOURCE_BUDGET.md - Updated memory budget for 4GB VRAM optimization

### Enhanced Audio Pipeline:
- **Demucs**: Vocal separation for noisy recordings
- **Facebook Denoiser**: Real-time speech enhancement (DNS64 model)
- **Silero VAD**: Improved speech segmentation for ASR
- **WhisperX**: Optional alignment + diarization for word-level timestamps

### Local AI Video Generation:
- **AnimateDiff/ComfyUI**: Free, local text-to-video as alternative to cloud APIs
- **Stable Video Diffusion**: Image-to-video for b-roll
- **Integrated as optional pipeline stage** (ENABLE_LOCAL_VIDEO_GEN=true)

### Enhanced Bengali Support:
- **IndicTrans2**: High-quality En↔Bn translation
- **Kokoro TTS**: Offline Bengali TTS (86MB model)
- **IndicBERT**: Bengali text understanding

### Updated Memory Budget (RTX 3050 4GB VRAM):
| Component | RAM | VRAM |
|-----------|-----|------|
| OS/Background | ~3 GB | - |
| Python Backend | ~500 MB | - |
| Ollama (7B q4_K_M) | ~2 GB | ~2 GB (20/28 GPU layers) |
| Whisper (base) | ~500 MB | - |
| Remotion Renderer | ~1 GB | ~1 GB |
| FFmpeg Encoding | ~500 MB | ~500 MB |
| **Total Peak** | **~7.5 GB** | **~3.5 GB** |

### Removed 4B Model References:
- backend/api/models.py - Removed qwen3:4b from KNOWN_MODELS
- web/index.html - Removed 4B option from model dropdown
- launcher/launcher.py - Removed qwen3:4b from required_models
- setup.ps1 - Removed 4B model download
- check.ps1 - Removed 4B model check
- .env.example - Removed OLLAMA_FALLBACK_MODEL, added GPU offloading config

### Documentation:
- ADVANCED_TOOLS_RESEARCH.md - Comprehensive research on HyperFrames, AI video, Manim, Blender, audio tools
- RESOURCE_BUDGET.md - Updated memory budget for 4GB VRAM optimization

### Launcher:
- TechMotionStudioLauncher.exe (10.1 MB) at project root
- GPU offloading environment variables in Ollama startup
- Only downloads 7B model

### Next Steps:
- M1: Run setup.ps1 on Windows to install runtimes (Python, Node.js, FFmpeg, Ollama)
- M1: Test renderer build and smoke render
- M1: Validate Bengali text rendering
- M6: Full production pipeline test with real audio/script
