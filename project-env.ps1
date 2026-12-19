# Dot-source this file to scope project storage to this folder.
$projectRoot = $PSScriptRoot
$localFolders = @('.cache/pip', '.cache/npm', '.cache/huggingface', '.cache/torch',
    '.cache/xdg', '.cache/numba', 'models/ollama', 'models/whisper', 'temp', 'logs')
foreach ($localStorageFolder in $localFolders) {
    New-Item -ItemType Directory -Force -Path (Join-Path $projectRoot $localStorageFolder) | Out-Null
}
$env:TEMP = Join-Path $projectRoot 'temp'
$env:TMP = $env:TEMP
$env:PIP_CACHE_DIR = Join-Path $projectRoot '.cache/pip'
$env:UV_CACHE_DIR = Join-Path $projectRoot '.cache/uv'
$env:CUDA_CACHE_PATH = Join-Path $projectRoot '.cache/cuda'
$env:TORCH_EXTENSIONS_DIR = Join-Path $projectRoot '.cache/torch-extensions'
$env:TORCHINDUCTOR_CACHE_DIR = Join-Path $projectRoot '.cache/torchinductor'
$env:TRITON_CACHE_DIR = Join-Path $projectRoot '.cache/triton'
$env:TIKTOKEN_CACHE_DIR = Join-Path $projectRoot '.cache/tiktoken'
$env:APPDATA = Join-Path $projectRoot '.cache/appdata/roaming'
$env:LOCALAPPDATA = Join-Path $projectRoot '.cache/appdata/local'
$env:USERPROFILE = Join-Path $projectRoot '.runtime/user-home'
$env:HOME = Join-Path $projectRoot '.runtime/user-home'
$env:PIP_REQUIRE_VIRTUALENV = 'true'
$env:PYTHONNOUSERSITE = '1'
$env:PYTHONPATH = $projectRoot
$env:PYTHONUTF8 = '1'
$env:HF_HOME = Join-Path $projectRoot '.cache/huggingface'
$env:HF_HUB_CACHE = Join-Path $env:HF_HOME 'hub'
$env:TORCH_HOME = Join-Path $projectRoot '.cache/torch'
$env:XDG_CACHE_HOME = Join-Path $projectRoot '.cache/xdg'
$env:HYPERFRAMES_CACHE_DIR = Join-Path $projectRoot '.cache/hyperframes'
$env:HYPERFRAMES_FONT_CACHE_DIR = Join-Path $projectRoot '.cache/hyperframes/fonts'
$env:HYPERFRAMES_EXTRACT_CACHE_DIR = Join-Path $projectRoot '.cache/hyperframes/frames'
$env:NUMBA_CACHE_DIR = Join-Path $projectRoot '.cache/numba'
$env:PYINSTALLER_CONFIG_DIR = Join-Path $projectRoot '.cache/pyinstaller'
$env:OLLAMA_MODELS = Join-Path $projectRoot 'models/ollama'
$env:OLLAMA_HOST = '127.0.0.1:11436'
$env:OLLAMA_PORT = '11436'
$env:npm_config_cache = Join-Path $projectRoot '.cache/npm'
$env:npm_config_prefix = Join-Path $projectRoot '.runtime/npm-global'
$env:npm_config_userconfig = Join-Path $projectRoot '.npmrc'
$env:npm_config_global = 'false'
$env:FFMPEG_PATH = Join-Path $projectRoot '.runtime/ffmpeg/bin/ffmpeg.exe'
$env:FFPROBE_PATH = Join-Path $projectRoot '.runtime/ffmpeg/bin/ffprobe.exe'
$localBrowser = Get-ChildItem -LiteralPath (Join-Path $projectRoot '.remotion') -Filter 'chrome-headless-shell.exe' -Recurse -ErrorAction SilentlyContinue | Select-Object -First 1
if ($localBrowser) { $env:CHROMIUM_PATH = $localBrowser.FullName }
$env:PATH = (@((Join-Path $projectRoot '.venv/Scripts'),
    (Join-Path $projectRoot '.runtime/node'),
    (Join-Path $projectRoot '.runtime/ffmpeg/bin'),
    (Join-Path $projectRoot '.runtime/ollama')) + $env:PATH) -join ';'
