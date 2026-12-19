# ACE-Step 1.5 integration research

Reviewed 18 December 2026 against the official repository, model card, inference documentation and paper. This is a local implementation: no hosted generation, subscription, API key or additional voice model.

## Findings and choice

ACE-Step is a music foundation model, suitable for an original instrumental underscore. Its paper describes text-to-music, editing, covers and vocal-to-background-music conversion. These capabilities do not establish reliable, frame-accurate Foley generation. This project therefore uses ACE-Step for music, the supplied WAV library for effects, and the actual uploaded recording for narration.

The official code and model weights are MIT licensed. Retain the notices with redistribution. The license does not guarantee that every possible generated melody, uploaded reference, trademark or third-party recording is free of others' rights. We do not prompt artist imitation or use commercial music as a reference.

The advertised A100/RTX 3090 generation times are research measurements on those devices. They are not performance promises for this laptop.

## This computer

Observed: RTX 3050 Laptop GPU, 4,096 MiB VRAM, approximately 7.7 GiB usable system RAM. Only about 0.8 GiB RAM was available during initial inspection. The upstream 4 GB profile calls for the 2B DiT, INT8 weights, CPU and DiT offload, batch one, and no language model. XL models are excluded. The advertised VRAM requirement is not a system-RAM requirement; model loading and CPU offload can still pressure RAM.

Windows upstream pins Torch 2.7.1+cu128 but its lock also includes newer torchao. Quantization compatibility must be checked before loading weights. The project installer applies the Torch 2.7-era torchao 0.11.0 compatibility package only in the isolated music environment. A real smoke test is required before the API allows ACE-Step generation. Do not disable quantization silently to make this GPU load an oversized model.

## Pipeline order

1. Import and validate script, real narration and optional licensed media.
2. Clean and master the voice; transcribe and align word timestamps.
3. Generate a short instrumental bed in a separate ACE-Step process, then exit to release model memory.
4. Plan script-related shots and media; render deterministic HyperFrames/GSAP/Three.js camera and graphics animation.
5. Place supplied effects at scene cues, mix the instrumental below speech with sidechain ducking, and fade the track ends. Uploaded music takes priority over generation.
6. Burn colorful timed subtitles, encode each requested aspect ratio, and validate the resulting media.

The low-memory profile generates a full-length evolving soundtrack. Longer scores use newly generated sections of at most 60 seconds, in the same musical key and tempo, joined with two-second crossfades. There is no repeated 30-second bed. Each generation job gets its own script-derived music brief and seed; both video orientations share that film's soundtrack. Narration remains the original English recording.

## Reproducibility and isolation

Reviewed source commit: `2e59c9d00d62c86ddb3d3b779203a20663f001f7`.

- Source: `.tools/ace-step`; environment: `.tools/ace-venv`.
- Models: `models/ace-step`; download revision and license recorded in `model-source.json`.
- Downloads include only turbo DiT, VAE and Qwen embedding encoder. The music-planning LM is not downloaded.
- Cache/temp: project `.cache` and `temp`; `UV_CACHE_DIR` explicitly set for Windows.
- API rejects ACE-Step until the smoke test creates a matching validation record. It never substitutes procedural music while claiming ACE-Step succeeded.
- Generated-track provenance includes prompt, seed, duration, model revision and generation profile.
- Windows uses a verified memory-mapped INT8 checkpoint cache, built once, so normal jobs avoid reconstructing the full floating-point DiT. The text encoder runs on CPU and is released before GPU diffusion. A worker-local Torch 2.7 shallow-copy compatibility fix preserves quantized Parameters during device moves.
- Worker follows the render process cancellation path and the EXE's console-owned process tree.

Run `powershell -ExecutionPolicy Bypass -File .\setup-ace.ps1` for installation, models and real generation validation. Re-run `project.bat python scripts/test_ace_music.py` to benchmark again. Uploaded tracks and music-free exports remain available independently. The old sustained-tone generator has been removed; music failures are reported instead of replaced by a drone.

## Primary sources

- [Official source and MIT license](https://github.com/ACE-Music/ACE-Step-1.5/blob/main/LICENSE)
- [Official model card and weight license](https://huggingface.co/ACE-Music/Ace-Step1.5)
- [Research paper, arXiv 2602.00744](https://arxiv.org/abs/2602.00744)
- [GPU compatibility and low-memory profiles](https://github.com/ACE-Music/ACE-Step-1.5/blob/main/docs/en/GPU_COMPATIBILITY.md)
- [Official installation instructions](https://github.com/ACE-Music/ACE-Step-1.5/blob/main/docs/en/INSTALL.md)
- [Python inference parameters and results](https://github.com/ACE-Music/ACE-Step-1.5/blob/main/docs/en/INFERENCE.md)
- [REST API: asynchronous submit, poll and audio retrieval](https://github.com/ACE-Music/ACE-Step-1.5/blob/main/docs/en/API.md)
- [Official Windows launcher compatibility handling](https://github.com/ACE-Music/ACE-Step-1.5/blob/main/start_gradio_ui.bat)

The Python worker was chosen over an always-running REST service so the small GPU does not keep music weights resident while rendering video. Community reports of memory growth and Windows quantizer incompatibilities motivated process isolation, but are not treated as universal measured behavior on this machine.

The independent [acestep.cpp implementation](https://github.com/ServeurpersoCom/acestep.cpp)
was also reviewed. It supports GGML quantized models and several GPU backends,
with lower framework overhead as a potential advantage. Its README lists
separate encoder, DiT and VAE weights, so it does not eliminate model downloads.
It was not added as a second unvalidated engine or substituted silently for the
official inference implementation. Benchmarking it on this laptop remains a
possible later optimization.
