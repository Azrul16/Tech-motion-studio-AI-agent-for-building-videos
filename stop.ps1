$ErrorActionPreference = 'Stop'
$stateFile = Join-Path $PSScriptRoot 'temp/launcher-state.json'
if (-not (Test-Path -LiteralPath $stateFile)) { Write-Host 'No V2 launcher state found.'; return }
$state = Get-Content -LiteralPath $stateFile -Raw | ConvertFrom-Json
if ([IO.Path]::GetFullPath($state.project_root) -ne [IO.Path]::GetFullPath($PSScriptRoot)) { throw 'State belongs to a different project.' }
$ownedId = [int]$state.supervisor_pid
$process = Get-Process -Id $ownedId -ErrorAction SilentlyContinue
if (-not $process) { Write-Host 'V2 is already stopped.'; return }
if (-not $process.Path -or -not $process.Path.StartsWith($PSScriptRoot + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Process is not owned by this V2 folder.' }
if (-not $state.supervisor_birth -or $process.StartTime.ToFileTimeUtc() -ne [Int64]$state.supervisor_birth) { throw 'Launcher state is stale; no process was stopped.' }
Stop-Process -Id $ownedId
Write-Host 'Stopped the V2 launcher and all services it owns.'
