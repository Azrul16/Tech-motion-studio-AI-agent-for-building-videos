from pathlib import Path
import pytest
from backend.config import Settings,settings
from launcher.service import local_environment


def test_external_executable_overrides_are_rejected():
    with pytest.raises(ValueError,match='inside this installation'):
        Settings(FFMPEG_PATH='C:/global-video-tool/ffmpeg.exe')
    with pytest.raises(ValueError,match='global executable'):
        Settings(FFMPEG_PATH='')


def test_child_storage_paths_stay_inside_the_project():
    root=settings.PROJECT_ROOT.resolve()
    env=local_environment(root)
    assert env['OLLAMA_HOST']=='127.0.0.1:11436'
    for key in ('TEMP','TMP','APPDATA','LOCALAPPDATA','USERPROFILE','HOME',
                'HF_HOME','HF_HUB_CACHE','OLLAMA_MODELS','UV_CACHE_DIR',
                'CUDA_CACHE_PATH','TRITON_CACHE_DIR','TORCH_EXTENSIONS_DIR'):
        assert Path(env[key]).resolve().is_relative_to(root),key
