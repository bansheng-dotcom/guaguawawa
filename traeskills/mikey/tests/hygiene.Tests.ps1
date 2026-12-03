$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$pass = 0
$fail = 0
function Check([string]$name, [bool]$cond, [string]$detail) {
    if ($cond) { $script:pass++; Write-Output ("PASS " + $name) }
    else { $script:fail++; Write-Output ("FAIL " + $name + " :: " + $detail) }
}

$hy = Join-Path $root "scripts\check_content_hygiene.ps1"
Check "hygiene-script-exists" (Test-Path $hy) "missing"
$out = & powershell -NoProfile -ExecutionPolicy Bypass -File $hy 2>&1 | Out-String
Check "hygiene-zero-hits" ($LASTEXITCODE -eq 0 -and $out -match 'hits=0') $out.Trim()

$t = [System.IO.File]::ReadAllText($hy, [System.Text.Encoding]::UTF8)
$m = [regex]::Match($t, '\$banned\s*=\s*@\(([^)]*)\)')
$cnt = 0
if ($m.Success) { $cnt = ([regex]::Matches($m.Groups[1].Value, '"[^"]+"')).Count }
Check "banned-list>=8" ($cnt -ge 8) ("count=" + $cnt)

$files = @(Get-ChildItem (Join-Path $root "modules") -File -Filter *.md).Count
Check "modules-covered>=19" ($files -ge 19) ("modules=" + $files)

Write-Output ""
Write-Output ("RESULT pass=" + $pass + " fail=" + $fail)
if ($fail -gt 0) { exit 1 } else { exit 0 }
