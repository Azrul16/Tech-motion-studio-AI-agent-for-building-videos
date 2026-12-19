"""Settings management endpoints"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
import json

from ..config import settings

router = APIRouter()


class SettingsResponse(BaseModel):
    host: str
    port: int
    ollama_host: str
    ollama_port: int
    ollama_model: str
    whisper_model: str
    whisper_device: str
    whisper_compute_type: str
    ffmpeg_path: Optional[str]
    ffprobe_path: Optional[str]
    chromium_path: Optional[str]
    nvenc_available: bool
    max_audio_duration_sec: int
    max_file_size_mb: int


class SettingsUpdate(BaseModel):
    ollama_host: Optional[str] = None
    ollama_port: Optional[int] = None
    ollama_model: Optional[str] = None
    whisper_model: Optional[str] = None
    whisper_device: Optional[str] = None
    whisper_compute_type: Optional[str] = None
    ffmpeg_path: Optional[str] = None
    ffprobe_path: Optional[str] = None
    chromium_path: Optional[str] = None


@router.get("/settings", response_model=SettingsResponse)
async def get_settings():
    return SettingsResponse(
        host=settings.HOST,
        port=settings.PORT,
        ollama_host=settings.OLLAMA_HOST,
        ollama_port=settings.OLLAMA_PORT,
        ollama_model=settings.OLLAMA_MODEL,
        whisper_model=settings.WHISPER_MODEL,
        whisper_device=settings.WHISPER_DEVICE,
        whisper_compute_type=settings.WHISPER_COMPUTE_TYPE,
        ffmpeg_path=settings.FFMPEG_PATH,
        ffprobe_path=settings.FFPROBE_PATH,
        chromium_path=settings.CHROMIUM_PATH,
        nvenc_available=settings.NVENC_AVAILABLE,
        max_audio_duration_sec=settings.MAX_AUDIO_DURATION_SEC,
        max_file_size_mb=settings.MAX_FILE_SIZE_MB,
    )


@router.put("/settings", response_model=SettingsResponse)
async def update_settings(update: SettingsUpdate):
    # Update config object (in memory only; persist to .env if needed)
    update_data = update.model_dump(exclude_unset=True)

    for key, value in update_data.items():
        if hasattr(settings, key.upper()):
            setattr(settings, key.upper(), value)

    return await get_settings()
