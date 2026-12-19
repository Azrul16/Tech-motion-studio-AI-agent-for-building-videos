# Run a command with project-local runtimes and storage.
$CommandArgs = $args
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
. "$root/project-env.ps1"
Push-Location $root
try {
    if ($CommandArgs.Count -eq 0) {
        Write-Host 'Usage: project.bat python -m pip list'
        exit 0
    }
    $program = $CommandArgs[0]
    $rest = @()
    if ($CommandArgs.Count -gt 1) { $rest = $CommandArgs[1..($CommandArgs.Count - 1)] }
    if ($program -eq 'python') { $program = Join-Path $root '.venv/Scripts/python.exe' }
    if ($program -eq 'npm') { $program = Join-Path $root '.runtime/node/npm.cmd' }
    if ($program -eq 'node') { $program = Join-Path $root '.runtime/node/node.exe' }
    & $program @rest
    exit $LASTEXITCODE
} finally { Pop-Location }
