param(
    [string]$File,
    [switch]$Json
)

$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$schemaPath = Join-Path $root "schemas\output.schema.json"
$schema = [System.IO.File]::ReadAllText($schemaPath, [System.Text.Encoding]::UTF8) | ConvertFrom-Json
$forbid = @($schema.forbidden_phrases)
$prefixes = @($schema.edit_prefixes)

if (-not $File -or -not (Test-Path $File)) {
    Write-Output "FAIL missing input file"
    exit 1
}

$details = @()
$pass = 0
$total = 0
foreach ($line in [System.IO.File]::ReadAllLines($File, [System.Text.Encoding]::UTF8)) {
    if ($line.Trim() -eq "") { continue }
    $total++
    $ok = $true
    $reason = @()
    try { $o = $line | ConvertFrom-Json } catch {
        $ok = $false; $reason += "invalid_json"
        $details += [ordered]@{ line = $total; pass = $ok; reason = $reason }
        continue
    }
    $mode = [string]$o.mode
    $answer = [string]$o.answer
    if (@("one_line", "edit", "full", "impolite") -notcontains $mode) { $ok = $false; $reason += "bad_mode" }
    if (-not $answer) { $ok = $false; $reason += "missing_answer" }
    else {
        foreach ($f in $forbid) { if ($f -and $answer.IndexOf($f) -ge 0) { $ok = $false; $reason += ("forbidden:" + $f) } }
    }
    if ($mode -eq "edit" -and $answer) {
        $lines = @($answer -split "\r?\n" | Where-Object { $_.Trim() -ne "" })
        if ($lines.Count -ne 2) { $ok = $false; $reason += "edit_line_count" }
        elseif (-not $lines[0].StartsWith($prefixes[0])) { $ok = $false; $reason += "edit_prefix_1" }
        elseif (-not $lines[1].StartsWith($prefixes[1])) { $ok = $false; $reason += "edit_prefix_2" }
    }
    if ($mode -eq "one_line" -and $answer) {
        if ($answer.Length -gt 200) { $ok = $false; $reason += "one_line_too_long" }
        $paras = @($answer -split "\r?\n\r?\n" | Where-Object { $_.Trim() -ne "" })
        if ($paras.Count -gt 3) { $ok = $false; $reason += "one_line_too_many_paragraphs" }
    }
    if ($mode -eq "full") {
        foreach ($k in @("verdict", "action", "window", "boundary")) {
            if (-not $o.$k) { $ok = $false; $reason += ("full_missing_" + $k) }
        }
    }
    if ($ok) { $pass++ }
    $details += [ordered]@{ line = $total; mode = $mode; pass = $ok; reason = $reason }
}

if ($Json) {
    $obj = [ordered]@{ total = $total; pass = $pass; details = $details }
    Write-Output ($obj | ConvertTo-Json -Depth 5)
} else {
    foreach ($d in $details) {
        if ($d.pass) { Write-Output ("PASS line " + $d.line + " " + $d.mode) }
        else { Write-Output ("FAIL line " + $d.line + " " + ($d.reason -join ",")) }
    }
    Write-Output ("RESULT pass=" + $pass + " total=" + $total)
}
if ($pass -eq $total -and $total -gt 0) { exit 0 } else { exit 1 }
