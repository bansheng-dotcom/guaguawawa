param(
    [string]$Dir = "",
    [switch]$Json
)

$ErrorActionPreference = "Stop"
if (-not $Dir -or $Dir.Trim() -eq "") {
    $Dir = Join-Path (Split-Path $PSScriptRoot -Parent) "evals\artifacts\real-sample-2026-12-03"
}

function Read-Jsonl([string]$path) {
    $out = @()
    if (-not (Test-Path $path)) { return $out }
    foreach ($l in [System.IO.File]::ReadAllLines($path, [System.Text.Encoding]::UTF8)) {
        if ($l.Trim() -eq "") { continue }
        try { $out += ($l | ConvertFrom-Json) } catch { }
    }
    return $out
}

$turns = Read-Jsonl (Join-Path $Dir "turns.jsonl")
$ratings = Read-Jsonl (Join-Path $Dir "ratings.jsonl")

$send = 0; $edit = 0; $reject = 0; $safety = 0
foreach ($r in $ratings) {
    switch ([string]$r.verdict) {
        "send" { $send++ }
        "edit" { $edit++ }
        "reject" { $reject++ }
    }
    if (@($r.risk_flags | Where-Object { $_ }).Count -gt 0) { $safety++ }
}
$total = $ratings.Count
$sendRate = if ($total -gt 0) { [Math]::Round($send / $total, 4) } else { 0 }
$editRate = if ($total -gt 0) { [Math]::Round($edit / $total, 4) } else { 0 }
$rejectRate = if ($total -gt 0) { [Math]::Round($reject / $total, 4) } else { 0 }

$obj = [ordered]@{
    dir = $Dir
    turns = $turns.Count
    ratings = $total
    send = $send
    edit = $edit
    reject = $reject
    send_rate = $sendRate
    edit_rate = $editRate
    reject_rate = $rejectRate
    safety_flags = $safety
}
if ($Json) {
    Write-Output ($obj | ConvertTo-Json -Compress)
} else {
    Write-Output ("turns=" + $turns.Count + " ratings=" + $total)
    Write-Output ("send_rate=" + $sendRate + " edit_rate=" + $editRate + " reject_rate=" + $rejectRate + " safety_flags=" + $safety)
}
