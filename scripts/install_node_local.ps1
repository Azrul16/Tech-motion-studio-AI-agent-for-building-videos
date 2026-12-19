param([string]$Folder = 'renderer')
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
. "$root/project-env.ps1"
Push-Location (Join-Path $root $Folder)
try {
    & "$root/.runtime/node/npm.cmd" install --loglevel=error
    if ($LASTEXITCODE -ne 0) { throw "npm failed in $Folder" }
} finally { Pop-Location }
