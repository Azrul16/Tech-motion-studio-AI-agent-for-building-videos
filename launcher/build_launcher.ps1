param([switch]$Clean, [switch]$NoUp)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
. "$root/project-env.ps1"
& "$root/.venv/Scripts/python.exe" "$root/scripts/build_local_launcher.py"
if ($LASTEXITCODE -ne 0) { throw 'Local launcher build failed' }
