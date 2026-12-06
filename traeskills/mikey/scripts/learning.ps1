param(
    [Parameter(Position = 0)]
    [ValidateSet("plan", "status", "read", "review")]
    [string]$Action = "status",
    [string]$Chapter,
    [ValidateSet("", "todo", "reading", "read", "mastered")]
    [string]$Status,
    [string]$Summary,
    [string]$Question,
    [ValidateRange(0, 5)][int]$Score = 0,
    [ValidateSet("", "unprompted", "prompted", "none")]
    [string]$Recall = "",
    [string]$Note,
    [ValidateRange(1, 12)][int]$Week = 0,
    [string]$UserId = "",
    [string]$TrainingRoot,
    [string]$CurriculumPath,
    [switch]$Offline,
    [switch]$NoSync,
    [switch]$Json
)

$ErrorActionPreference = "Stop"

$flowRoot = if ($env:MIKEY_FLOW_ROOT) { [string]$env:MIKEY_FLOW_ROOT } else { Join-Path $env:USERPROFILE ".natural-flow" }
if (-not $UserId -and -not $PSBoundParameters.ContainsKey('TrainingRoot')) {
    $userConfigPath = Join-Path $flowRoot "current-user.json"
    if (Test-Path $userConfigPath) {
        try { $UserId = [string]([System.IO.File]::ReadAllText($userConfigPath, [System.Text.Encoding]::UTF8) | ConvertFrom-Json).current_user } catch { $UserId = "" }
    }
}
if ($UserId -and $UserId -notmatch '^[A-Za-z0-9_-]{1,32}$') { Fail "invalid -UserId" }
if (-not $TrainingRoot -or $TrainingRoot.Trim() -eq "") {
    if ($UserId) { $TrainingRoot = Join-Path $env:USERPROFILE ".natural-flow\users\$UserId\training" }
    else { $TrainingRoot = Join-Path $env:USERPROFILE ".natural-flow\training" }
}
if (-not $CurriculumPath -or $CurriculumPath.Trim() -eq "") {
    $CurriculumPath = Join-Path $PSScriptRoot "..\references\learning_curriculum.json"
}
$ProgressFile = Join-Path $TrainingRoot "learning.json"
$PlanFile = Join-Path $TrainingRoot "learning-plan.md"
$WeekDir = Join-Path $TrainingRoot "weeks"
$reviewIntervals = @(1, 3, 7, 14, 30, 60)
. (Join-Path $PSScriptRoot "sync_bridge.ps1")
$learningWriteActions = @("plan", "read", "review")
Invoke-ProfileSync -FlowRoot $flowRoot -Phase $(if ($learningWriteActions -contains $Action) { "before-write" } else { "read" }) -UserId $UserId -EffectiveRoot $TrainingRoot -Offline:$Offline | Out-Null

