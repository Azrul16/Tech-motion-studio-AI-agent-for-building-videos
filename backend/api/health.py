"""Health check endpoints"""
from fastapi import APIRouter
import os
from ..config import settings

router = APIRouter()


@router.get('/audio/music-status')
def music_status():
    from ..audio.ace_step import readiness
    return readiness()


@router.get("/health")
async def health_check():
    return {"status": "ok", "service": "techmotion-studio-v2",
            "instance_id": os.environ.get("TECHMOTION_INSTANCE_ID"),
            "project_root": str(settings.PROJECT_ROOT.resolve())}


@router.get('/assets/catalog')
def asset_library_info():
    from ..media.asset_catalog import build_catalog,style_profile
    catalog=build_catalog()
    return {'counts':catalog['role_counts'],'style':style_profile(catalog),
            'references_used_for_style_only':True,'images_per_video':'once'}


@router.get("/system")
async def system_info():
    import psutil
    import platform

    return {
        "platform": platform.platform(),
        "python_version": platform.python_version(),
        "cpu_count": psutil.cpu_count(),
        "memory_total_gb": round(psutil.virtual_memory().total / (1024**3), 2),
        "memory_available_gb": round(psutil.virtual_memory().available / (1024**3), 2),
        "disk_free_gb": round(psutil.disk_usage(".").free / (1024**3), 2),
    }
