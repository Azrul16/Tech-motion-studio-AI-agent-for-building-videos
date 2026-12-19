"""Model management endpoints"""
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List
import json
import subprocess
import requests
from pathlib import Path

from ..config import settings
from ..db import execute_query, fetch_one, fetch_all

router = APIRouter()


class ModelInfo(BaseModel):
    id: str
    name: str
    type: str  # "llm", "whisper", "other"
    size_bytes: Optional[int] = None
    status: str  # "not_downloaded", "downloading", "downloaded", "error"
    path: Optional[str] = None
    downloaded_at: Optional[str] = None


class ModelDownloadRequest(BaseModel):
    model_id: str
    force: bool = False


# Known models registry - Only 7B model for 4GB VRAM optimization
KNOWN_MODELS = {
    "qwen2.5-coder:7b-instruct-q4_K_M": {
        "name": "Qwen2.5-Coder 7B Instruct Q4_K_M",
        "type": "llm",
        "size_estimate": 4_700_000_000,
        "source": "ollama",
    },
    "whisper-base": {
        "name": "Whisper Base",
        "type": "whisper",
        "size_estimate": 150_000_000,
        "source": "huggingface",
    },
    "whisper-small": {
        "name": "Whisper Small",
        "type": "whisper",
        "size_estimate": 500_000_000,
        "source": "huggingface",
    },
}


@router.get("/models", response_model=List[ModelInfo])
async def list_models():
    """List all known models and their local status"""
    models = []

    for model_id, info in KNOWN_MODELS.items():
        row = fetch_one("SELECT * FROM models WHERE id = ?", (model_id,))
        if row:
            models.append(ModelInfo(
                id=row["id"],
                name=row["name"],
                type=row["type"],
                size_bytes=row["size_bytes"],
                status=row["status"],
                path=row["path"],
                downloaded_at=row["downloaded_at"],
            ))
        else:
            models.append(ModelInfo(
                id=model_id,
                name=info["name"],
                type=info["type"],
                size_bytes=info["size_estimate"],
                status="not_downloaded",
            ))

    # Also check Ollama for any additional models
    try:
        ollama_models = await get_ollama_models()
        for om in ollama_models:
            if om["name"] not in [m.id for m in models]:
                models.append(ModelInfo(
                    id=om["name"],
                    name=om["name"],
                    type="llm",
                    size_bytes=om.get("size"),
                    status="downloaded",
                    path=f"ollama:{om['name']}",
                ))
    except Exception:
        pass  # Ollama not running

    return models


async def get_ollama_models() -> List[dict]:
    """Get models from local Ollama instance"""
    try:
        resp = requests.get(f"http://{settings.OLLAMA_HOST}:{settings.OLLAMA_PORT}/api/tags", timeout=5)
        if resp.status_code == 200:
            return resp.json().get("models", [])
    except Exception:
        pass
    return []


@router.post("/models/download")
async def download_model(request: ModelDownloadRequest):
    """Download a model"""
    if request.model_id not in KNOWN_MODELS:
        raise HTTPException(status_code=404, detail="Unknown model")

    info = KNOWN_MODELS[request.model_id]

    if info["source"] == "ollama":
        return await download_ollama_model(request.model_id, request.force)
    elif info["source"] == "huggingface":
        return await download_hf_model(request.model_id, request.force)
    else:
        raise HTTPException(status_code=400, detail="Unsupported model source")


async def download_ollama_model(model_id: str, force: bool) -> dict:
    """Download model via Ollama"""
    # Check if already downloaded
    row = fetch_one("SELECT * FROM models WHERE id = ?", (model_id,))
    if row and row["status"] == "downloaded" and not force:
        return {"status": "already_downloaded", "model_id": model_id}

    # Update status to downloading
    execute_query(
        """INSERT OR REPLACE INTO models (id, name, type, size_bytes, status, path)
           VALUES (?, ?, ?, ?, ?, ?)""",
        (model_id, KNOWN_MODELS[model_id]["name"], "llm", KNOWN_MODELS[model_id]["size_estimate"], "downloading", f"ollama:{model_id}"),
    )

    try:
        # Use Ollama pull API
        resp = requests.post(
            f"http://{settings.OLLAMA_HOST}:{settings.OLLAMA_PORT}/api/pull",
            json={"name": model_id, "stream": False},
            timeout=300,  # 5 minute timeout for model download
        )

        if resp.status_code == 200:
            execute_query(
                """UPDATE models SET status = ?, downloaded_at = ? WHERE id = ?""",
                ("downloaded", datetime.utcnow().isoformat(), model_id),
            )
            return {"status": "downloaded", "model_id": model_id}
        else:
            execute_query(
                """UPDATE models SET status = ? WHERE id = ?""",
                ("error", model_id),
            )
            return {"status": "error", "model_id": model_id, "error": resp.text}

    except Exception as e:
        execute_query(
            """UPDATE models SET status = ? WHERE id = ?""",
            ("error", model_id),
        )
        return {"status": "error", "model_id": model_id, "error": str(e)}


async def download_hf_model(model_id: str, force: bool) -> dict:
    """Download model from Hugging Face (Whisper)"""
    # This would use huggingface_hub or faster-whisper's built-in download
    # For now, return not implemented
    raise HTTPException(status_code=501, detail="HuggingFace model download not yet implemented")


@router.delete("/models/{model_id}")
async def delete_model(model_id: str):
    """Delete a downloaded model"""
    if model_id.startswith("ollama:"):
        # Use Ollama delete API
        try:
            resp = requests.delete(
                f"http://{settings.OLLAMA_HOST}:{settings.OLLAMA_PORT}/api/delete",
                json={"name": model_id.replace("ollama:", "")},
                timeout=30,
            )
            if resp.status_code != 200:
                raise HTTPException(status_code=500, detail="Failed to delete from Ollama")
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    execute_query("DELETE FROM models WHERE id = ?", (model_id,))
    return {"status": "deleted", "model_id": model_id}
