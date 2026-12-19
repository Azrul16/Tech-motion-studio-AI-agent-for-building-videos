# Resource Budget

## Hardware Target
- **GPU**: NVIDIA RTX 3050 (4 GB VRAM)
- **System RAM**: 8 GB
- **Storage**: ~30-50 GB free recommended

## Memory Budget (Estimated) - Optimized for 4GB VRAM

| Component | RAM | VRAM | Notes |
|-----------|-----|------|-------|
| OS/Background | ~3 GB | - | Windows 10 baseline |
| Python Backend | ~500 MB | - | FastAPI + workers |
| Ollama (7B q4_K_M) | ~2 GB | ~2 GB | Partial GPU offload (20/28 layers), CPU for rest |
| Whisper (base) | ~500 MB | - | CPU INT8 |
| Remotion Renderer | ~1 GB | ~1 GB | Chromium + Three.js |
| FFmpeg Encoding | ~500 MB | ~500 MB | NVENC or CPU |
| **Total Peak** | **~7.5 GB** | **~3.5 GB** | **Fits within 8 GB RAM / 4 GB VRAM** |

## Mitigation Strategies
1. **Sequential Pipeline Stages**: Only one heavy component loaded at a time
   - ASR → unload → LLM → unload → Render → encode
2. **Model Offload**: Use Ollama's GPU layer offloading (20/28 layers on GPU, 8 on CPU)
3. **Reduced Context**: 2048 tokens (down from 4096) to save KV cache
4. **Flash Attention**: Enabled to reduce KV cache memory
5. **CPU-only Mode**: Whisper on CPU, rendering with reduced quality
6. **Chunked Rendering**: Render in segments for long videos

## Disk Budget (Per Project)

| Artifact | Size Estimate |
|----------|---------------|
| Input audio | 10-100 MB |
| ASR WAV (16kHz mono) | ~20 MB/hour |
| Research cache | 50-500 MB |
| Scene graphs | 1-10 MB |
| Preview frames (720p) | 100-500 MB |
| QHD Frames (raw) | ~2 GB/minute |
| Final MP4s | 200-800 MB each |
| **Total per project** | **~3-5 GB** |

## Processing Time Estimates (RTX 3050 4GB VRAM)

| Stage | 5 min video | 30 min video |
|-------|-------------|--------------|
| ASR (Whisper base CPU + Demucs/Denoiser/VAD) | ~1-2 min | ~5-10 min |
| LLM (7B, sequential, 20 GPU layers) | ~3-5 min | ~15-25 min |
| Remotion Render (QHD) | ~5-10 min | ~30-60 min |
| FFmpeg Encode (NVENC) | ~30 sec | ~3 min |
| **Total** | **~10-20 min** | **~55-100 min** |

> **Note**: Times increased due to CPU offloading and enhanced audio processing. Quality is significantly improved.
