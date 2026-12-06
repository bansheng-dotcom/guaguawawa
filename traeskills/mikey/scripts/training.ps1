param(
    [Parameter(Position = 0)]
    [ValidateSet("plan", "status", "read", "drill", "done", "list")]
    [string]$Action = "status",
    [Parameter(Position = 1)]
    [string]$DrillId = "",
    [string]$Chapter = "",
    [int]$Week = 0,
    [ValidateSet("", "todo", "reading", "read")]
    [string]$Status = "",
    [string]$Summary = "",
    [string]$UserId = "",
    [string]$TrainingRoot,
    [string]$CurriculumPath,
    [string]$DrillLibraryPath,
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
if ($UserId -and $UserId -notmatch '^[A-Za-z0-9_-]{1,32}$') { Write-Output "FAIL invalid -UserId"; exit 1 }
if (-not $TrainingRoot -or $TrainingRoot.Trim() -eq "") {
    if ($UserId) { $TrainingRoot = Join-Path $env:USERPROFILE ".natural-flow\users\$UserId\training" }
    else { $TrainingRoot = Join-Path $env:USERPROFILE ".natural-flow\training" }
}
if (-not $CurriculumPath -or $CurriculumPath.Trim() -eq "") {
    $CurriculumPath = Join-Path $PSScriptRoot "..\references\training_curriculum.json"
}
if (-not $DrillLibraryPath -or $DrillLibraryPath.Trim() -eq "") {
    $DrillLibraryPath = Join-Path $PSScriptRoot "..\references\drill_library.json"
}
$ProgressFile = Join-Path $TrainingRoot "training.json"
$PlanFile = Join-Path $TrainingRoot "training-plan.md"
$WeekDir = Join-Path $TrainingRoot "training-weeks"
$ReviewFile = Join-Path $TrainingRoot "reviews.jsonl"
. (Join-Path $PSScriptRoot "sync_bridge.ps1")
$trainingWriteActions = @("plan", "read", "done")
Invoke-ProfileSync -FlowRoot $flowRoot -Phase $(if ($trainingWriteActions -contains $Action) { "before-write" } else { "read" }) -UserId $UserId -EffectiveRoot $TrainingRoot -Offline:$Offline | Out-Null

function Fail([string]$msg) {
    Write-Output ("FAIL " + $msg)
    exit 1
}
function NowStamp() { return (Get-Date -Format "yyyy-MM-dd HH:mm") }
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
    if ($value -match '真名|实名') { Fail ("privacy: real name marker not allowed in " + $field) }
}
function Get-Curriculum {
    if (-not (Test-Path $CurriculumPath)) { Fail ("curriculum not found: " + $CurriculumPath) }
    try { return (Read-Utf8 $CurriculumPath | ConvertFrom-Json) }
    catch { Fail ("curriculum invalid: " + $_.Exception.Message) }
}
function Get-DrillLibrary {
    if (-not (Test-Path $DrillLibraryPath)) { Fail ("drill library not found: " + $DrillLibraryPath) }
    try { return (Read-Utf8 $DrillLibraryPath | ConvertFrom-Json) }
    catch { Fail ("drill library invalid: " + $_.Exception.Message) }
}
function Get-DrillMap($library) {
    $map = @{}
    foreach ($d in @($library.drills)) { $map[[string]$d.id] = $d }
    return $map
}
function Get-Week($curriculum, [int]$weekNumber) {
    $w = @($curriculum.weeks | Where-Object { [int]$_.week -eq $weekNumber } | Select-Object -First 1)
    if ($w.Count -eq 0) { Fail ("week not found: " + $weekNumber) }
    return $w[0]
}
function Find-ChapterWeek($curriculum, [string]$chapter) {
    foreach ($w in $curriculum.weeks) {
        if (@($w.reading.chapters) -contains $chapter) { return [int]$w.week }
    }
    return 0
}
function Find-DrillWeek($curriculum, [string]$id) {
    foreach ($w in $curriculum.weeks) {
        if (@($w.drills) -contains $id) { return [int]$w.week }
        if (@($w.mindset) -contains $id) { return [int]$w.week }
    }
    return 0
}
function New-Progress($curriculum) {
    $weeks = [ordered]@{}
    foreach ($w in $curriculum.weeks) {
        $reading = [ordered]@{}
        foreach ($c in @($w.reading.chapters)) { $reading[[string]$c] = [ordered]@{ status = "todo"; summary = ""; updated = "" } }
        $drills = [ordered]@{}
        foreach ($d in @($w.drills)) { $drills[[string]$d] = [ordered]@{ status = "todo"; summary = ""; updated = "" } }
        $mindset = [ordered]@{}
        foreach ($m in @($w.mindset)) { $mindset[[string]$m] = [pscustomobject]@{ count = 0; target = 7; note = ""; updated = "" } }
        $weeks[[string]$w.week] = [ordered]@{ status = "todo"; reading = $reading; drills = $drills; mindset = $mindset }
    }
    return [pscustomobject]@{
        schema = "unified-training-v1"
        track = [string]$curriculum.track
        user_id = $UserId
        weeks = $weeks
        updated = (NowStamp)
    }
}
function Get-Progress($curriculum) {
    $progress = $null
    if (Test-Path $ProgressFile) {
        try { $progress = Read-Utf8 $ProgressFile | ConvertFrom-Json } catch { $progress = $null }
    }
    if ($null -eq $progress) { return (New-Progress $curriculum) }
    foreach ($w in $curriculum.weeks) {
        $wk = [string]$w.week
        $wp = $null
        if ($progress.weeks -is [System.Collections.IDictionary]) { $wp = $progress.weeks[$wk] }
        else { $p = $progress.weeks.PSObject.Properties[$wk]; if ($p) { $wp = $p.Value } }
        if ($null -eq $wp) {
            $reading = [ordered]@{}
            foreach ($c in @($w.reading.chapters)) { $reading[[string]$c] = [ordered]@{ status = "todo"; summary = ""; updated = "" } }
            $drills = [ordered]@{}
            foreach ($d in @($w.drills)) { $drills[[string]$d] = [ordered]@{ status = "todo"; summary = ""; updated = "" } }
            $mindset = [ordered]@{}
            foreach ($m in @($w.mindset)) { $mindset[[string]$m] = [pscustomobject]@{ count = 0; target = 7; note = ""; updated = "" } }
            $newWeek = [ordered]@{ status = "todo"; reading = $reading; drills = $drills; mindset = $mindset }
            if ($progress.weeks -is [System.Collections.IDictionary]) { $progress.weeks[$wk] = $newWeek }
            else { $progress.weeks | Add-Member -NotePropertyName $wk -NotePropertyValue ([pscustomobject]$newWeek) }
        } else {
            foreach ($c in @($w.reading.chapters)) {
                if ($null -eq (Get-ChildEntry $wp.reading ([string]$c))) {
                    $entry = [ordered]@{ status = "todo"; summary = ""; updated = "" }
                    if ($wp.reading -is [System.Collections.IDictionary]) { $wp.reading[[string]$c] = $entry }
                    else { $wp.reading | Add-Member -NotePropertyName ([string]$c) -NotePropertyValue ([pscustomobject]$entry) }
                }
            }
            foreach ($d in @($w.drills)) {
                if ($null -eq (Get-ChildEntry $wp.drills ([string]$d))) {
                    $entry = [ordered]@{ status = "todo"; summary = ""; updated = "" }
                    if ($wp.drills -is [System.Collections.IDictionary]) { $wp.drills[[string]$d] = $entry }
                    else { $wp.drills | Add-Member -NotePropertyName ([string]$d) -NotePropertyValue ([pscustomobject]$entry) }
                }
            }
            foreach ($m in @($w.mindset)) {
                if ($null -eq (Get-ChildEntry $wp.mindset ([string]$m))) {
                    $entry = [pscustomobject]@{ count = 0; target = 7; note = ""; updated = "" }
                    if ($wp.mindset -is [System.Collections.IDictionary]) { $wp.mindset[[string]$m] = $entry }
                    else { $wp.mindset | Add-Member -NotePropertyName ([string]$m) -NotePropertyValue ([pscustomobject]$entry) }
                }
            }
        }
    }
    return $progress
}
function Save-Progress($progress) {
    $progress.updated = NowStamp
    Write-Utf8 $ProgressFile ($progress | ConvertTo-Json -Depth 12)
}
function Get-WeekProgress($progress, [int]$weekNumber) {
    $wk = [string]$weekNumber
    if ($progress.weeks -is [System.Collections.IDictionary]) { return $progress.weeks[$wk] }
    $p = $progress.weeks.PSObject.Properties[$wk]
    if ($p) { return $p.Value }
    return $null
}
function Get-ChildEntry($container, [string]$key) {
    if ($null -eq $container) { return $null }
    if ($container -is [System.Collections.IDictionary]) {
        if ($container.Contains($key)) { return $container[$key] }
        return $null
    }
    $p = $container.PSObject.Properties[$key]
    if ($p) { return $p.Value }
    return $null
}
function Get-MindsetTotal($weekProgress) {
    $sum = 0
    if ($null -eq $weekProgress -or $null -eq $weekProgress.mindset) { return 0 }
    if ($weekProgress.mindset -is [System.Collections.IDictionary]) {
        foreach ($k in $weekProgress.mindset.Keys) { $sum += [int]$weekProgress.mindset[$k].count }
    } else {
        foreach ($p in $weekProgress.mindset.PSObject.Properties) { $sum += [int]$p.Value.count }
    }
    return $sum
}
function Is-WeekComplete($curriculum, $progress, [int]$weekNumber) {
    $w = Get-Week $curriculum $weekNumber
    $wp = Get-WeekProgress $progress $weekNumber
    foreach ($c in @($w.reading.chapters)) {
        $e = Get-ChildEntry $wp.reading ([string]$c)
        if ($null -eq $e -or [string]$e.status -ne "read") { return $false }
    }
    foreach ($d in @($w.drills)) {
        $e = Get-ChildEntry $wp.drills ([string]$d)
        if ($null -eq $e -or [string]$e.status -ne "done") { return $false }
    }
    if ((Get-MindsetTotal $wp) -lt 7) { return $false }
    return $true
}
function Get-NextAction($curriculum, $progress) {
    foreach ($w in $curriculum.weeks) {
        $wp = Get-WeekProgress $progress ([int]$w.week)
        foreach ($c in @($w.reading.chapters)) {
            $e = Get-ChildEntry $wp.reading ([string]$c)
            if ($null -eq $e -or [string]$e.status -ne "read") { return [pscustomobject]@{ type = "read"; week = [int]$w.week; id = [string]$c } }
        }
        foreach ($d in @($w.drills)) {
            $e = Get-ChildEntry $wp.drills ([string]$d)
            if ($null -eq $e -or [string]$e.status -ne "done") { return [pscustomobject]@{ type = "drill"; week = [int]$w.week; id = [string]$d } }
        }
        if ((Get-MindsetTotal $wp) -lt 7) {
            foreach ($m in @($w.mindset)) {
                $e = Get-ChildEntry $wp.mindset ([string]$m)
                if ($null -eq $e -or [int]$e.count -lt [int]$e.target) { return [pscustomobject]@{ type = "mindset"; week = [int]$w.week; id = [string]$m } }
            }
        }
    }
    return $null
}
function Format-Drill($drill) {
    $nl = [Environment]::NewLine
    $lines = @()
    $lines += ("### " + $drill.id + " " + $drill.name + "  [" + $drill.skill + "]")
    $lines += ("- 训练什么：" + $drill.purpose.capability)
    $lines += ("- 为什么现在练：" + $drill.purpose.why_now)
    $lines += ("- 成功信号：" + $drill.purpose.success)
    $lines += ("- 失败信号：" + $drill.purpose.failure)
    $lines += ("- 迁移到哪：" + $drill.purpose.transfer)
    $lines += ("- 剂量：" + $drill.dose)
    $lines += ("- 记录：" + $drill.record)
    $lines += "- 步骤："
    $i = 1
    foreach ($s in @($drill.steps)) { $lines += ("  " + $i + ". " + $s); $i++ }
    $lines += ("- 安全：" + $drill.safety)
    return ($lines -join $nl)
}
function Build-Plan($curriculum, $drillMap) {
    EnsureTrainingRoot
    New-Item -ItemType Directory -Path $WeekDir -Force | Out-Null
    $progress = Get-Progress $curriculum
    $readme = @()
    $readme += "# 自然流·12 周主线"
    $readme += ""
    $readme += ("> 生成时间：" + (NowStamp))
    $readme += "> 一条主线，四个模块：原理（读）+ 行为（练）+ 心法（稳）+ 复盘（改）。"
    $readme += "> 每周同时做四块，不存在只读不练或只练不读。"
    $readme += "> 每天：1 个 drill + 1 个 5 分钟心法动作；每周至少 1 段录音或 3 行事实记录。"
    $readme += ""
    $readme += "## 怎么用"
    $readme += ""
    $readme += "1. 打开本周主线包，先看目标、原理、行为、心法、复盘、验收。"
    $readme += "2. 读：mikey.ps1 train read -Chapter chXX -Status read -Summary <你的复述>"
    $readme += "3. 练：mikey.ps1 train drill -DrillId wX-X 看动作；做完 mikey.ps1 train done -DrillId wX-X -Summary <事实>"
    $readme += "4. 心法：mikey.ps1 train done -DrillId D-MXX 每天一次，累计 7 次。"
    $readme += "5. 复盘：mikey.ps1 self review ...，并写一条承诺。"
    $readme += ""
    foreach ($w in $curriculum.weeks) {
        $wn = [int]$w.week
        $file = ("week-{0:D2}-主线.md" -f $wn)
        $readme += ("### 第 " + $wn + " 周 · " + $w.phase)
        $readme += ""
        $readme += ("- 目标：" + $w.goal)
        $readme += ("- 原理：" + (($w.reading.chapters | ForEach-Object { $_.ToUpper() }) -join "、") + "；为什么：" + $w.reading.why)
        $readme += "- 行为："
        foreach ($did in $w.drills) {
            $d = $drillMap[[string]$did]
            $readme += ("  - " + $d.id + " " + $d.name + "：" + $d.dose + "；目的：" + $d.purpose.capability)
        }
        $readme += "- 心法："
        foreach ($mid in $w.mindset) {
            $m = $drillMap[[string]$mid]
            $readme += ("  - " + $m.id + " " + $m.name)
        }
        $readme += ("- 每日：" + $w.daily)
        $readme += ("- 验收：" + $w.acceptance)
        $readme += ("- 复盘：" + $w.review)
        $readme += ("- 安全：" + $w.safety)
        $readme += ("- 主线包：[" + $file + "](training-weeks/" + $file + ")")
        $readme += ""

        $packet = @()
        $packet += ("# 第 " + $wn + " 周 · " + $w.phase + "｜主线包")
        $packet += ""
        $packet += ("> 目标：" + $w.goal)
        $packet += ("> 每日：" + $w.daily)
        $packet += ("> 验收：" + $w.acceptance)
        $packet += ("> 安全：" + $w.safety)
        $packet += ""
        $packet += "## 一、原理（读）"
        $packet += ""
        $packet += ("- 章节：" + (($w.reading.chapters | ForEach-Object { $_.ToUpper() }) -join "、"))
        $packet += ("- 为什么这周读：" + $w.reading.why)
        $packet += ("- 输出：" + $w.reading.output)
        $packet += ""
        foreach ($c in @($w.reading.chapters)) { $packet += ("- 读完：mikey.ps1 train read -Chapter " + $c + " -Status read -Summary <你的复述>") }
        $packet += ""
        $packet += "## 二、行为（练）"
        $packet += ""
        foreach ($did in $w.drills) {
            $packet += (Format-Drill $drillMap[[string]$did])
            $packet += ""
        }
        $packet += "## 三、心法（稳）"
        $packet += ""
        foreach ($mid in $w.mindset) {
            $packet += (Format-Drill $drillMap[[string]$mid])
            $packet += ""
        }
        $packet += "每天选一个心法动作，5 分钟；累计 7 次。"
        $packet += ""
        $packet += "## 四、复盘（改）"
        $packet += ""
        $packet += ("- " + $w.review)
        $packet += "- 复盘字段：事实 / 自评 / 根因 / 纠正 / 下一步 / 关联对象。"
        $packet += "- 写完用 mikey.ps1 self review ... 落盘，并写一条承诺。"
        $packet += ""
        $packet += "## 每日记录模板"
        $packet += ""
        $packet += "```text"
        $packet += "日期："
        $packet += "读了哪章："
        $packet += "做了哪个 drill："
        $packet += "我做了什么："
        $packet += "她可见反应："
        $packet += "结果："
        $packet += "心法动作："
        $packet += "自评 1–5："
        $packet += "卡在哪："
        $packet += "```"
        $packet += ""
        $packet += "## 完成标准"
        $packet += ""
        $packet += ("- 本周验收：" + $w.acceptance)
        $packet += ("- 输出：" + $w.reading.output)
        $packet += ("- 安全底线：" + $w.safety)
        Write-Utf8 (Join-Path $WeekDir $file) (($packet -join "`n") + "`n")
    }
    Save-Progress $progress
    Write-Utf8 $PlanFile (($readme -join "`n") + "`n")
    return $progress
}

