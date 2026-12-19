param([switch]$NoBrowser, [switch]$NoOllama, [int]$Port = 8012, [int]$OllamaPort = 11436)
$ErrorActionPreference = 'Stop'
. "$PSScriptRoot/project-env.ps1"
$python = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
if (-not (Test-Path $python)) { throw 'Run setup.bat first.' }
$launchArgs = @('-m', 'launcher.service', '--port', [string]$Port, '--ollama-port', [string]$OllamaPort)
if ($NoBrowser) { $launchArgs += '--no-browser' }
if ($NoOllama) { $launchArgs += '--no-ollama' }
Push-Location $PSScriptRoot
try {
    & $python @launchArgs
    if ($LASTEXITCODE -ne 0) { throw 'V2 server stopped with an error. See console output above.' }
} finally { Pop-Location }
