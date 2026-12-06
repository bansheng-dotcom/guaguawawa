$ErrorActionPreference = "Stop"
$script = Join-Path $PSScriptRoot "..\scripts\field_training.ps1"
$root = Join-Path $env:TEMP ("mikey-field-test-" + [guid]::NewGuid().ToString("N"))
$pass = 0
$fail = 0
function Check([string]$name, [bool]$cond, [string]$detail) {
    if ($cond) { $script:pass++; Write-Output ("PASS " + $name) }
    else { $script:fail++; Write-Output ("FAIL " + $name + " :: " + $detail) }
}
function RunF([string[]]$a) {
    $old = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try { $out = & powershell -NoProfile -ExecutionPolicy Bypass -File $script @a 2>&1 | Out-String }
    finally { $ErrorActionPreference = $old }
    return $out
}
function ReadF([string]$p) {
    if (-not (Test-Path $p)) { return "" }
    return [System.IO.File]::ReadAllText($p, [System.Text.Encoding]::UTF8)
}

$plan = RunF @("plan", "-TrainingRoot", $root)
Check "field-plan-8-weeks" ($plan.Contains("weeks=8") -and $plan.Contains("drills=24")) $plan
$index = ReadF (Join-Path $root "field-plan.md")
Check "field-plan-purpose-and-acceptance" ($index.Contains("目的：") -and $index.Contains("验收：") -and $index.Contains("安全：")) $index.Substring(0, [Math]::Min(500, $index.Length))
$w1 = ReadF (Join-Path $root "field-weeks\week-01-实战.md")
Check "week1-drill-purpose-five" ($w1.Contains("训练什么：") -and $w1.Contains("为什么现在练：") -and $w1.Contains("成功信号：") -and $w1.Contains("失败信号：") -and $w1.Contains("迁移到哪：")) $w1.Substring(0, [Math]::Min(800, $w1.Length))
$w8 = ReadF (Join-Path $root "field-weeks\week-08-实战.md")
Check "week8-consent-rewrite" ($w8.Contains("确认意愿") -and $w8.Contains("立即停止") -and (-not $w8.Contains("继续坚持")) -and (-not $w8.Contains("施压三步骤"))) $w8.Substring(0, [Math]::Min(800, $w8.Length))

$status = RunF @("status", "-TrainingRoot", $root)
Check "field-status-next" ($status.Contains("week=1") -and $status.Contains("next=w1-a:todo")) $status
$read = RunF @("read", "-TrainingRoot", $root, "-DrillId", "w1-a", "-Status", "done", "-Summary", "对视5组，3组对方先移开")
Check "field-read-done" ($read.Contains("OK field w1-a") -and $read.Contains("done=1/3")) $read
$status2 = RunF @("status", "-TrainingRoot", $root)
Check "field-status-advances" ($status2.Contains("next=w1-b:todo")) $status2
$drill = RunF @("drill", "-TrainingRoot", $root, "-DrillId", "w1-a")
Check "field-drill-purpose-five" ($drill.Contains("训练什么：") -and $drill.Contains("为什么现在练：") -and $drill.Contains("成功信号：") -and $drill.Contains("失败信号：") -and $drill.Contains("迁移到哪：")) $drill
$list = RunF @("list", "-TrainingRoot", $root, "-Week", "1")
Check "field-list-week" ($list.Contains("w1-a") -and $list.Contains("w1-c") -and $list.Contains("done")) $list
$json = RunF @("status", "-TrainingRoot", $root, "-Json")
Check "field-status-json" ($json.Contains('"schema":"field-status-v1"')) $json

Write-Output ""
Write-Output ("RESULT pass=" + $pass + " fail=" + $fail + " root=" + $root)
if ($fail -gt 0) { exit 1 } else { exit 0 }