$curriculum = Get-Curriculum
$library = Get-DrillLibrary
$drillMap = Get-DrillMap $library

if ($Action -eq "plan") {
    $progress = Build-Plan $curriculum $drillMap
    $readingCount = 0
    $drillCount = 0
    foreach ($w in $curriculum.weeks) {
        $readingCount += @($w.reading.chapters).Count
        $drillCount += @($w.drills).Count
    }
    Write-Output ("OK training plan weeks=" + @($curriculum.weeks).Count + " reading=" + $readingCount + " drills=" + $drillCount + " dir=" + $TrainingRoot)
    Invoke-ProfileSync -FlowRoot $flowRoot -Phase "after-write" -UserId $UserId -EffectiveRoot $TrainingRoot -Offline:$Offline | Out-Null
    exit 0
}

$progress = Get-Progress $curriculum
$next = Get-NextAction $curriculum $progress
$currentWeek = if ($next) { [int]$next.week } else { @($curriculum.weeks).Count }

if ($Action -eq "read") {
    if (-not $Chapter) { Fail "missing -Chapter ch01..ch59" }
    $ch = $Chapter.Trim().ToLower()
    if ($ch -match '^\d{1,2}$') { $ch = "ch" + ([int]$ch).ToString("00") }
    if ($ch -notmatch '^ch\d{2}$') { Fail ("invalid -Chapter: " + $Chapter) }
    $targetWeek = Find-ChapterWeek $curriculum $ch
    if ($targetWeek -le 0) { Fail ("chapter not in the 12-week main line: " + $ch) }
    if (-not $Status) { $Status = "read" }
    if ($Status -eq "read" -and -not $Summary) { Fail "marking read requires -Summary (your own explanation or question)" }
    Assert-Private $Summary "Summary"
    $wp = Get-WeekProgress $progress $targetWeek
    $entry = Get-ChildEntry $wp.reading $ch
    $entry.status = $Status
    if ($Summary) { $entry.summary = $Summary }
    $entry.updated = NowStamp
    $wp.status = if (Is-WeekComplete $curriculum $progress $targetWeek) { "done" } else { "doing" }
    Save-Progress $progress
    $w = Get-Week $curriculum $targetWeek
    $readDone = 0
    foreach ($c in @($w.reading.chapters)) {
        $x = Get-ChildEntry $wp.reading ([string]$c)
        if ($x -and [string]$x.status -eq "read") { $readDone++ }
    }
    Write-Output ("OK training read " + $ch + " status=" + $Status + " week=" + $targetWeek + " reading=" + $readDone + "/" + @($w.reading.chapters).Count)
    Invoke-ProfileSync -FlowRoot $flowRoot -Phase "after-write" -UserId $UserId -EffectiveRoot $TrainingRoot -Offline:$Offline | Out-Null
    exit 0
}

