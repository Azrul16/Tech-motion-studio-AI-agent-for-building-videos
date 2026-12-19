"""Configuration for TechMotion Studio V2 backend - Optimized for RTX 3050 4GB VRAM / 8GB RAM."""
from pathlib import Path
import os
from pydantic_settings import BaseSettings
from pydantic import model_validator
from typing import Optional

# Keep model and temporary storage local even when started directly from the venv.
_root = Path(__file__).resolve().parents[1]
for _name, _relative in {
    "HF_HOME": ".cache/huggingface", "HF_HUB_CACHE": ".cache/huggingface/hub",
    "TORCH_HOME": ".cache/torch", "XDG_CACHE_HOME": ".cache/xdg",
    "NUMBA_CACHE_DIR": ".cache/numba", "OLLAMA_MODELS": "models/ollama",
    "UV_CACHE_DIR": ".cache/uv", "CUDA_CACHE_PATH": ".cache/cuda",
    "TORCH_EXTENSIONS_DIR": ".cache/torch-extensions", "TRITON_CACHE_DIR": ".cache/triton",
    "TORCHINDUCTOR_CACHE_DIR": ".cache/torchinductor", "TIKTOKEN_CACHE_DIR": ".cache/tiktoken",
    "APPDATA": ".cache/appdata/roaming", "LOCALAPPDATA": ".cache/appdata/local",
    "USERPROFILE": ".runtime/user-home", "HOME": ".runtime/user-home",
    "TEMP": "temp", "TMP": "temp",
}.items():
    _directory = _root / _relative
    _directory.mkdir(parents=True, exist_ok=True)
    os.environ[_name] = str(_directory)


class Settings(BaseSettings):
    # Paths
    PROJECT_ROOT: Path = Path(__file__).parent.parent
    DATA_DIR: Path = PROJECT_ROOT / "data"
    PROJECTS_DIR: Path = PROJECT_ROOT / "projects"
    OUTPUT_DIR: Path = PROJECT_ROOT / "output"
    TEMP_DIR: Path = PROJECT_ROOT / "temp"
    LOGS_DIR: Path = PROJECT_ROOT / "logs"
    ASSETS_DIR: Path = PROJECT_ROOT / "assets"
    FONTS_DIR: Path = ASSETS_DIR / "fonts"
    MODELS_DIR: Path = PROJECT_ROOT / "models"
    RUNTIME_DIR: Path = PROJECT_ROOT / ".runtime"
    CACHE_DIR: Path = PROJECT_ROOT / ".cache"

    # Server
    HOST: str = "127.0.0.1"
    PORT: int = 8012

    # Ollama - Optimized for RTX 3050 4GB VRAM / 8GB RAM
    # Only qwen2.5-coder:7b-instruct-q4_K_M - NO 4B fallback
    OLLAMA_HOST: str = "127.0.0.1"
    OLLAMA_PORT: int = 11436
    OLLAMA_MODEL: str = "qwen2.5-coder:7b-instruct-q4_K_M"

    # GPU Offloading for 4GB VRAM (Q4_K_M needs ~5.8GB, so partial CPU offload required)
    # Total layers: 28 for Qwen2.5 7B. Offload ~20 to GPU, 8 to CPU.
    OLLAMA_NUM_GPU: int = 20  # Layers on GPU (adjust based on available VRAM)
    OLLAMA_NUM_THREAD: int = 4  # CPU threads for offloaded layers
    OLLAMA_NUM_CTX: int = 2048  # Reduced context to save VRAM (was 4096)
    OLLAMA_NUM_BATCH: int = 256  # Batch size for prompt processing
    OLLAMA_NUM_KEEP: int = 0  # Keep context window minimal
    OLLAMA_FLASH_ATTENTION: bool = True  # Use Flash Attention to save KV cache memory

    # Model parameters
    OLLAMA_TEMPERATURE: float = 0.3
    OLLAMA_TOP_P: float = 0.9
    OLLAMA_REPEAT_PENALTY: float = 1.1

    # Memory management
    OLLAMA_MAX_LOADED_MODELS: int = 1
    OLLAMA_NUM_PARALLEL: int = 1
    OLLAMA_KEEP_ALIVE: str = "5m"  # Unload after 5 minutes of inactivity

    # Whisper - CPU optimized
    WHISPER_MODEL: str = "base"
    WHISPER_DEVICE: str = "cpu"
    WHISPER_COMPUTE_TYPE: str = "int8"

    # FFmpeg
    FFMPEG_PATH: str = str(_root / ".runtime/ffmpeg/bin/ffmpeg.exe")
    FFPROBE_PATH: str = str(_root / ".runtime/ffmpeg/bin/ffprobe.exe")

    # Renderer
    RENDERER_PATH: Path = PROJECT_ROOT / "renderer"
    CHROMIUM_PATH: Optional[str] = next(
        (str(p) for p in (_root / ".remotion").rglob("chrome-headless-shell.exe")), None
    )

    # GPU Encoding (NVENC on RTX 3050)
    NVENC_AVAILABLE: bool = False  # Will be detected at runtime

    # Limits
    MAX_AUDIO_DURATION_SEC: int = 3600
    MAX_FILE_SIZE_MB: int = 500

    # Pipeline optimization for low-resource systems
    PIPELINE_SEQUENTIAL: bool = True  # Run stages sequentially to save memory
    ENABLE_AI_VIDEO: bool = False  # Disable cloud AI video (local only)
    ENABLE_HYPERFRAMES: bool = True  # Default local animated renderer
    ENABLE_LOCAL_VIDEO_GEN: bool = False  # Requires an independently validated model profile

    class Config:
        env_file = _root / ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"

    @model_validator(mode="after")
    def isolate_v2_storage(self):
        if self.PROJECT_ROOT.resolve() != _root:
            raise ValueError("V2 PROJECT_ROOT must be this installation folder")
        host=self.OLLAMA_HOST.removeprefix('http://')
        if host in ('127.0.0.1:11436','localhost:11436'):
            host=host.rsplit(':',1)[0]
        self.OLLAMA_HOST=host
        if self.OLLAMA_HOST not in ('127.0.0.1','localhost') or self.OLLAMA_PORT != 11436:
            raise ValueError('V2 must use its own local Ollama endpoint on port 11436')
        for name in ("DATA_DIR", "PROJECTS_DIR", "OUTPUT_DIR", "TEMP_DIR", "LOGS_DIR",
                     "ASSETS_DIR", "FONTS_DIR", "MODELS_DIR", "RUNTIME_DIR", "CACHE_DIR", "RENDERER_PATH"):
            if not getattr(self, name).resolve().is_relative_to(_root):
                raise ValueError(f"V2 {name} must stay inside this installation folder")
        for name in ('FFMPEG_PATH','FFPROBE_PATH','CHROMIUM_PATH'):
            value=getattr(self,name)
            if name != 'CHROMIUM_PATH' and not value:
                raise ValueError(f'V2 {name} cannot fall back to a global executable')
            if value and not Path(value).resolve().is_relative_to(_root):
                raise ValueError(f'V2 {name} must use a file inside this installation folder')
        return self


settings = Settings()

# Ensure directories exist
for dir_path in [
    settings.DATA_DIR,
    settings.PROJECTS_DIR,
    settings.OUTPUT_DIR,
    settings.TEMP_DIR,
    settings.LOGS_DIR,
    settings.FONTS_DIR,
    settings.MODELS_DIR,
    settings.RUNTIME_DIR,
    settings.CACHE_DIR,
]:
    dir_path.mkdir(parents=True, exist_ok=True)
