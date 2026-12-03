param([switch]$Quiet)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$targets = @()
$targets += (Join-Path $root "SKILL.md")
foreach ($d in @("modules", "protocols", "decision_trees", "templates", "references\knowledge", "references\cards")) {
    $p = Join-Path $root $d
    if (Test-Path $p) { $targets += @(Get-ChildItem $p -Recurse -File -Filter *.md | ForEach-Object { $_.FullName }) }
}
$banned = @("公众号", "微信搜索", "加我微信", "作者履历", "1144", "原子库", "扫码引流", "VX号")
$hits = @()
foreach ($f in $targets) {
    $t = [System.IO.File]::ReadAllText($f, [System.Text.Encoding]::UTF8)
    foreach ($b in $banned) {
        if ($t.Contains($b)) { $hits += ($f + " -> " + $b) }
    }
}
if ($hits.Count -eq 0) {
    if (-not $Quiet) { Write-Output ("OK hygiene hits=0 files=" + $targets.Count) }
    exit 0
} else {
    $hits | ForEach-Object { Write-Output ("FAIL " + $_) }
    Write-Output ("FAILED hits=" + $hits.Count)
    exit 1
}