if ($Action -eq "done") {
    if (-not $DrillId) { Fail "missing -DrillId (for example w1-a or D-M01)" }
    if (-not $drillMap.ContainsKey($DrillId)) { Fail ("unknown drill: " + $DrillId) }
    $targetWeek = Find-DrillWeek $curriculum $DrillId
    if ($targetWeek -le 0) { Fail ("drill not in the 12-week main line: " + $DrillId) }
    $wp = Get-WeekProgress $progress $targetWeek
    $w = Get-Week $curriculum $targetWeek
    if (@($w.mindset) -contains $DrillId) {
        $entry = Get-ChildEntry $wp.mindset $DrillId
        $entry.count = [Math]::Min([int]$entry.target, [int]$entry.count + 1)
        if ($Summary) { $entry.note = $Summary }
        $entry.updated = NowStamp
        Write-Output ("OK training mindset " + $DrillId + " count=" + $entry.count + "/" + $entry.target + " week=" + $targetWeek)
    } else {
        if (-not $Summary) { Fail "marking a drill done requires -Summary (what you did and her visible reaction)" }
        Assert-Private $Summary "Summary"
        $entry = Get-ChildEntry $wp.drills $DrillId
        $entry.status = "done"
        $entry.summary = $Summary
        $entry.updated = NowStamp
        $doneCount = 0
        foreach ($d in @($w.drills)) {
            $x = Get-ChildEntry $wp.drills ([string]$d)
            if ($x -and [string]$x.status -eq "done") { $doneCount++ }
        }
        Write-Output ("OK training drill " + $DrillId + " status=done week=" + $targetWeek + " done=" + $doneCount + "/" + @($w.drills).Count)
    }
    $wp.status = if (Is-WeekComplete $curriculum $progress $targetWeek) { "done" } else { "doing" }
    Save-Progress $progress
    Invoke-ProfileSync -FlowRoot $flowRoot -Phase "after-write" -UserId $UserId -EffectiveRoot $TrainingRoot -Offline:$Offline | Out-Null
    exit 0
}

