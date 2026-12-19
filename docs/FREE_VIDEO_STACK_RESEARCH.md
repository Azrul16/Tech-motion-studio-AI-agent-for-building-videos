# Free local video toolchain: research and revision

Reviewed 2026-12-17 against Windows 10, RTX 3050 4 GB VRAM, and 8 GB RAM.
Implementation update: HyperFrames, GSAP and the Three.js camera/scene adapter,
automatic free-media search, unique-image assignment, voice mastering and local
sound design are now implemented. See [current pipeline](EDITORIAL_PIPELINE.md).
This supersedes the earlier advanced-tools recommendations. A free software license,
a free hosted tier, and freely downloadable model weights are different things.
The target is no required subscription, paid API, credit purchase, or per-render fee.
License notices, attribution, copyleft requirements, and asset-specific terms still apply.

## Selected architecture

The reliable default is a procedural technical-documentary engine. It uses the
uploaded narration and script, local speech models, chronological scene planning,
local browser graphics, and FFmpeg. Diffusion video is optional research, because
the target GPU and system RAM do not meet the normal requirements of the evaluated
video models. Benchmark claims from other GPUs are not performance guarantees here.

```mermaid
flowchart TD
  A[Validate script and voiceover] --> B[FFmpeg decode and loudness normalization]
  B --> C[Silero ONNX VAD and faster-whisper CPU int8]
  C --> D[Monotonic script alignment and timed captions]
  D --> E[Local evidence / optional explicit web research]
  E --> F[Shot plan and versioned scene graph]
  F --> G[Route scenes by content]
  G --> H[Default: Chromium + HTML/SVG]
  G --> I[Default: HyperFrames + GSAP + Three.js]
  G --> J[Optional: Manim mathematical animations]
  G --> K[Optional: Blender specialist 3D inserts]
  H --> L[FFmpeg timeline assembly]
  I --> L
  J --> L
  K --> L
  L --> M[Captions at final resolution + narration mix]
  M --> N[Encode landscape / portrait sequentially]
  N --> O[Actual media validation and human content review]
```

The tools are branches with specific jobs; every scene should not run through every
renderer. TTS, when selected in a future profile, must precede ASR/alignment. Image
enhancement precedes captions so that diagrams and text are not distorted afterward.

## Tool decisions and licenses

