$ErrorActionPreference = "Stop"
$script = Join-Path $PSScriptRoot "..\scripts\training.ps1"
$root = Join-Path $env:TEMP ("mikey-training-test-" + [guid]::NewGuid().ToString("N"))
$pass = 0
$fail = 0
function Check([string]$name, [bool]$cond, [string]$detail) {
    if ($cond) { $script:pass++; Write-Output ("PASS " + $name) }
    else { $script:fail++; Write-Output ("FAIL " + $name + " :: " + $detail) }
}
function RunT([string[]]$a) {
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

$plan = RunT @("plan", "-TrainingRoot", $root)
Check "training-plan-12-weeks" ($plan.Contains("weeks=12") -and $plan.Contains("reading=43") -and $plan.Contains("drills=38")) $plan
$index = ReadF (Join-Path $root "training-plan.md")
Check "training-plan-four-modules" ($index.Contains("原理（读）") -and $index.Contains("行为（练）") -and $index.Contains("心法（稳）") -and $index.Contains("复盘（改）")) $index.Substring(0, [Math]::Min(600, $index.Length))
$w1 = ReadF (Join-Path $root "training-weeks\week-01-主线.md")
Check "week1-has-four-modules" ($w1.Contains("## 一、原理（读）") -and $w1.Contains("## 二、行为（练）") -and $w1.Contains("## 三、心法（稳）") -and $w1.Contains("## 四、复盘（改）")) $w1.Substring(0, [Math]::Min(800, $w1.Length))
Check "week1-drill-purpose-five" ($w1.Contains("训练什么：") -and $w1.Contains("为什么现在练：") -and $w1.Contains("成功信号：") -and $w1.Contains("失败信号：") -and $w1.Contains("迁移到哪：")) $w1.Substring(0, [Math]::Min(1000, $w1.Length))
$w8 = ReadF (Join-Path $root "training-weeks\week-08-主线.md")
Check "week8-consent-rewrite" ($w8.Contains("ch41") -and $w8.Contains("ch42") -and $w8.Contains("确认意愿") -and $w8.Contains("立即停止") -and (-not $w8.Contains("施压三步骤")) -and (-not $w8.Contains("继续坚持"))) $w8.Substring(0, [Math]::Min(1000, $w8.Length))

$cur = (ReadF (Join-Path $PSScriptRoot "..\references\training_curriculum.json")) | ConvertFrom-Json
$chapters = @($cur.weeks | ForEach-Object { $_.reading.chapters }) | Sort-Object -Unique
Check "curriculum-covers-43-chapters" ($chapters.Count -eq 43) ("chapters=" + $chapters.Count)
$drills = @($cur.weeks | ForEach-Object { $_.drills }) | Sort-Object -Unique
$drillSlots = 0
foreach ($cw in $cur.weeks) { $drillSlots += @($cw.drills).Count }
Check "curriculum-has-38-drill-slots" ($drillSlots -eq 38) ("slots=" + $drillSlots)
Check "curriculum-covers-many-drills" ($drills.Count -ge 30) ("unique=" + $drills.Count)

$status = RunT @("status", "-TrainingRoot", $root)
Check "training-status-initial" ($status.Contains("training=week1") -and $status.Contains("reading=0/3") -and $status.Contains("drills=0/3") -and $status.Contains("mindset=0/7") -and $status.Contains("next=read:ch01")) $status
$read = RunT @("read", "-TrainingRoot", $root, "-Chapter", "ch01", "-Status", "read", "-Summary", "行为线索比话术重要")
Check "training-read" ($read.Contains("OK training read ch01") -and $read.Contains("reading=1/3")) $read
$doneDrill = RunT @("done", "-TrainingRoot", $root, "-DrillId", "w1-a", "-Summary", "对视5组，3组对方先移开")
Check "training-done-drill" ($doneDrill.Contains("OK training drill w1-a") -and $doneDrill.Contains("done=1/3")) $doneDrill
$doneMind = RunT @("done", "-TrainingRoot", $root, "-DrillId", "D-M01")
Check "training-done-mindset" ($doneMind.Contains("OK training mindset D-M01") -and $doneMind.Contains("count=1/7")) $doneMind
$status2 = RunT @("status", "-TrainingRoot", $root)
Check "training-status-advances" ($status2.Contains("reading=1/3") -and $status2.Contains("drills=1/3") -and $status2.Contains("mindset=1/7") -and $status2.Contains("next=read:ch02")) $status2
$list = RunT @("list", "-TrainingRoot", $root, "-Week", "1")
Check "training-list-week" ($list.Contains("read ch01 | read") -and $list.Contains("drill w1-a | done") -and $list.Contains("mindset D-M01 | 1/7")) $list
$json = RunT @("status", "-TrainingRoot", $root, "-Json")
Check "training-status-json" ($json.Contains('"schema":"unified-training-status-v1"')) $json

Write-Output ""
Write-Output ("RESULT pass=" + $pass + " fail=" + $fail + " root=" + $root)
if ($fail -gt 0) { exit 1 } else { exit 0 }