if ($Action -eq "drill") {
    $resolved = $DrillId
    if (-not $resolved -and $next) { $resolved = [string]$next.id }
    if (-not $resolved) { Fail "no drill available" }
    if (-not $drillMap.ContainsKey($resolved)) { Fail ("unknown drill: " + $resolved) }
    $drill = $drillMap[$resolved]
    if ($Json) {
        $obj = [ordered]@{
            schema = "training-drill-v1"
            id = $drill.id
            name = $drill.name
            skill = $drill.skill
            chapters = @($drill.chapters)
            purpose = $drill.purpose
            steps = @($drill.steps)
            dose = $drill.dose
            record = $drill.record
            safety = $drill.safety
        }
        Write-Output ($obj | ConvertTo-Json -Depth 6 -Compress)
    } else {
        Write-Output (Format-Drill $drill)
    }
    exit 0
}

if ($Action -eq "list") {
    if ($Week -gt 0) {
        $w = Get-Week $curriculum $Week
        $wp = Get-WeekProgress $progress $Week
        Write-Output ("week=" + $Week + " " + $w.phase)
        foreach ($c in @($w.reading.chapters)) {
            $e = Get-ChildEntry $wp.reading ([string]$c)
            Write-Output ("  read " + $c + " | " + $(if ($e) { [string]$e.status } else { "todo" }))
        }
        foreach ($d in @($w.drills)) {
            $e = Get-ChildEntry $wp.drills ([string]$d)
            Write-Output ("  drill " + $d + " | " + $(if ($e) { [string]$e.status } else { "todo" }) + " | " + $drillMap[[string]$d].name)
        }
        foreach ($m in @($w.mindset)) {
            $e = Get-ChildEntry $wp.mindset ([string]$m)
            Write-Output ("  mindset " + $m + " | " + $(if ($e) { [string]$e.count } else { 0 }) + "/7 | " + $drillMap[[string]$m].name)
        }
    } else {
        foreach ($w in $curriculum.weeks) {
            $wp = Get-WeekProgress $progress ([int]$w.week)
            Write-Output ("第 " + $w.week + " 周 | " + $w.phase + " | " + $(if ($wp) { [string]$wp.status } else { "todo" }))
            foreach ($c in @($w.reading.chapters)) {
                $e = Get-ChildEntry $wp.reading ([string]$c)
                Write-Output ("  read " + $c + " | " + $(if ($e) { [string]$e.status } else { "todo" }))
            }
            foreach ($d in @($w.drills)) {
                $e = Get-ChildEntry $wp.drills ([string]$d)
                Write-Output ("  drill " + $d + " | " + $(if ($e) { [string]$e.status } else { "todo" }) + " | " + $drillMap[[string]$d].name)
            }
            foreach ($m in @($w.mindset)) {
                $e = Get-ChildEntry $wp.mindset ([string]$m)
                Write-Output ("  mindset " + $m + " | " + $(if ($e) { [string]$e.count } else { 0 }) + "/7 | " + $drillMap[[string]$m].name)
            }
        }
    }
    exit 0
}