| Tool | License evidence | Role and decision |
|---|---|---|
| FFmpeg / FFprobe | LGPL-2.1-or-later; optional build components can make the binary GPL | Required decode, filters, encode, mux, inspect. Record the actual binary build configuration. [Official licensing](https://ffmpeg.org/legal.html). |
| faster-whisper | MIT | Required local ASR. CPU int8 is the baseline; compare base/small on real Bengali recordings. [Repository](https://github.com/SYSTRAN/faster-whisper). |
| Silero VAD | MIT | Speech segmentation using the bundled ONNX path, avoiding mandatory TorchScript. Do not delete silences without a timing map. [Repository](https://github.com/snakers4/silero-vad). |
| PyAV | BSD-3-Clause | Decoder dependency. Pin 18.1.1 with faster-whisper 1.2.1; do not use yanked 18.1.0 or incompatible 19.x. [Upstream compatibility report](https://github.com/SYSTRAN/faster-whisper/issues/1738). |
| Chromium + Puppeteer Core | Chromium has component-specific BSD/other notices; Puppeteer Apache-2.0 | Current production renderer captures locally authored HTML/SVG with network requests blocked. FFmpeg supplies timed camera motion and assembly. [Puppeteer](https://github.com/puppeteer/puppeteer), [Chromium licenses](https://www.chromium.org/developers/how-tos/get-the-code/chromium/). |
| HyperFrames framework/CLI | Apache-2.0 | Active local timeline renderer with GSAP and Three.js; hosted Studio, cloud rendering and AI services are separate. [License](https://github.com/heygen-com/hyperframes/blob/main/LICENSE), [vendor distinction](https://hyperframes.studio/about). |
| Three.js | MIT | Optional browser 3D: server racks, devices, network/globe geometry. Reuse stable scene primitives. [License](https://github.com/mrdoob/three.js/blob/dev/LICENSE). |
| Mermaid | MIT | Optional technical diagrams converted to local SVG; use strict security settings and first-party styling. [License](https://github.com/mermaid-js/mermaid/blob/develop/LICENSE). |
| Manim Community | MIT | Optional CPU-rendered mathematical/process inserts, not the compositor for every shot. LaTeX is another dependency when MathTex is used. [License](https://github.com/ManimCommunity/manim/blob/main/LICENSE). |
| Blender | GPL; exact bundled version and add-ons need their notices | Optional EEVEE/Workbench inserts. Low-poly geometry and sequential renders are the first profile. Blender's program license is distinct from the user's rendered artwork. [Source license](https://github.com/blender/blender/blob/main/COPYING), [output FAQ](https://www.blender.org/support/faq/). |
| Ollama | MIT | Existing local model runtime. Cloud features are not required; unload the model before heavy rendering. [License](https://github.com/ollama/ollama/blob/main/LICENSE). |
| Qwen2.5-Coder-7B-Instruct | Apache-2.0 for this specific checkpoint | Optional bounded JSON analysis. Keep the existing verified model rather than downloading several alternatives. Runtime and model licenses are separate. [Model license](https://huggingface.co/Qwen/Qwen2.5-Coder-7B-Instruct/blob/main/LICENSE). |
| Noto Sans Bengali / Inter | SIL OFL-1.1 | Bundled fonts with their OFL notices. Local fonts prevent network/font-loading surprises. [Bengali license](https://github.com/google/fonts/blob/main/ofl/notosansbengali/OFL.txt), [Inter](https://github.com/google/fonts/tree/main/ofl/inter). |
| PySceneDetect | BSD-3-Clause | Optional segmentation of imported footage, not a replacement for narration alignment. [License](https://github.com/Breakthrough/PySceneDetect/blob/main/LICENSE). |
| OpenTimelineIO | Apache-2.0 | Optional editorial interchange. It stores timeline structure, not video pixels or a complete render engine. [License](https://github.com/AcademySoftwareFoundation/OpenTimelineIO/blob/main/LICENSE.txt). |
| Motion Canvas | MIT | A credible alternative animation framework. Evaluate instead of adding a second mandatory timeline system. [License](https://github.com/motion-canvas/motion-canvas/blob/main/LICENSE). |
| Real-ESRGAN | BSD-3-Clause code | Optional restoration of photographic assets; approve the precise weight artifact separately. Avoid generative upscaling of labels/code. [License](https://github.com/xinntao/Real-ESRGAN/blob/master/LICENSE). |
| RNNoise | BSD-3-Clause code | Optional later denoising. Weight licensing must be resolved for the chosen distribution; default to FFmpeg filters first. [Repository](https://github.com/xiph/rnnoise), [weight clarification issue](https://github.com/xiph/rnnoise/issues/286). |

These are direct-license findings, not a complete legal/SBOM certification of every
transitive binary. Before distributing an installer, preserve the exact versions,
source URLs, licenses, model hashes, and notices. A tool's code license does not
automatically grant rights over example footage, voices, fonts or model weights.
Hardware, electricity, storage and internet access also have costs; zero software
subscription fees do not mean zero operating cost. Codec patent questions are
separate from FFmpeg's source license.

## Exclusions and important corrections

**Remotion:** its proprietary/source-available license has conditional free-use
eligibility. It does not satisfy a promise of unrestricted free use at any company
size. The active pipeline now uses HyperFrames and FFmpeg; old Remotion code is
legacy reference material and is not the selected runtime. Do not represent the
legacy package as universally free. [License](https://github.com/remotion-dev/remotion/blob/main/LICENSE.md).

**F5-TTS:** MIT inference code does not override CC-BY-NC restrictions on standard
pretrained weights. Exclude those weights from the commercial-capable default.
[Official weights](https://huggingface.co/SWivid/F5-TTS).

**Kokoro:** the official package lists supported languages including English and
Hindi, but not Bengali. It is an optional English TTS candidate with Apache-licensed
weights, not a verified Bengali solution. 82M is a parameter count, not an 82 MB
model download. [Official implementation](https://github.com/hexgrad/kokoro).

**Piper:** the current engine is GPL and voices have their own terms. The Bengali
voice card lists CC BY-SA and a CMU license; pin the exact revision and preserve
both notices before enabling it. It is not automatically covered by a repository's
generic license badge. [Engine licensing](https://github.com/OHF-Voice/piper1-gpl/blob/main/docs/LICENSING.md),
[Bengali voice card](https://huggingface.co/rhasspy/piper-voices/blob/main/bn/bn_BD/google/medium/MODEL_CARD).

**IndicF5:** the model card lists MIT and Bengali support, but access is gated and
repository/checkpoint terms need exact review. It remains an optional candidate,
not a silently installed dependency. [Model card](https://huggingface.co/ai4bharat/IndicF5).

**WhisperX:** BSD-2-Clause code offers forced alignment, but alignment and diarization
models have independent licenses, downloads and access requirements. Bengali in
an ASR language list does not establish a suitable Bengali forced-aligner. Keep it
optional until the exact alignment checkpoint is verified. [Repository](https://github.com/m-bain/whisperX).

**ComfyUI:** a free GPL node-graph host does not make every custom node, hosted API,
checkpoint, or workflow asset free. Use only an allowlisted workflow with explicit
model provenance, in a separate local environment. [Repository](https://github.com/Comfy-Org/ComfyUI).

**Wan / FramePack / LTX:** do not enable large diffusion models by a boolean flag
and call that an integration. Wan2.1's reference 1.3B path cites 8.19 GB VRAM;
FramePack's official minimum is 6 GB, above this GPU. Optimized/offloaded variants
require independent RAM, speed, quality and license evaluation. LTX checkpoints
can use custom model licenses. None is required for this machine's default path.
[Wan](https://github.com/Wan-Video/Wan2.1), [FramePack requirements](https://github.com/lllyasviel/FramePack#requirements),
[LTX checkpoint terms](https://static.lightricks.com/legal/LTXV-13b-0.9.7-dev.pdf).

## Published research translated into engineering decisions

| Research | What it contributes | Decision for V2 |
|---|---|---|
| [WhisperX — Bain et al., 2023](https://arxiv.org/abs/2303.00747) | VAD plus phonetic forced alignment for word timing | Use word timestamps and explicit confidence now; evaluate forced alignment per language later. |
| [RNNoise — Valin, 2018](https://arxiv.org/abs/1709.08243) | Efficient hybrid DSP/neural speech enhancement | Prefer lightweight, optional cleaning over always running multiple large audio models. |
| [Qwen2.5-Coder report, 2024](https://arxiv.org/abs/2409.12186) | Local code-oriented model capability | Restrict output to a validated scene schema; do not execute generated Python/JavaScript. |
| [Real-ESRGAN — Wang et al., 2021](https://arxiv.org/abs/2107.10833) | Blind restoration with synthetic degradations | Apply selectively to supplied photographs; render diagrams/text natively. |
| [Wan report, 2025](https://arxiv.org/abs/2503.20314) | Large-scale generative-video models | Future B-roll research profile; published quality does not prove 4 GB feasibility. |
| [FramePack — Zhang and Agrawala, 2025](https://arxiv.org/abs/2504.12626) | Bounded temporal context for long video generation | Useful research direction, but its reference hardware minimum exceeds the target. |

## Precise execution order

1. Validate project-local paths, file size/type and media duration; preserve the source files.
2. Resolve narration: uploaded voice now; an approved TTS profile can generate voice first later.
3. Decode with FFmpeg, optionally clean noisy audio, measure and normalize loudness.
4. Run ONNX VAD and CPU-int8 ASR. Keep original time coordinates; do not silently cut silence.
5. Match script words monotonically to ASR words; group sentence scenes and short caption cues.
6. Import evidence locally. Optional web research requires the user's setting and preserves source passages.
7. Produce entities/events, scene intent, layouts and a shot plan. Optional LLM analysis must be connected to validated data, not treated as evidence of factual truth.
8. Release LLM/GPU resources. Choose a renderer per scene; do not keep all engines/models loaded.
9. Render a low-resolution preview, review semantics/layout, then render requested orientations sequentially.
10. Assemble visual segments, apply final-resolution captions, mix the full narration, encode.
11. Verify actual video/audio streams, dimensions, fps and duration; sample decoded frames.
12. Publish completed files atomically. Human factual/visual review remains explicit, and failed output never becomes a successful job.

## What is implemented versus planned

The default path handles real narration with FFmpeg voice mastering, ONNX VAD,
faster-whisper, monotonic alignment, editorial shot planning, free-media acquisition,
editable HyperFrames/GSAP scenes and Three.js camera dives/exploded views. It adds
captions, ducked music/effects, sequential landscape/portrait export and actual
media validation. Images are assigned once per video. Metadata and credits are
kept outside the picture. The original native still renderer remains explicit fallback.

Mermaid, Manim inserts, Blender inserts, OpenTimelineIO and approved TTS/vision
profiles remain integration work. This is a finite procedural scene library,
not photorealistic generative video or a universal semantic/visual correctness model.
GSAP's no-charge license has restrictions and is not an OSI open-source license:
[current license](https://gsap.com/community/standard-license/).

## Delivery order and acceptance tests

| Priority | Integration | Evidence required |
|---|---|---|
| P0 | Native free pipeline and compatible dependency lock | Full supplied test2 recording exports with correct duration/audio/captions; no mocked media stages. |
| P1 | Correct timeline/schema and media validation | Monotonic timing, no gaps, no fixed demo duration, cancellation, retry, failed-render propagation. |
| P2 | HyperFrames or Motion Canvas adapter comparison | Same three scenes; local/offline render, editable timeline, licenses, RAM/VRAM and measured render time. Select one timeline owner. |
| P3 | Three.js/Mermaid scene library | Genuine diagrams, native resolution, portrait layouts and reproducible frames. |
| P4 | Manim and Blender specialist inserts | Separate CLI adapters, per-shot artifacts and bounded resource usage on the target machine. |
| P5 | Approved voices, footage segmentation and restoration | Exact weights/voice licenses plus real Bengali/English quality evaluation. |
| P6 | Diffusion-video experiments | Hardware feasibility and model rights demonstrated independently; never required for normal generation. |

Run only one generation at a time on this hardware. Use local runtimes/caches and
project-specific ports; never discover or reuse the previous application's data.
