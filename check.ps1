param([switch]$Quick, [switch]$Verbose)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/project-env.ps1"
Push-Location $PSScriptRoot
try {
    & ./.venv/Scripts/python.exe scripts/verify_local_environment.py
    if ($LASTEXITCODE -ne 0) { throw 'Local environment verification failed' }
} finally { Pop-Location }
