param(
    [string]$Destination = ""
)

$ErrorActionPreference = "Stop"
$here = Split-Path $PSScriptRoot -Parent
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"

if (-not $Destination -or $Destination.Trim() -eq "") {
    $parent = Split-Path $here -Parent
    $Destination = Join-Path (Join-Path $parent ".backup") ("mikey-" + $stamp)
}

New-Item -ItemType Directory -Path $Destination -Force | Out-Null
Copy-Item -Path (Join-Path $here "*") -Destination $Destination -Recurse -Force
Write-Output ("OK backup " + $Destination)
