# Current project review

Reviewed 18 December 2026. This document describes the current English-only product. Older inspection notes are disconnected in `.removed-components/docs`.

## Runtime and storage

The current interpreter, core packages, FFmpeg, FFprobe, Chromium, Node, HyperFrames and private Ollama model were inspected under this project root. `logs/portable-audit.json` records their paths and found no external core package paths. Both virtual environments use the project-local Python distribution with system site packages disabled. The old environment tied to a shared Python installation is archived and unused.

The supervisor and backend explicitly assign model, package, app-data, temporary and GPU cache paths inside the project. FFmpeg/Chromium overrides outside the root are rejected; the legacy global browser fallback was removed. Windows and the GPU driver remain system requirements. See [storage layout](PORTABLE_STORAGE.md).

The rebuilt console EXE owns its services using a Windows Job Object. Closing the console kills its owned processes. The stop script checks the workspace, PID, executable path and process creation time. It does not stop an unrelated service. Installation/download jobs are separate from the running video server.

## Video production

Default generation uses editable HyperFrames HTML compositions, GSAP motion and deterministic Three.js cameras. Each narration clause is subdivided into shots capped at 4.5 seconds. Media selection uses uploaded assets, supplied descriptive B-roll and optional free-license Openverse/Wikimedia media. Image content and perceptual fingerprints prevent the same image being reused within one video. Missing relevant media is reported rather than filled with unrelated stock.

The graphic planner assigns structural patterns, layouts, reveals and camera paths and audits their combinations. This reduces repetition; it does not prove that every automatically authored film meets a professional editor's semantic or aesthetic judgment. Docker-specific diagrams now distinguish image packaging, container services and guest-OS/shared-kernel concepts.

Style reference images and motion samples guide design and are not inserted as factual B-roll. Metadata, source credits and debug labels remain in sidecar files. No top metadata badges or timeline overlays are added to the video. The asset catalog excludes resource forks, hidden files, symlinks and paths escaping the asset root.

Before export the pipeline runs HyperFrames checks, renders in a bounded worker, adds audio and subtitles, validates actual streams, frame rate, dimensions and duration, then atomically publishes the MP4. Failed rendering is not silently replaced by the old still renderer. Semantic and visual checks continue to require human review. Existing old exports are not retroactively upgraded merely by changing the renderer.

## Voice, captions, music and effects

The original narration is preserved. A separate master uses gentle filtering, noise reduction, EQ, de-essing, compression and two-pass loudness normalization. English ASR was checked again against the real supplied recording using the local cached model; the sample correctly retained the opening and the name ChatGPT. Cached speech-model startup now avoids an unnecessary network lookup.

Captions use short stable phrases with the current word highlighted at recorded word timestamps. Script spelling correction preserves matching ASR timing and reports ambiguous or missing spans instead of asserting perfect alignment.

ACE-Step 1.5 is an optional local instrumental-music provider in a separate environment. The official code and weights use MIT licensing. This laptop's 4 GB GPU profile uses the smaller turbo DiT, INT8, CPU offload, one sample and no music-planning language model. Supplied effects remain separate, timed cues; narration remains the user's recording. Uploaded music takes precedence. A generated score is ducked under speech and faded at its ends.

The integration rejects ACE-Step until actual generation validation succeeds. At this review the large dependencies and model downloads were still incomplete, so no ACE-Step quality or speed benchmark is claimed. Built-in original procedural music remains available. The setup continuation automatically attempts the real generation test after downloads finish and the video engine is idle. See [research and primary sources](ACE_STEP_RESEARCH.md).

## Verification and limits

Recent focused verification: 42 Python checks for editorial planning, captions, alignment, media assets and permanent-video deletion; four UI deletion checks; and seven audio/music checks including actual FFmpeg mixing, voice mastering and moving subtitle highlights. These include overlapping music unit checks and should not be added as a unique total.

The integration check successfully rendered both orientations through HyperFrames and verified decoded frames differ. Visual inspection exposed an over-aggressive network fly-through; its framing was corrected and the check rerun. Results are recorded separately in `logs/english-hyperframes-integration.log`. Two additional checks reject external executable overrides and verify child storage isolation. The current API health response identifies this exact folder. Music readiness is exposed separately so an incomplete installation cannot masquerade as a working generator.

No claim is made of fully autonomous factual verification, unlimited photorealistic AI footage, guaranteed perfect word alignment, or ACE-Step Foley quality. Review generated scenes, source licenses, voice processing and captions before publication.
