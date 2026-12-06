param(
    [Parameter(Position = 0)]
    [ValidateSet("plan", "status", "read", "drill", "list")]
    [string]$Action = "status",
    [Parameter(Position = 1)]
    [string]$DrillId = "",
    [int]$Week = 0,
    [ValidateSet("", "todo", "doing", "done")]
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
    $CurriculumPath = Join-Path $PSScriptRoot "..\references\field_curriculum.json"
}
if (-not $DrillLibraryPath -or $DrillLibraryPath.Trim() -eq "") {
    $DrillLibraryPath = Join-Path $PSScriptRoot "..\references\drill_library.json"
}
$ProgressFile = Join-Path $TrainingRoot "field.json"
$PlanFile = Join-Path $TrainingRoot "field-plan.md"
$WeekDir = Join-Path $TrainingRoot "field-weeks"
. (Join-Path $PSScriptRoot "sync_bridge.ps1")
$fieldWriteActions = @("plan", "read")
Invoke-ProfileSync -FlowRoot $flowRoot -Phase $(if ($fieldWriteActions -contains $Action) { "before-write" } else { "read" }) -UserId $UserId -EffectiveRoot $TrainingRoot -Offline:$Offline | Out-Null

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
function New-DrillProgress($curriculum) {
    $weeks = [ordered]@{}
    foreach ($w in $curriculum.weeks) {
        $drills = [ordered]@{}
        foreach ($d in $w.drills) {
            $drills[[string]$d] = [ordered]@{ status = "todo"; summary = ""; updated = "" }
        }
        $weeks[[string]$w.week] = [ordered]@{ status = "todo"; drills = $drills }
    }
    return [pscustomobject]@{
        schema = "field-progress-v1"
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
    if ($null -eq $progress) { return (New-DrillProgress $curriculum) }
    foreach ($w in $curriculum.weeks) {
        $wk = [string]$w.week
        $entry = $null
        if ($progress.weeks -is [System.Collections.IDictionary]) { $entry = $progress.weeks[$wk] }
        else { $p = $progress.weeks.PSObject.Properties[$wk]; if ($p) { $entry = $p.Value } }
        if ($null -eq $entry) {
            $drills = [ordered]@{}
            foreach ($d in $w.drills) { $drills[[string]$d] = [ordered]@{ status = "todo"; summary = ""; updated = "" } }
            if ($progress.weeks -is [System.Collections.IDictionary]) {
                $progress.weeks[$wk] = [ordered]@{ status = "todo"; drills = $drills }
            } else {
                $progress.weeks | Add-Member -NotePropertyName $wk -NotePropertyValue ([pscustomobject]@{ status = "todo"; drills = $drills })
            }
        } else {
            foreach ($d in $w.drills) {
                $did = [string]$d
                $de = $null
                if ($entry.drills -is [System.Collections.IDictionary]) { $de = $entry.drills[$did] }
                else { $dp = $entry.drills.PSObject.Properties[$did]; if ($dp) { $de = $dp.Value } }
                if ($null -eq $de) {
                    if ($entry.drills -is [System.Collections.IDictionary]) { $entry.drills[$did] = [ordered]@{ status = "todo"; summary = ""; updated = "" } }
                    else { $entry.drills | Add-Member -NotePropertyName $did -NotePropertyValue ([pscustomobject]@{ status = "todo"; summary = ""; updated = "" }) }
                }
            }
        }
    }
    return $progress
}
function Save-Progress($progress) {
    $progress.updated = NowStamp
    Write-Utf8 $ProgressFile ($progress | ConvertTo-Json -Depth 10)
}
function Get-WeekProgress($progress, [int]$weekNumber) {
    $wk = [string]$weekNumber
    if ($progress.weeks -is [System.Collections.IDictionary]) { return $progress.weeks[$wk] }
    $p = $progress.weeks.PSObject.Properties[$wk]
    if ($p) { return $p.Value }
    return $null
}
function Get-DrillProgress($weekProgress, [string]$id) {
    if ($null -eq $weekProgress) { return $null }
    if ($weekProgress.drills -is [System.Collections.IDictionary]) { return $weekProgress.drills[$id] }
    $p = $weekProgress.drills.PSObject.Properties[$id]
    if ($p) { return $p.Value }
    return $null
}
function Get-NextDrill($curriculum, $progress) {
    foreach ($w in $curriculum.weeks) {
        $wp = Get-WeekProgress $progress ([int]$w.week)
        foreach ($d in $w.drills) {
            $dp = Get-DrillProgress $wp ([string]$d)
            if ($null -eq $dp -or [string]$dp.status -ne "done") { return [pscustomobject]@{ week = [int]$w.week; id = [string]$d; status = $(if ($dp) { [string]$dp.status } else { "todo" }) } }
        }
    }
    return $null
}
function Resolve-DrillId($curriculum, $progress, [string]$requested, [int]$weekNumber) {
    if ($requested) { return $requested }
    if ($weekNumber -gt 0) {
        $w = Get-Week $curriculum $weekNumber
        $wp = Get-WeekProgress $progress $weekNumber
        foreach ($d in $w.drills) {
            $dp = Get-DrillProgress $wp ([string]$d)
            if ($null -eq $dp -or [string]$dp.status -ne "done") { return [string]$d }
        }
        return [string](@($w.drills)[0])
    }
    $next = Get-NextDrill $curriculum $progress
    if ($next) { return [string]$next.id }
    return ""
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
    $readme += "# 搭讪实战·8 周行为强化"
    $readme += ""
    $readme += ("> 生成时间：" + (NowStamp))
    $readme += "> 与 12 周精读线并行：每天 1 个 drill，做满 7 天；每周 1–2 章对应阅读。"
    $readme += "> 每天只做一个 drill，按 A→B→C；完成轻了再升级，不贪多。"
    $readme += "> 每周至少 1 段录音（录自己，不偷录对方）；没有录音就写 3 行事实记录。"
    $readme += "> 第 8 周是同意版收尾：任何拒绝、犹豫后收回、要离开、醉酒或意识不清，立即停止。"
    $readme += ""
    $readme += "## 怎么用"
    $readme += ""
    $readme += "1. 先看本周目标和目的，再看 A/B/C 三个 drill。"
    $readme += "2. 每天只做一个 drill，做完用 mikey.ps1 field read -DrillId wX-X -Status done -Summary <事实> 标记。"
    $readme += "3. 每周至少做一次 mikey.ps1 self review，把真实互动写进复盘。"
    $readme += "4. 心法按 protocols/mindset.md 的五个动作每天做一个，不贪多。"
    $readme += ""
    foreach ($w in $curriculum.weeks) {
        $wn = [int]$w.week
        $file = ("week-{0:D2}-实战.md" -f $wn)
        $readme += ("### 第 " + $wn + " 周 · " + $w.phase)
        $readme += ""
        $readme += ("- 目标：" + $w.goal)
        $readme += ("- 目的：" + $w.purpose)
        $readme += ("- 对应章节：" + (($w.chapters | ForEach-Object { $_.ToUpper() }) -join "、"))
        $readme += ("- 每日：" + $w.daily)
        $readme += "- Drills："
        foreach ($did in $w.drills) {
            $d = $drillMap[[string]$did]
            $readme += ("  - " + $d.id + " " + $d.name + "：" + $d.dose + "；目的：" + $d.purpose.capability)
        }
        $readme += "- 心法："
        foreach ($mid in $w.mindset) {
            $m = $drillMap[[string]$mid]
            $readme += ("  - " + $m.id + " " + $m.name)
        }
        $readme += ("- 验收：" + $w.acceptance)
        $readme += ("- 输出：" + $w.output)
        $readme += ("- 安全：" + $w.safety)
        $readme += ("- 实战包：[" + $file + "](field-weeks/" + $file + ")")
        $readme += ""

        $packet = @()
        $packet += ("# 第 " + $wn + " 周 · " + $w.phase + "｜实战包")
        $packet += ""
        $packet += ("> 目标：" + $w.goal)
        $packet += ("> 目的：" + $w.purpose)
        $packet += ("> 每日：" + $w.daily)
        $packet += ("> 验收：" + $w.acceptance)
        $packet += ("> 安全：" + $w.safety)
        $packet += ""
        $packet += "## 本周 drills"
        $packet += ""
        foreach ($did in $w.drills) {
            $packet += (Format-Drill $drillMap[[string]$did])
            $packet += ""
        }
        $packet += "## 心法训练"
        $packet += ""
        foreach ($mid in $w.mindset) {
            $packet += (Format-Drill $drillMap[[string]$mid])
            $packet += ""
        }
        $packet += "## 对应阅读"
        $packet += ""
        foreach ($c in $w.chapters) { $packet += ("- " + $c.ToUpper() + "：mikey.ps1 learn read -Chapter " + $c + " -Status reading") }
        $packet += ""
        $packet += "## 每日记录模板"
        $packet += ""
        $packet += "```text"
        $packet += "日期："
        $packet += "做了哪个 drill："
        $packet += "我做了什么："
        $packet += "她可见反应："
        $packet += "结果："
        $packet += "自评 1–5："
        $packet += "卡在哪："
        $packet += "```"
        $packet += ""
        $packet += "## 完成标准"
        $packet += ""
        $packet += ("- 本周验收：" + $w.acceptance)
        $packet += ("- 输出：" + $w.output)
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
    $total = 0
    foreach ($w in $curriculum.weeks) { $total += @($w.drills).Count }
    Write-Output ("OK field plan weeks=" + @($curriculum.weeks).Count + " drills=" + $total + " dir=" + $TrainingRoot)
    Invoke-ProfileSync -FlowRoot $flowRoot -Phase "after-write" -UserId $UserId -EffectiveRoot $TrainingRoot -Offline:$Offline | Out-Null
    exit 0
}

$progress = Get-Progress $curriculum
$totalDrills = 0
$doneDrills = 0
foreach ($w in $curriculum.weeks) {
    $wp = Get-WeekProgress $progress ([int]$w.week)
    foreach ($d in $w.drills) {
        $totalDrills++
        $dp = Get-DrillProgress $wp ([string]$d)
        if ($dp -and [string]$dp.status -eq "done") { $doneDrills++ }
    }
}
$next = Get-NextDrill $curriculum $progress
$currentWeek = if ($next) { [int]$next.week } else { @($curriculum.weeks).Count }

if ($Action -eq "read") {
    $resolved = Resolve-DrillId $curriculum $progress $DrillId $Week
    if (-not $resolved) { Fail "missing -DrillId (for example w1-a)" }
    if (-not $drillMap.ContainsKey($resolved)) { Fail ("unknown drill: " + $resolved) }
    if (-not $Status) { $Status = "done" }
    if ($Status -eq "done" -and -not $Summary) { Fail "marking done requires -Summary (what you actually did and her visible reaction)" }
    Assert-Private $Summary "Summary"
    $targetWeek = 0
    foreach ($w in $curriculum.weeks) {
        if (@($w.drills) -contains $resolved) { $targetWeek = [int]$w.week; break }
    }
    if ($targetWeek -le 0) { Fail ("drill not belongs to a week: " + $resolved) }
    $wp = Get-WeekProgress $progress $targetWeek
    $dp = Get-DrillProgress $wp $resolved
    $dp.status = $Status
    if ($Summary) { $dp.summary = $Summary }
    $dp.updated = NowStamp
    $allDone = $true
    $doneInWeek = 0
    foreach ($d in @((Get-Week $curriculum $targetWeek).drills)) {
        $x = Get-DrillProgress $wp ([string]$d)
        if ($x -and [string]$x.status -eq "done") { $doneInWeek++ } else { $allDone = $false }
    }
    $wp.status = if ($allDone) { "done" } else { "doing" }
    Save-Progress $progress
    Write-Output ("OK field " + $resolved + " status=" + $Status + " week=" + $targetWeek + " done=" + $doneInWeek + "/" + @((Get-Week $curriculum $targetWeek).drills).Count)
    Invoke-ProfileSync -FlowRoot $flowRoot -Phase "after-write" -UserId $UserId -EffectiveRoot $TrainingRoot -Offline:$Offline | Out-Null
    exit 0
}

if ($Action -eq "drill") {
    $resolved = Resolve-DrillId $curriculum $progress $DrillId $Week
    if (-not $resolved) { Fail "no drill available" }
    if (-not $drillMap.ContainsKey($resolved)) { Fail ("unknown drill: " + $resolved) }
    $drill = $drillMap[$resolved]
    if ($Json) {
        $obj = [ordered]@{
            schema = "field-drill-v1"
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
        Write-Output ("week=" + $Week + " drills=" + @($w.drills).Count)
        $wp = Get-WeekProgress $progress $Week
        foreach ($d in $w.drills) {
            $dp = Get-DrillProgress $wp ([string]$d)
            Write-Output ("  " + $d + " | " + $(if ($dp) { [string]$dp.status } else { "todo" }) + " | " + $drillMap[[string]$d].name)
        }
    } else {
        foreach ($w in $curriculum.weeks) {
            $wp = Get-WeekProgress $progress ([int]$w.week)
            Write-Output ("第 " + $w.week + " 周 | " + $w.phase + " | " + $(if ($wp) { [string]$wp.status } else { "todo" }))
            foreach ($d in $w.drills) {
                $dp = Get-DrillProgress $wp ([string]$d)
                Write-Output ("  " + $d + " | " + $(if ($dp) { [string]$dp.status } else { "todo" }) + " | " + $drillMap[[string]$d].name)
            }
        }
    }
    exit 0
}

# status
$weekObj = Get-Week $curriculum $currentWeek
$acceptance = [string]$weekObj.acceptance
$nextText = if ($next) { [string]$next.id + ":" + [string]$next.status } else { "all-done" }
$obj = [ordered]@{
    schema = "field-status-v1"
    plan = $PlanFile
    plan_exists = (Test-Path $PlanFile)
    total = $totalDrills
    done = $doneDrills
    current_week = $currentWeek
    week_phase = [string]$weekObj.phase
    week_goal = [string]$weekObj.goal
    week_purpose = [string]$weekObj.purpose
    next_drill = $nextText
    acceptance = $acceptance
    updated = [string]$progress.updated
}
Write-Output ("field=" + $doneDrills + "/" + $totalDrills + " week=" + $currentWeek + " next=" + $nextText)
Write-Output ("  plan=" + $PlanFile)
Write-Output ("  goal=" + $weekObj.goal)
Write-Output ("  purpose=" + $weekObj.purpose)
Write-Output ("  acceptance=" + $acceptance)
if ($Json) { Write-Output ($obj | ConvertTo-Json -Depth 4 -Compress) }
