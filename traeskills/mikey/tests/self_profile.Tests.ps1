$ErrorActionPreference = "Stop"
$script = Join-Path $PSScriptRoot "..\scripts\self_profile.ps1"
$root = Join-Path $env:TEMP ("mikey-self-test-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $root -Force | Out-Null

$pass = 0
$fail = 0
function Check([string]$name, [bool]$cond, [string]$detail) {
    if ($cond) { $script:pass++; Write-Output ("PASS " + $name) }
    else { $script:fail++; Write-Output ("FAIL " + $name + " :: " + $detail) }
}
function RunS([string[]]$a) {
    $out = & powershell -NoProfile -ExecutionPolicy Bypass -File $script @a 2>&1 | Out-String
    return $out
}

RunS @("add", "-Root", $root, "-Stuck", "开场不敢开", "-Quote", "在吗") | Out-Null
RunS @("add", "-Root", $root, "-Stuck", "开场不敢开", "-Quote", "你今天有空吗") | Out-Null
RunS @("add", "-Root", $root, "-Stuck", "开场不敢开", "-Quote", "算了") | Out-Null
$p = (RunS @("pattern", "-Root", $root)).Trim()
Check "pattern-3" ($p.Contains("pattern=开场不敢开") -and $p.Contains("count=3")) $p

$l = (RunS @("list", "-Root", $root)).Trim()
Check "list-count" ($l.Contains("self=3")) $l

$r = (RunS @("read", "-Root", $root))
Check "read-quote" ($r.Contains("在吗")) "quote missing"

$priv = (RunS @("add", "-Root", $root, "-Stuck", "其他", "-Quote", "13800138000")).Trim()
Check "privacy-phone" ($priv.StartsWith("FAIL privacy")) $priv

$root2 = Join-Path $env:TEMP ("mikey-self-none-" + [guid]::NewGuid().ToString("N"))
RunS @("add", "-Root", $root2, "-Stuck", "开场不敢开", "-Quote", "a") | Out-Null
RunS @("add", "-Root", $root2, "-Stuck", "开场不敢开", "-Quote", "b") | Out-Null
RunS @("add", "-Root", $root2, "-Stuck", "临门退缩", "-Quote", "c") | Out-Null
$p2 = (RunS @("pattern", "-Root", $root2)).Trim()
Check "pattern-none-under-3" ($p2.Contains("pattern=none")) $p2

$emptyRoot = Join-Path $env:TEMP ("mikey-self-empty-" + [guid]::NewGuid().ToString("N"))
$e = (RunS @("list", "-Root", $emptyRoot)).Trim()
Check "empty-list" ($e -eq "self=0") $e

Write-Output ""
Write-Output ("RESULT pass=" + $pass + " fail=" + $fail)
if ($fail -gt 0) { exit 1 } else { exit 0 }