# status
$weekObj = Get-Week $curriculum $currentWeek
$wp = Get-WeekProgress $progress $currentWeek
$readDone = 0
foreach ($c in @($weekObj.reading.chapters)) {
    $e = Get-ChildEntry $wp.reading ([string]$c)
    if ($e -and [string]$e.status -eq "read") { $readDone++ }
}
$drillDone = 0
foreach ($d in @($weekObj.drills)) {
    $e = Get-ChildEntry $wp.drills ([string]$d)
    if ($e -and [string]$e.status -eq "done") { $drillDone++ }
}
$mindsetTotal = Get-MindsetTotal $wp
$reviews = 0
if (Test-Path $ReviewFile) {
    foreach ($l in [System.IO.File]::ReadAllLines($ReviewFile, [System.Text.Encoding]::UTF8)) { if ($l.Trim()) { $reviews++ } }
}
$nextText = if ($next) { [string]$next.type + ":" + [string]$next.id } else { "done" }
$obj = [ordered]@{
    schema = "unified-training-status-v1"
    plan = $PlanFile
    plan_exists = (Test-Path $PlanFile)
    current_week = $currentWeek
    week_phase = [string]$weekObj.phase
    week_goal = [string]$weekObj.goal
    reading = ([string]$readDone + "/" + @($weekObj.reading.chapters).Count)
    drills = ([string]$drillDone + "/" + @($weekObj.drills).Count)
    mindset = ([string]$mindsetTotal + "/7")
    reviews = $reviews
    next_action = $nextText
    acceptance = [string]$weekObj.acceptance
    updated = [string]$progress.updated
}
Write-Output ("training=week" + $currentWeek + " reading=" + $obj.reading + " drills=" + $obj.drills + " mindset=" + $obj.mindset + " reviews=" + $reviews + " next=" + $nextText)
Write-Output ("  plan=" + $PlanFile)
Write-Output ("  goal=" + $weekObj.goal)
Write-Output ("  acceptance=" + $weekObj.acceptance)
if ($Json) { Write-Output ($obj | ConvertTo-Json -Depth 4 -Compress) }
