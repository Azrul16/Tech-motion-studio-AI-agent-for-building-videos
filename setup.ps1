param([switch]$SkipRenderer, [switch]$SkipModels, [switch]$Force)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/project-env.ps1"
Push-Location $PSScriptRoot
try {
    $python = Join-Path $PSScriptRoot '.runtime/python/python.exe'
    if (-not (Test-Path $python)) { $python = (Get-Command python -ErrorAction Stop).Source }
    & $python scripts/localize_runtime.py
    if ($LASTEXITCODE -ne 0) { throw 'Runtime bootstrap failed' }
    $venvPython = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
    if (Test-Path 'requirements.lock.txt') {
        & $venvPython -m pip install -r requirements.lock.txt
    } else {
        & $venvPython -m pip install -r requirements.in -r requirements-dev.in -r requirements-audio.in
    }
    if ($LASTEXITCODE -ne 0) { throw 'Python installation failed' }
    if (-not $SkipModels) {
        & $venvPython scripts/setup_speech_cleanup.py
        if ($LASTEXITCODE -ne 0) { throw 'Speech cleanup model setup failed' }
        & $venvPython scripts/setup_studio_voice.py
        if ($LASTEXITCODE -ne 0) { throw 'Studio voice model setup failed' }
        & $venvPython scripts/setup_topic_icons.py
        if ($LASTEXITCODE -ne 0) { throw 'Topic artwork setup failed' }
    }
    if (-not $SkipRenderer) {
        $npm = Join-Path $PSScriptRoot '.runtime/node/npm.cmd'
        foreach ($folder in @('tools')) {
            Push-Location (Join-Path $PSScriptRoot $folder)
            try {
                if (Test-Path 'package-lock.json') { & $npm ci } else { & $npm install }
                if ($LASTEXITCODE -ne 0) { throw "npm installation failed in $folder" }
            } finally { Pop-Location }
        }
        & (Join-Path $PSScriptRoot '.runtime/node/node.exe') (Join-Path $PSScriptRoot 'renderer-free/build-runtime.mjs')
        if ($LASTEXITCODE -ne 0) { throw 'Local animation runtime build failed' }
    }
    & $venvPython -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'Dependency validation failed' }
    Write-Host 'Project-local setup complete. Run start.bat.' -ForegroundColor Green
    Write-Host 'The small speech cleanup model stays local. Large music and language models use separate setup commands.'
} finally { Pop-Location }
