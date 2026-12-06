$ErrorActionPreference = "Stop"
$script = Join-Path $PSScriptRoot "..\scripts\learning.ps1"
$root = Join-Path $env:TEMP ("mikey-learning-test-" + [guid]::NewGuid().ToString("N"))
$pass = 0
$fail = 0
function Check([string]$name, [bool]$cond, [string]$detail) {
    if ($cond) { $script:pass++; Write-Output ("PASS " + $name) }
    else { $script:fail++; Write-Output ("FAIL " + $name + " :: " + $detail) }
}
function RunL([string[]]$a) {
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

$plan = RunL @("plan", "-TrainingRoot", $root)
Check "plan-12-weeks-43-chapters" ($plan.Contains("weeks=12 chapters=43")) $plan
$index = ReadF (Join-Path $root "learning-plan.md")
Check "plan-index-links-and-practice" ($index.Contains("week-01-完整原文.md") -and $index.Contains("实战：") -and $index.Contains("CH41") -and $index.Contains("CH59")) $index
$w1 = ReadF (Join-Path $root "weeks\week-01-完整原文.md")
$ch1Len = (Get-Item (Join-Path $PSScriptRoot "..\references\book\chapters\ch01.md")).Length
$ch2Len = (Get-Item (Join-Path $PSScriptRoot "..\references\book\chapters\ch02.md")).Length
$ch3Len = (Get-Item (Join-Path $PSScriptRoot "..\references\book\chapters\ch03.md")).Length
$minBytes = $ch1Len + $ch2Len + $ch3Len
$w1Bytes = [System.Text.Encoding]::UTF8.GetByteCount($w1)
Check "week1-full-ch01-ch03" ($w1.Contains("第1章 三伪神") -and $w1.Contains("第3章") -and $w1Bytes -ge $minBytes) ("bytes=" + $w1Bytes + " min=" + $minBytes)
$w10 = ReadF (Join-Path $root "weeks\week-10-完整原文.md")
$sectionCount = ([regex]::Matches($w10, "## 文件：references/book/chapters/ch35-")).Count
Check "big-chapter-sections-included" ($w10.Contains("ch33-01-") -and $w10.Contains("ch35-07-") -and $sectionCount -eq 7) ("ch35 sections=" + $sectionCount)
$w12 = ReadF (Join-Path $root "weeks\week-12-完整原文.md")
Check "safety-critical-reading-present" ($w12.Contains("同意必须当下、明确、自愿") -and $w12.Contains("没走’当成同意")) $w12.Substring(0, [Math]::Min(500, $w12.Length))

$emptyRead = RunL @("read", "-TrainingRoot", $root, "-Chapter", "ch01", "-Status", "read")
Check "read-requires-summary-or-question" ($emptyRead.Contains("requires -Summary")) $emptyRead
$reading = RunL @("read", "-TrainingRoot", $root, "-Chapter", "ch01", "-Status", "reading")
Check "mark-reading-without-summary" ($reading.Contains("status=reading")) $reading
$done = RunL @("read", "-TrainingRoot", $root, "-Chapter", "1", "-Status", "read", "-Summary", "行为线索比话术更重要；我练一次放慢语速和眼神稳定")
Check "mark-read-with-own-summary" ($done.Contains("ch01 status=read")) $done
$progress = ReadF (Join-Path $root "learning.json") | ConvertFrom-Json
Check "progress-persists-summary" ($progress.chapters.ch01.status -eq "read" -and $progress.chapters.ch01.summary.Contains("行为线索")) ($progress | ConvertTo-Json -Compress)
$status = RunL @("status", "-TrainingRoot", $root)
Check "status-counts-and-next" ($status.Contains("learning=1/43") -and $status.Contains("next=ch02")) $status
$invalid = RunL @("read", "-TrainingRoot", $root, "-Chapter", "ch70", "-Status", "read", "-Summary", "不在新手必修清单")
Check "outside-curriculum-rejected" ($invalid.Contains("not in the 43-chapter")) $invalid

# Spaced review: interval expands on pass, resets on fail, and status reports due/overdue.
$reviewPass = RunL @("review", "-TrainingRoot", $root, "-Chapter", "ch01", "-Score", "4", "-Recall", "prompted")
Check "review-interval-expands" ($reviewPass.Contains("stage=1") -and $reviewPass.Contains("next=")) $reviewPass
$reviewPass2 = RunL @("review", "-TrainingRoot", $root, "-Chapter", "ch01", "-Score", "4", "-Recall", "prompted")
Check "review-second-stage" ($reviewPass2.Contains("stage=2")) $reviewPass2
$reviewFail = RunL @("review", "-TrainingRoot", $root, "-Chapter", "ch01", "-Score", "2", "-Recall", "unprompted")
Check "review-fail-resets" ($reviewFail.Contains("stage=1") -and $reviewFail.Contains("next=")) $reviewFail
$notRead = RunL @("review", "-TrainingRoot", $root, "-Chapter", "ch03", "-Score", "4")
Check "review-requires-read" ($notRead.Contains("not read/mastered")) $notRead

$progressPath = Join-Path $root "learning.json"
$progressObj = Get-Content $progressPath -Raw -Encoding UTF8 | ConvertFrom-Json
$todayText = (Get-Date).ToString("yyyy-MM-dd")
$progressObj.chapters.ch01.next_review = $todayText
$progressObj.chapters.ch02.status = "read"
$progressObj.chapters.ch02.summary = "测试复习"
$progressObj.chapters.ch02.next_review = (Get-Date).AddDays(-1).ToString("yyyy-MM-dd")
$progressObj | ConvertTo-Json -Depth 8 | Set-Content $progressPath -Encoding UTF8
$statusDue = RunL @("status", "-TrainingRoot", $root)
Check "status-due-today" ($statusDue.Contains("review_due_today=1") -and $statusDue.Contains("overdue=1")) $statusDue

Write-Output ""
Write-Output ("RESULT pass=" + $pass + " fail=" + $fail + " root=" + $root)
if ($fail -gt 0) { exit 1 } else { exit 0 }
