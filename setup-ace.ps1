$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'project-env.ps1')
Set-Location $PSScriptRoot
$aceSource = Join-Path $PSScriptRoot '.tools/ace-step'
$acePython = Join-Path $PSScriptRoot '.tools/ace-venv/Scripts/python.exe'
& ./.venv/Scripts/python.exe -X utf8 scripts/fetch_ace_source.py
if ($LASTEXITCODE) { throw 'Cannot fetch or verify the reviewed ACE-Step source version' }
if (-not (Test-Path -LiteralPath $acePython)) {
    & ./.runtime/python/python.exe -m venv .tools/ace-venv
    if ($LASTEXITCODE) { throw 'Cannot create the isolated ACE-Step environment' }
}
& $acePython -m pip install uv==0.14.0
if ($LASTEXITCODE) { throw 'Cannot install the project-local dependency installer' }
$env:UV_PROJECT_ENVIRONMENT = Join-Path $PSScriptRoot '.tools/ace-venv'
$env:UV_CACHE_DIR = Join-Path $PSScriptRoot '.cache/uv'
& ./.tools/ace-venv/Scripts/uv.exe sync --project $aceSource --frozen --no-dev
if ($LASTEXITCODE) { throw 'ACE-Step dependencies failed; the video environment was preserved' }
& ./.tools/ace-venv/Scripts/uv.exe pip install --python $acePython --no-deps torchao==0.11.0
if ($LASTEXITCODE) { throw 'Windows INT8 compatibility package failed' }
& ./.venv/Scripts/python.exe -X utf8 scripts/download_ace_models.py
if ($LASTEXITCODE) { throw 'ACE-Step model download is incomplete; rerun to resume' }
& ./.venv/Scripts/python.exe -X utf8 scripts/test_ace_music.py
if ($LASTEXITCODE) { throw 'ACE-Step generation check failed; built-in music remains available' }
Write-Host 'ACE-Step installed and verified locally.'
