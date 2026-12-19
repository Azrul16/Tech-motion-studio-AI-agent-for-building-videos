# Remove only the replaced runtime copy and this installer's redundant download chunks.
$ErrorActionPreference = 'Stop'
$root = [IO.Path]::GetFullPath((Split-Path $PSScriptRoot -Parent))
$retired = [IO.Path]::GetFullPath((Join-Path $root '.cache/retired-runtime-copy'))
$downloads = [IO.Path]::GetFullPath((Join-Path $root '.cache/downloads'))
if (-not $retired.StartsWith($root + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Invalid retired runtime root' }
if (-not $downloads.StartsWith($root + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Invalid downloads root' }
$files = @()
$directories = @()
$pending = New-Object 'System.Collections.Generic.Stack[string]'
if (Test-Path -LiteralPath $retired) { $pending.Push($retired) }
while ($pending.Count -gt 0) {
    $directory = $pending.Pop()
    $entry = Get-Item -LiteralPath $directory -Force
    if (($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw 'Refusing a linked runtime directory' }
    if ($entry.FullName -ne $retired -and -not $entry.FullName.StartsWith($retired + '\', [StringComparison]::OrdinalIgnoreCase)) { throw 'Runtime path escaped cleanup root' }
    $directories += $entry
    foreach ($item in Get-ChildItem -LiteralPath $directory -Force) {
        if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw 'Refusing a linked runtime entry' }
        if ($item.PSIsContainer) { $pending.Push($item.FullName) } else { $files += $item }
    }
}
if (Test-Path -LiteralPath $downloads) {
    foreach ($item in Get-ChildItem -LiteralPath $downloads -File) {
        if ($item.Name -match '^ollama-v0\.40\.23-windows-amd64\.(part\d+|chunk16-\d+)$') {
            if (($item.Attributes -band [IO.FileAttributes]::ReparsePoint) -ne 0) { throw 'Refusing a linked download' }
            $files += $item
        }
    }
}
$bytes = ($files | Measure-Object -Property Length -Sum).Sum
foreach ($item in $files) { Remove-Item -LiteralPath $item.FullName -Force }
foreach ($item in ($directories | Sort-Object { $_.FullName.Length } -Descending)) {
    Remove-Item -LiteralPath $item.FullName -Force
}
Write-Output "Removed only retired runtime and download staging files: $bytes bytes. Official ZIP retained."
