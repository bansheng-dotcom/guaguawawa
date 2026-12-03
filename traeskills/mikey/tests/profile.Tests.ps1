$ErrorActionPreference = "Stop"
$script = Join-Path $PSScriptRoot "..\scripts\profile.ps1"
$root = Join-Path $env:TEMP ("mikey-profile-test-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $root -Force | Out-Null

$pass = 0
$fail = 0
function Check([string]$name, [bool]$cond, [string]$detail) {
    if ($cond) { $script:pass++; Write-Output ("PASS " + $name) }
    else { $script:fail++; Write-Output ("FAIL " + $name + " :: " + $detail) }
}
function RunP([string[]]$a) {
    $out = & powershell -NoProfile -ExecutionPolicy Bypass -File $script @a 2>&1 | Out-String
    return $out
}
function ReadF([string]$p) {
    if (-not (Test-Path $p)) { return "" }
    return [System.IO.File]::ReadAllText($p, [System.Text.Encoding]::UTF8)
}

# 1. create -> read roundtrip
RunP @("create", "-Root", $root, "-Code", "小A", "-Aliases", "A,阿A", "-Portrait", "25岁设计师", "-Stage", "开场破冰", "-Next", "三天内约咖啡", "-Interest", "3") | Out-Null
$pA = Join-Path $root "小A.md"
$tA = ReadF $pA
Check "1 create-read-roundtrip" ($tA.Contains("code: 小A") -and $tA.Contains("## 时间线") -and $tA.Contains("aliases: [A,阿A]")) $tA

# 2. update stage
RunP @("update", "-Root", $root, "-Code", "小A", "-Stage", "邀约见面", "-Next", "周五下午三点") | Out-Null
$tA2 = ReadF $pA
Check "2 update-stage" ($tA2.Contains("stage: 邀约见面") -and $tA2.Contains("stage_since: " + (Get-Date -Format "yyyy-MM-dd"))) $tA2

# 3. trend up / down / unknown
RunP @("create", "-Root", $root, "-Code", "小U", "-Interest", "3") | Out-Null
RunP @("update", "-Root", $root, "-Code", "小U", "-Interest", "4", "-Note", "第一次升温") | Out-Null
RunP @("update", "-Root", $root, "-Code", "小U", "-Interest", "5", "-Note", "第二次升温") | Out-Null
$up = (RunP @("trend", "-Root", $root, "-Code", "小U")).Trim()
Check "3a trend-up" ($up -eq "trend=up") $up
RunP @("create", "-Root", $root, "-Code", "小D", "-Interest", "5") | Out-Null
RunP @("update", "-Root", $root, "-Code", "小D", "-Interest", "4", "-Note", "第一次降温") | Out-Null
RunP @("update", "-Root", $root, "-Code", "小D", "-Interest", "3", "-Note", "第二次降温") | Out-Null
$down = (RunP @("trend", "-Root", $root, "-Code", "小D")).Trim()
Check "3b trend-down" ($down -eq "trend=down") $down
RunP @("create", "-Root", $root, "-Code", "小N", "-Interest", "3") | Out-Null
$unk = (RunP @("trend", "-Root", $root, "-Code", "小N")).Trim()
Check "3c trend-unknown" ($unk -eq "trend=unknown") $unk

# 4. _index sync
RunP @("create", "-Root", $root, "-Code", "小B", "-Aliases", "阿B", "-Stage", "建立好感") | Out-Null
RunP @("list", "-Root", $root) | Out-Null
$idx = ReadF (Join-Path $root "_index.md")
Check "4 index-sync" ($idx.Contains("小A") -and $idx.Contains("小B") -and $idx.Contains("| 代号 |")) $idx

# 5. resolve ambiguity
RunP @("update", "-Root", $root, "-Code", "小B", "-Aliases", "阿A") | Out-Null
$res = (RunP @("resolve", "-Root", $root, "-Mention", "阿A")).Trim()
Check "5 resolve-ambiguity" ($res.StartsWith("MULTI")) $res

# 6. privacy refusal
$priv = (RunP @("create", "-Root", $root, "-Code", "13800138000")).Trim()
Check "6 privacy-refusal" ($priv.StartsWith("FAIL privacy")) $priv

# 7. v1 migration
$v1 = @(
    "# Target Profile: 小V",
    "",
    "- Code: 小V",
    "- Portrait: 24岁，做运营",
    "- Stage: 刚加微信",
    "- Signal: 主动问问题",
    "- Boundary: 不聊前任",
    "- Last: 昨天聊了20分钟",
    "- Next: 三天内约咖啡",
    "- Updated: 2026-11-01 10:00"
) -join "`n"
[System.IO.File]::WriteAllText((Join-Path $root "小V.md"), $v1, (New-Object System.Text.UTF8Encoding($false)))
$tv = (RunP @("read", "-Root", $root, "-Code", "小V"))
$tvFile = ReadF (Join-Path $root "小V.md")
Check "7 v1-migration" ($tvFile.Contains("interest: unknown") -and $tvFile.Contains("interest_trend: unknown") -and $tvFile.Contains("## 时间线")) $tvFile

# 8. archive
RunP @("archive", "-Root", $root, "-Code", "小B") | Out-Null
Check "8 archive" ((Test-Path (Join-Path $root "_archive\小B.md")) -and -not (Test-Path (Join-Path $root "小B.md"))) "archive missing"

Write-Output ""
Write-Output ("RESULT pass=" + $pass + " fail=" + $fail + " root=" + $root)
if ($fail -gt 0) { exit 1 } else { exit 0 }
