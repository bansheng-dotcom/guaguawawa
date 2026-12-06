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
Check "4 index-sync" ($idx.Contains("小A") -and $idx.Contains("小B") -and $idx.Contains("代号")) $idx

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

# 9. user -> target -> info category: a_1_女生特征 / a_2_女生特征 / a_1_聊天记录
$userRoot = Join-Path $root "users\a\targets"
RunP @("create", "-Root", $userRoot, "-UserId", "a", "-Code", "a_1", "-Portrait", "最初特征", "-Stage", "开场破冰") | Out-Null
RunP @("create", "-Root", $userRoot, "-UserId", "a", "-Code", "a_2", "-Portrait", "女生二特征") | Out-Null
$readFeature = (RunP @("read", "-Root", $userRoot, "-Code", "a_1_女生特征")).Trim()
Check "9a info-key-read" ($readFeature.Contains("KEY a_1_女生特征") -and $readFeature.Contains("最初特征")) $readFeature
$upFeature = (RunP @("update", "-Root", $userRoot, "-Code", "a_1_女生特征", "-Value", "设计师，喜欢猫")).Trim()
Check "9b info-key-feature-update" ($upFeature.StartsWith("OK updated a_1_女生特征")) $upFeature
$upChat = (RunP @("update", "-Root", $userRoot, "-Code", "a_1_聊天记录", "-Note", "她主动分享展览")).Trim()
Check "9c info-key-chat-append" ($upChat.StartsWith("OK updated a_1_聊天记录")) $upChat
$a1Text = ReadF (Join-Path $userRoot "a_1.md")
$a2Text = ReadF (Join-Path $userRoot "a_2.md")
Check "9d info-stored-on-right-target" ($a1Text.Contains("user_id: a") -and $a1Text.Contains("## 女生特征") -and $a1Text.Contains("设计师，喜欢猫") -and $a1Text.Contains("她主动分享展览")) $a1Text
Check "9e a2-feature-isolated" ($a2Text.Contains("女生二特征") -and -not $a2Text.Contains("设计师，喜欢猫") -and -not $a2Text.Contains("她主动分享展览")) $a2Text
$listUser = RunP @("list", "-Root", $userRoot)
Check "9f list-stable-codes-without-duplicate-prefix" ($listUser.Contains("a_1 | file=a_1") -and $listUser.Contains("a_2 | file=a_2") -and -not $listUser.Contains("a_1_a_1")) $listUser
$wrongUser = (RunP @("read", "-Root", $userRoot, "-UserId", "b", "-Code", "a_1_女生特征")).Trim()
Check "9g user-mismatch-rejected" ($wrongUser.Contains("user mismatch") -or $wrongUser.Contains("cannot belong")) $wrongUser
$badRelationUpdate = (RunP @("update", "-Root", $userRoot, "-Code", "a_1_女生特征", "-Stage", "邀约见面")).Trim()
Check "9h info-key-cannot-change-stage" ($badRelationUpdate.Contains("relation/display fields") -and $a1Text.Contains("stage: 开场破冰")) $badRelationUpdate

# 10. Generic user + free-form display label: Richard_1_海城160/36d
$richardRoot = Join-Path $root "users\Richard\targets"
$create1 = (RunP @("create", "-Root", $richardRoot, "-UserId", "Richard", "-Label", "海城160/36d", "-Portrait", "喜欢展览")).Trim()
Check "10a-auto-number-and-label" ($create1.Contains("OK created Richard_1_海城160/36d") -and (Test-Path (Join-Path $richardRoot "Richard_1.md"))) $create1
$create2 = (RunP @("create", "-Root", $richardRoot, "-UserId", "Richard", "-Label", "皮城黑丝")).Trim()
Check "10b-second-auto-number" ($create2.Contains("OK created Richard_2_皮城黑丝") -and (Test-Path (Join-Path $richardRoot "Richard_2.md"))) $create2
$r1Text = ReadF (Join-Path $richardRoot "Richard_1.md")
Check "10c-label-in-frontmatter-not-path" ($r1Text.Contains("code: Richard_1") -and $r1Text.Contains("target_seq: 1") -and $r1Text.Contains("display_label: 海城160/36d")) $r1Text
$readByLabel = (RunP @("read", "-Root", $richardRoot, "-Code", "Richard_1_海城160/36d")).Trim()
Check "10d-read-full-display-key" ($readByLabel.Contains("code: Richard_1") -and $readByLabel.Contains("display_label: 海城160/36d")) $readByLabel
$rename = (RunP @("update", "-Root", $richardRoot, "-Code", "Richard_1", "-Label", "海城160")).Trim()
$r1Renamed = ReadF (Join-Path $richardRoot "Richard_1.md")
Check "10e-rename-keeps-stable-id" ($rename.Contains("OK updated") -and $r1Renamed.Contains("display_label: 海城160") -and (Test-Path (Join-Path $richardRoot "Richard_1.md")) -and -not (Test-Path (Join-Path $richardRoot "Richard_1_海城160.md"))) $rename
$resolveLabel = (RunP @("resolve", "-Root", $richardRoot, "-Mention", "海城160")).Trim()
Check "10f-resolve-by-display-label" ($resolveLabel.StartsWith("OK Richard_1_海城160") -and $resolveLabel.Contains("code: Richard_1")) $resolveLabel
$listRichard = RunP @("list", "-Root", $richardRoot)
Check "10g-list-custom-labels" ($listRichard.Contains("Richard_1_海城160") -and $listRichard.Contains("Richard_2_皮城黑丝")) $listRichard
$r2Text = ReadF (Join-Path $richardRoot "Richard_2.md")
Check "10h-richard-targets-isolated" (-not $r2Text.Contains("海城160") -and -not $r2Text.Contains("喜欢展览")) $r2Text
RunP @("archive", "-Root", $richardRoot, "-Code", "Richard_2") | Out-Null
$create3 = (RunP @("create", "-Root", $richardRoot, "-UserId", "Richard", "-Label", "新人3")).Trim()
Check "10i-seq-not-reused-after-archive" $create3.Contains("OK created Richard_3_新人3") $create3
$wrongRichard = (RunP @("read", "-Root", $richardRoot, "-UserId", "a", "-Code", "Richard_1_海城160")).Trim()
Check "10j-cross-user-rejected" ($wrongRichard.Contains("user mismatch")) $wrongRichard
$infoWithLabel = (RunP @("update", "-Root", $richardRoot, "-Code", "Richard_1_海城160", "-Info", "女生特征", "-Value", "标签只用于定位，不应被当成改名")).Trim()
Check "10k-label-plus-info-update" ($infoWithLabel.StartsWith("OK updated") -and $r1Renamed.Contains("display_label: 海城160")) $infoWithLabel

Write-Output ""
Write-Output ("RESULT pass=" + $pass + " fail=" + $fail + " root=" + $root)
if ($fail -gt 0) { exit 1 } else { exit 0 }
