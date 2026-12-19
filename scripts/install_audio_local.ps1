$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
. "$root/project-env.ps1"
Push-Location $root
try {
    & "$root/.venv/Scripts/python.exe" -m pip install -r requirements-audio.in --log logs/localization/pip-audio.log
    if ($LASTEXITCODE -ne 0) { throw 'Audio dependency install failed' }
} finally { Pop-Location }