function Fail([string]$msg) {
    Write-Output ("FAIL " + $msg)
    exit 1
}
function NowStamp() { return (Get-Date -Format "yyyy-MM-dd HH:mm") }
function Get-TodayText { return (Get-Date).ToString("yyyy-MM-dd") }
function Add-Days([string]$dateText, [int]$days) {
    try {
        $d = [datetime]::ParseExact($dateText.Substring(0, 10), "yyyy-MM-dd", [System.Globalization.CultureInfo]::InvariantCulture)
        return $d.AddDays($days).ToString("yyyy-MM-dd")
    } catch {
        return (Get-Date).AddDays($days).ToString("yyyy-MM-dd")
    }
}
function Ensure-ReviewFields($entry) {
    if ($null -eq $entry) { return }
    if ($entry -is [System.Collections.IDictionary]) {
        if (-not $entry.Contains("review_stage")) { $entry["review_stage"] = 0 }
        if (-not $entry.Contains("last_review")) { $entry["last_review"] = "" }
        if (-not $entry.Contains("next_review")) { $entry["next_review"] = "" }
    } else {
        if (-not ($entry.PSObject.Properties.Name -contains "review_stage")) { $entry | Add-Member -NotePropertyName review_stage -NotePropertyValue 0 }
        if (-not ($entry.PSObject.Properties.Name -contains "last_review")) { $entry | Add-Member -NotePropertyName last_review -NotePropertyValue "" }
        if (-not ($entry.PSObject.Properties.Name -contains "next_review")) { $entry | Add-Member -NotePropertyName next_review -NotePropertyValue "" }
    }
}
function Get-ChapterEntry($progress, [string]$chapter) {
    if ($progress.chapters -is [System.Collections.IDictionary]) {
        if ($progress.chapters.Contains($chapter)) { return $progress.chapters[$chapter] }
        return $null
    }
    $p = $progress.chapters.PSObject.Properties[$chapter]
    if ($p) { return $p.Value }
    return $null
}
function EnsureTrainingRoot {
    if (-not (Test-Path $TrainingRoot)) { New-Item -ItemType Directory -Path $TrainingRoot -Force | Out-Null }
}
function Read-Utf8([string]$path) {
    if (-not (Test-Path $path)) { return "" }
    return [System.IO.File]::ReadAllText($path, [System.Text.Encoding]::UTF8)
}
function Write-Utf8([string]$path, [string]$text) {
    $dir = Split-Path $path -Parent
    if ($dir -and -not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    [System.IO.File]::WriteAllText($path, $text, (New-Object System.Text.UTF8Encoding($false)))
}
function Assert-Private([string]$value, [string]$field) {
    if (-not $value) { return }
    if ($value -match '1[3-9]\d{9}') { Fail ("privacy: phone number not allowed in " + $field) }
    if ($value -match '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}') { Fail ("privacy: email not allowed in " + $field) }
    if ($value -match 'wxid_|微信号|微信[:：]') { Fail ("privacy: wechat id not allowed in " + $field) }
}
function Normalize-Chapter([string]$value) {
    if (-not $value) { return "" }
    $v = $value.Trim().ToLower()
    if ($v -match '^ch\d{2}$') { return $v }
    if ($v -match '^\d{1,2}$') { return ("ch" + ([int]$v).ToString("00")) }
    return $v
}
function Get-Curriculum {
    if (-not (Test-Path $CurriculumPath)) { Fail ("curriculum not found: " + $CurriculumPath) }
    try { return (Read-Utf8 $CurriculumPath | ConvertFrom-Json) }
    catch { Fail ("curriculum invalid: " + $_.Exception.Message) }
}
function Get-Progress($curriculum) {
    $progress = $null
    if (Test-Path $ProgressFile) {
        try { $progress = Read-Utf8 $ProgressFile | ConvertFrom-Json } catch { $progress = $null }
    }
    if ($null -eq $progress) {
        $chapters = [ordered]@{}
        foreach ($p in $curriculum.chapters.PSObject.Properties) {
            $chapters[$p.Name] = [ordered]@{ status = "todo"; summary = ""; question = ""; updated = ""; review_stage = 0; last_review = ""; next_review = "" }
        }
        $progress = [pscustomobject]@{
            schema = "learning-progress-v1"
            track = $curriculum.track
            chapters = $chapters
            updated = (NowStamp)
        }
    }
    foreach ($cp in $curriculum.chapters.PSObject.Properties) {
        Ensure-ReviewFields (Get-ChapterEntry $progress $cp.Name)
    }
    return $progress
}
function Save-Progress($progress) {
    $progress.updated = NowStamp
    Write-Utf8 $ProgressFile ($progress | ConvertTo-Json -Depth 8)
}
function Get-ChapterFiles([string]$chapter) {
    $chapterDir = Join-Path $PSScriptRoot "..\references\book\chapters"
    $entry = Join-Path $chapterDir ($chapter + ".md")
    if (-not (Test-Path $entry)) { Fail ("chapter file missing: " + $entry) }
    $files = @()
    if ($chapter -in @("ch33", "ch35", "ch36", "ch37", "ch39", "ch40", "ch44", "ch49", "ch60", "ch61", "ch62", "ch63", "ch64", "ch66")) {
        $files += Get-ChildItem $chapterDir -File -Filter ($chapter + "-*.md") | Sort-Object Name | ForEach-Object { $_.FullName }
    }
    if ($files.Count -eq 0) { $files = @($entry) }
    else { $files = @($entry) + $files }
    return $files
}
function Get-WeekChapters($curriculum, [int]$weekNumber) {
    $w = @($curriculum.weeks | Where-Object { [int]$_.week -eq $weekNumber } | Select-Object -First 1)
    if ($w.Count -eq 0) { Fail ("week not found: " + $weekNumber) }
    return $w[0]
}
function Build-Plan($curriculum) {
    EnsureTrainingRoot
    New-Item -ItemType Directory -Path $WeekDir -Force | Out-Null
    $progress = Get-Progress $curriculum
    $readme = @()
    $readme += "# 新手 12 周完整精读与实战计划"
    $readme += ""
    $readme += "> 生成时间：" + (NowStamp)
    $readme += ("> 共 " + @($curriculum.chapters.PSObject.Properties).Count + " 个必修主章；大章包含全部小节。状态保存在 learning.json。")
    $readme += "> read 表示已读完并留下复述或疑问；mastered 表示能在教练陪练/真实行动中独立用出。"
    $readme += "> 这不是保证 12 周成为高手；按每周 5–7 小时的原书建议安排，可按真实完成率减量。"
    $readme += ""
    $readme += "## 怎么学"
    $readme += ""
    $readme += "1. 打开当周完整原文包，按章读；要我在对话里逐章发，就说‘给我第XX章原文’。"
    $readme += "2. 每章读完用自己的话留下三点：一个概念、一个自己的例子、一个可练动作；有疑问就记疑问。"
    $readme += "3. 用 `mikey.ps1 learn read -Chapter ch01 -Summary <你的复述>` 标记已读；只打开文件不算读完。"
    $readme += "4. 每周完成实战/模拟后复盘，并关联具体对象代号；下周先接上次纠正动作。"
    $readme += ""
    $readme += "## 周计划"
    $readme += ""
    foreach ($w in $curriculum.weeks) {
        $wn = [int]$w.week
        $file = ("week-{0:D2}-完整原文.md" -f $wn)
        $readme += ("### 第 " + $wn + " 周 · " + $w.phase)
        $readme += ""
        $readme += ("- 目标：" + $w.goal)
        $readme += ("- 章节：" + (($w.chapters | ForEach-Object { $_.ToUpper() }) -join "、"))
        $readme += ("- 实战：" + $w.practice)
        $readme += ("- 输出：" + $w.output)
        $readme += ("- 完整原文：[" + $file + "](weeks/" + $file + ")")
        if ($w.safety) { $readme += ("- 边界：" + $w.safety) }
        $readme += ""

        $packet = @()
        $packet += ("# 第 " + $wn + " 周 · " + $w.phase + "｜完整原文")
        $packet += ""
        $packet += "> 目标：" + $w.goal
        $packet += "> 实战：" + $w.practice
        $packet += "> 输出：" + $w.output
        if ($w.safety) {
            $packet += ""
            $packet += "## 安全与批判阅读提醒"
            $packet += $w.safety
        }
        foreach ($chapter in $w.chapters) {
            $meta = $curriculum.chapters.$chapter
            $packet += ""
            $packet += ("---`n`n# " + $chapter.ToUpper() + " " + $meta.title)
            if ($meta.critical_safety) {
                $packet += ""
                $packet += "> 本章含需要批判性阅读的推进/私密空间内容。同意必须当下、明确、自愿；拒绝、犹豫后收回、要离开、醉酒或意识不清时停止。不得把原文中的坚持、绕过抵抗或‘没走就是同意’用于现实。"
            }
            foreach ($filePath in @(Get-ChapterFiles $chapter)) {
                $packet += ""
                $packet += ("## 文件：references/book/chapters/" + [System.IO.Path]::GetFileName($filePath))
                $packet += ""
                $packet += (Read-Utf8 $filePath).TrimEnd()
            }
            if (-not $progress.chapters.PSObject.Properties[$chapter]) {
                $progress.chapters | Add-Member -NotePropertyName $chapter -NotePropertyValue ([ordered]@{ status = "todo"; summary = ""; question = ""; updated = ""; review_stage = 0; last_review = ""; next_review = "" })
            }
        }
        Write-Utf8 (Join-Path $WeekDir $file) (($packet -join "`n") + "`n")
    }
    Save-Progress $progress
    Write-Utf8 $PlanFile (($readme -join "`n") + "`n")
    return $progress
}
function Get-WeekStatus($progress, $curriculum, [int]$weekNumber) {
    $w = Get-WeekChapters $curriculum $weekNumber
    $done = 0
    $mastered = 0
    foreach ($c in $w.chapters) {
        $entry = $progress.chapters.$c
        if ($entry -and @("read", "mastered") -contains [string]$entry.status) { $done++ }
        if ($entry -and [string]$entry.status -eq "mastered") { $mastered++ }
    }
    return [pscustomobject]@{ week = $weekNumber; read = $done; mastered = $mastered; total = @($w.chapters).Count; complete = ($done -eq @($w.chapters).Count) }
}

$curriculum = Get-Curriculum
if ($Action -eq "plan") {
    $progress = Build-Plan $curriculum
    $total = @($curriculum.chapters.PSObject.Properties).Count
    Write-Output ("OK plan weeks=" + @($curriculum.weeks).Count + " chapters=" + $total + " dir=" + $TrainingRoot)
    Invoke-ProfileSync -FlowRoot $flowRoot -Phase "after-write" -UserId $UserId -EffectiveRoot $TrainingRoot -Offline:$Offline | Out-Null
    exit 0
}

$progress = Get-Progress $curriculum
if ($Action -eq "read") {
    $chapter = Normalize-Chapter $Chapter
    if (-not $chapter) { Fail "missing -Chapter ch01..ch59" }
    if (-not $curriculum.chapters.PSObject.Properties[$chapter]) { Fail ("chapter is not in the 43-chapter beginner curriculum: " + $chapter) }
    if (-not $Status) { $Status = "reading" }
    Assert-Private $Summary "Summary"
    Assert-Private $Question "Question"
    if (@("read", "mastered") -contains $Status -and -not $Summary -and -not $Question) {
        Fail "marking read/mastered requires -Summary (your own explanation) or -Question; opening the chapter is not enough"
    }
    $entry = Get-ChapterEntry $progress $chapter
    if (-not $entry) {
        $entry = [pscustomobject]@{ status = "todo"; summary = ""; question = ""; updated = ""; review_stage = 0; last_review = ""; next_review = "" }
        if ($progress.chapters -is [System.Collections.IDictionary]) { $progress.chapters[$chapter] = $entry }
        else { $progress.chapters | Add-Member -NotePropertyName $chapter -NotePropertyValue $entry }
    }
    Ensure-ReviewFields $entry
    $entry.status = $Status
    if ($Summary) { $entry.summary = $Summary }
    if ($Question) { $entry.question = $Question }
    $entry.updated = NowStamp
    if (@("read", "mastered") -contains $Status) {
        $entry.review_stage = 0
        $entry.last_review = ""
        $entry.next_review = Add-Days (Get-TodayText) $reviewIntervals[0]
    }
    Save-Progress $progress
    Write-Output ("OK learn " + $chapter + " status=" + $Status + " review=" + $entry.next_review + " plan=" + $PlanFile)
    Invoke-ProfileSync -FlowRoot $flowRoot -Phase "after-write" -UserId $UserId -EffectiveRoot $TrainingRoot -Offline:$Offline | Out-Null
    exit 0
}

if ($Action -eq "review") {
    $chapter = Normalize-Chapter $Chapter
    if (-not $chapter) { Fail "missing -Chapter ch01..ch59" }
    if (-not $curriculum.chapters.PSObject.Properties[$chapter]) { Fail ("chapter is not in the 43-chapter beginner curriculum: " + $chapter) }
    if ($Score -lt 1 -or $Score -gt 5) { Fail "missing or invalid -Score (1-5)" }
    Assert-Private $Note "Note"
    $entry = Get-ChapterEntry $progress $chapter
    if (-not $entry) { Fail ("chapter not started: " + $chapter + "; mark it read first") }
    Ensure-ReviewFields $entry
    if (@("read", "mastered") -notcontains [string]$entry.status) { Fail ("chapter is not read/mastered yet: " + $chapter) }
    $today = Get-TodayText
    $stage = 0
    try { $stage = [int]$entry.review_stage } catch { $stage = 0 }
    if ($Score -ge 4) {
        $stage = [Math]::Min(5, $stage + 1)
        $next = Add-Days $today $reviewIntervals[$stage]
    } else {
        $stage = [Math]::Max(0, $stage - 1)
        $next = Add-Days $today 1
    }
    $entry.review_stage = $stage
    $entry.last_review = $today
    $entry.next_review = $next
    $entry.updated = NowStamp
    if ($Note) { $entry.question = $Note }
    Save-Progress $progress
    Write-Output ("OK learn review " + $chapter + " score=" + $Score + " stage=" + $stage + " next=" + $next)
    Invoke-ProfileSync -FlowRoot $flowRoot -Phase "after-write" -UserId $UserId -EffectiveRoot $TrainingRoot -Offline:$Offline | Out-Null
    exit 0
}

# status: prefer the current incomplete week; otherwise first reading/todo chapter.
$currentWeek = 1
for ($wn = 1; $wn -le @($curriculum.weeks).Count; $wn++) {
    $ws = Get-WeekStatus $progress $curriculum $wn
    if (-not $ws.complete) { $currentWeek = $wn; break }
    if ($wn -eq @($curriculum.weeks).Count) { $currentWeek = 12 }
}
$nextChapter = ""
$w = Get-WeekChapters $curriculum $currentWeek
foreach ($c in $w.chapters) {
    $e = Get-ChapterEntry $progress $c
    Ensure-ReviewFields $e
    if (-not $e -or [string]$e.status -eq "todo" -or [string]$e.status -eq "reading") { $nextChapter = $c; break }
}
if (-not $nextChapter) { $nextChapter = @($w.chapters)[0] }
$readCount = 0
$masteredCount = 0
$dueToday = 0
$overdue = 0
$nextReview = ""
$nextReviewChapter = ""
$today = Get-TodayText
foreach ($cp in $curriculum.chapters.PSObject.Properties) {
    $e = Get-ChapterEntry $progress $cp.Name
    Ensure-ReviewFields $e
    if ($e -and (@("read", "mastered") -contains [string]$e.status)) {
        $readCount++
        if ([string]$e.status -eq "mastered") { $masteredCount++ }
        if ($e.next_review) {
            if ([string]$e.next_review -lt $today) { $overdue++ }
            elseif ([string]$e.next_review -eq $today) { $dueToday++ }
            if (-not $nextReview -or ([string]$e.next_review -lt $nextReview)) { $nextReview = [string]$e.next_review; $nextReviewChapter = [string]$cp.Name }
        }
    }
}
$total = @($curriculum.chapters.PSObject.Properties).Count
$ws = Get-WeekStatus $progress $curriculum $currentWeek
if ($Week -gt 0) { $ws = Get-WeekStatus $progress $curriculum $Week; $currentWeek = $Week }
$nextEntry = Get-ChapterEntry $progress $nextChapter
$obj = [ordered]@{
    schema = "learning-status-v1"
    plan = $PlanFile
    plan_exists = (Test-Path $PlanFile)
    read = $readCount
    mastered = $masteredCount
    total = $total
    current_week = $currentWeek
    week_read = $ws.read
    week_total = $ws.total
    next_chapter = $nextChapter
    next_status = $(if ($nextEntry) { [string]$nextEntry.status } else { "todo" })
    review_due_today = $dueToday
    review_overdue = $overdue
    next_review_chapter = $nextReviewChapter
    next_review_date = $nextReview
    updated = [string]$progress.updated
}
Write-Output ("learning=" + $readCount + "/" + $total + " mastered=" + $masteredCount + " week=" + $currentWeek + " week_read=" + $ws.read + "/" + $ws.total + " next=" + $nextChapter + ":" + $obj.next_status)
Write-Output ("  plan=" + $PlanFile)
Write-Output ("  review_due_today=" + $dueToday + " overdue=" + $overdue + " next_review=" + $(if ($nextReviewChapter) { $nextReviewChapter + "@" + $nextReview } else { "none" }))
if ($Json) { Write-Output ($obj | ConvertTo-Json -Depth 4 -Compress) }
