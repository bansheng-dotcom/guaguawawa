param(
    [Parameter(Position = 0)]
    [ValidateSet("add", "list", "read", "pattern", "review", "review-list", "status", "assessment", "rebuild-state", "skillmap", "commitment")]
    [string]$Action = "list",
    [Parameter(Position = 1)]
    [string]$CommitAction = "",
    [ValidateSet("开场不敢开", "聊热不敢约", "约出不敢转场", "临门退缩", "其他")]
    [string]$Stuck,
    [string]$Quote,
    [string]$Handled,
    [string]$Result,
    [string]$Task,
    [string]$Scene,
    [string]$Did,
    [string]$Reaction,
    [string]$Outcome,
    [ValidateRange(0, 5)][int]$Score = 0,
    [ValidateRange(0, 5)][int]$Mood = 0,
    [ValidateSet("", "L0", "L1", "L2", "L3", "L4", "L5")][string]$Level = "",
    [ValidateSet("", "行动不足", "焦虑回避", "信息不足", "开场与浅沟通", "话题与接话", "需求感与过度投入", "框架与边界", "邀约与物流", "约会结构", "现场校准", "转场与亲密节奏", "拒绝识别与停止", "待定", "其他")][string]$RootCause = "",
    [string]$Correction,
    [string]$Drill,
    [string]$UserId = "",
    [string]$TargetCode,
    [string]$TargetStage,
    [string]$TargetNext,
    [ValidateRange(-1, 5)][int]$TargetInterest = -1,
    [string]$Evidence,
    [string]$Next,
    [string]$Track,
    [int]$Week = 0,
    [ValidateRange(-1, 168)][int]$WeeklyHours = -1,
    [string]$FieldConditions,
    [string]$Goal,
    [string]$Strengths,
    [string]$Constraints,
    [string]$Preference,
    [string]$Phase,
    [string]$Note,
    [ValidateSet("", "open", "conversation", "invite", "date", "transition", "boundary", "relationship", "mindset")]
    [string]$Skill = "",
    [ValidateSet("", "原话", "转述", "录像", "无", "未标注")]
    [string]$EvidenceType = "",
    [ValidateSet("", "unprompted", "prompted", "none")]
    [string]$Recall = "",
    [string]$SkillLevels,
    [string]$ActionText,
    [string]$Due,
    [string]$CommitId,
    [ValidateSet("", "pending", "done", "missed", "partial", "cancelled")]
    [string]$CommitStatus = "",
    [switch]$Json,
    [int]$Top = 10,
    [string]$TrainingRoot,
    [string]$Root,
    [switch]$Offline,
    [switch]$NoSync
)

$ErrorActionPreference = "Stop"

if (-not $Root -or $Root.Trim() -eq "") {
    $Root = Join-Path $env:USERPROFILE ".natural-flow\self"
}
$file = Join-Path $Root "self.md"

function Fail([string]$msg) {
    Write-Output ("FAIL " + $msg)
    exit 1
}

function NowStamp() { return (Get-Date -Format "yyyy-MM-dd HH:mm") }

function EnsureRoot {
    if (-not (Test-Path $Root)) {
        New-Item -ItemType Directory -Path $Root -Force | Out-Null
    }
}

function AssertPrivate([string]$v, [string]$field) {
    if (-not $v) { return }
    if ($v -match '1[3-9]\d{9}') { Fail ("privacy: phone number not allowed in " + $field) }
    if ($v -match '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}') { Fail ("privacy: email not allowed in " + $field) }
    if ($v -match 'wxid_|微信号|微信[:：]|[vV][xX]') { Fail ("privacy: wechat id not allowed in " + $field) }
    if ($v -match '真名|实名') { Fail ("privacy: real name marker not allowed in " + $field) }
}

$flowRoot = if ($env:MIKEY_FLOW_ROOT) { [string]$env:MIKEY_FLOW_ROOT } else { Join-Path $env:USERPROFILE ".natural-flow" }
$useDefaultRoots = -not $PSBoundParameters.ContainsKey('Root') -and -not $PSBoundParameters.ContainsKey('TrainingRoot')
if (-not $UserId -and $useDefaultRoots) {
    $userConfigPath = Join-Path $flowRoot "current-user.json"
    if (Test-Path $userConfigPath) {
        try { $UserId = [string]([System.IO.File]::ReadAllText($userConfigPath, [System.Text.Encoding]::UTF8) | ConvertFrom-Json).current_user } catch { $UserId = "" }
    }
}
if ($UserId -and $UserId -notmatch '^[A-Za-z0-9_-]{1,32}$') { Fail "invalid -UserId" }
$TargetKey = $TargetCode
$TargetInfo = ""
$TargetLabel = ""
$legacyTargetInfo = @("女生特征", "基本资料", "聊天记录", "互动记录", "关系进展", "边界", "偏好", "下一步")
if ($TargetCode -and $TargetCode -match '^(.+)_(\d{1,3})(?:_(.*))?$') {
    $keyUser = $Matches[1]
    if ($UserId -and $UserId -ne $keyUser) { Fail ("user mismatch: " + $TargetCode + " belongs to " + $keyUser + ", current user is " + $UserId) }
    $UserId = $keyUser
    $TargetCode = $keyUser + "_" + $Matches[2]
    if ($Matches[3]) {
        if ($legacyTargetInfo -contains $Matches[3]) { $TargetInfo = $Matches[3] }
        else { $TargetLabel = $Matches[3] }
    }
}
if ($UserId -and $useDefaultRoots) {
    $userRoot = Join-Path $flowRoot "users\$UserId"
    $Root = Join-Path $userRoot "self"
    $TrainingRoot = Join-Path $userRoot "training"
}
$naturalRoot = Split-Path $Root -Parent
if (-not $TrainingRoot -or $TrainingRoot.Trim() -eq "") {
    $TrainingRoot = Join-Path $naturalRoot "training"
}
$TargetsRoot = Join-Path $naturalRoot "targets"
$ReviewFile = Join-Path $TrainingRoot "reviews.jsonl"
$StateFile = Join-Path $TrainingRoot "state.json"
$StateMdFile = Join-Path $TrainingRoot "state.md"
$AssessmentFile = Join-Path $TrainingRoot "assessment.json"
$SkillsFile = Join-Path $TrainingRoot "skills.json"
$CommitmentEventsFile = Join-Path $TrainingRoot "commitment_events.jsonl"
$skillKeys = @("open", "conversation", "invite", "date", "transition", "boundary", "relationship", "mindset")
$skillNames = @{
    open = "开场"
    conversation = "接话与话题"
    invite = "邀约与物流"
    date = "约会结构"
    transition = "转场与收尾"
    boundary = "边界与拒绝识别"
    relationship = "关系维护"
    mindset = "心态与行动稳定"
}
$sceneSkillMap = @{
    "开场" = "open"
    "搭讪" = "open"
    "网聊" = "conversation"
    "邀约" = "invite"
    "约会" = "date"
    "收尾" = "transition"
    "关系" = "relationship"
    "心态" = "mindset"
}
$rootSkillMap = @{
    "开场与浅沟通" = "open"
    "话题与接话" = "conversation"
    "邀约与物流" = "invite"
    "约会结构" = "date"
    "转场与亲密节奏" = "transition"
    "框架与边界" = "boundary"
    "拒绝识别与停止" = "boundary"
    "行动不足" = "mindset"
    "焦虑回避" = "mindset"
    "需求感与过度投入" = "mindset"
}
$reviewIntervals = @(1, 3, 7, 14, 30, 60)
. (Join-Path $PSScriptRoot "sync_bridge.ps1")
$selfWriteActions = @("add", "review", "assessment", "commitment")
if ($Action -ne "rebuild-state") {
    Invoke-ProfileSync -FlowRoot $flowRoot -Phase $(if ($selfWriteActions -contains $Action) { "before-write" } else { "read" }) -UserId $UserId -EffectiveRoot $TrainingRoot -Offline:$Offline | Out-Null
}

function Complete-SelfWrite {
    if ($selfWriteActions -contains $Action) {
        Invoke-ProfileSync -FlowRoot $flowRoot -Phase "after-write" -UserId $UserId -EffectiveRoot $TrainingRoot -Offline:$Offline | Out-Null
    }
}

function EnsureTrainingRoot {
    if (-not (Test-Path $TrainingRoot)) {
        New-Item -ItemType Directory -Path $TrainingRoot -Force | Out-Null
    }
}

function Read-Reviews {
    if (-not (Test-Path $ReviewFile)) { return @() }
    $out = @()
    foreach ($l in [System.IO.File]::ReadAllLines($ReviewFile, [System.Text.Encoding]::UTF8)) {
        if ($l.Trim() -eq "") { continue }
        try { $out += ($l | ConvertFrom-Json) } catch { }
    }
    return $out
}

function Get-AvgScore($items) {
    $vals = @($items | Where-Object { $_ -and $_.score -ne $null -and [int]$_.score -gt 0 } | ForEach-Object { [double]$_.score })
    if ($vals.Count -eq 0) { return 0 }
    $sum = 0.0
    foreach ($v in $vals) { $sum += $v }
    return [math]::Round($sum / $vals.Count, 2)
}

function Get-DateOnly([string]$stamp) {
    if ($stamp -and $stamp.Length -ge 10) { return $stamp.Substring(0, 10) }
    return ""
}

function Get-TodayText { return (Get-Date).ToString("yyyy-MM-dd") }

function Add-Days([string]$dateText, [int]$days) {
    try {
        $d = [datetime]::ParseExact($dateText.Substring(0, 10), "yyyy-MM-dd", [System.Globalization.CultureInfo]::InvariantCulture)
        return $d.AddDays($days).ToString("yyyy-MM-dd")
    } catch {
        return (Get-Date).AddDays($days).ToString("yyyy-MM-dd")
    }
}

function Test-DateText([string]$value) {
    return ($value -match '^\d{4}-\d{2}-\d{2}$')
}

function Get-ReviewSkill($review) {
    if ($null -eq $review) { return "" }
    if ($review.skill -and ($skillKeys -contains [string]$review.skill)) { return [string]$review.skill }
    if ($review.scene -and $sceneSkillMap.ContainsKey([string]$review.scene)) { return $sceneSkillMap[[string]$review.scene] }
    if ($review.root_cause -and $rootSkillMap.ContainsKey([string]$review.root_cause)) { return $rootSkillMap[[string]$review.root_cause] }
    return ""
}

function Get-SkillState($reviews, $assessment) {
    $state = [ordered]@{}
    $levelDates = @{}
    $levelStrong = @{}
    $levelEvidence = @{}
    foreach ($k in $skillKeys) {
        $state[$k] = [ordered]@{
            level = 0
            known = $false
            source = "none"
            evidence_count = 0
            last_evidence = ""
            last_review = ""
            next_review = ""
            review_stage = 0
        }
        $levelDates[$k] = New-Object System.Collections.ArrayList
        $levelStrong[$k] = 0
        $levelEvidence[$k] = 0
    }
    if ($assessment -and $assessment.skill_levels) {
        $levels = $assessment.skill_levels
        foreach ($k in $skillKeys) {
            $v = $null
            try { $v = $levels.$k } catch { $v = $null }
            if ($null -eq $v -and ($levels -is [System.Collections.IDictionary]) -and $levels.Contains($k)) { $v = $levels[$k] }
            if ($null -ne $v -and ([string]$v) -match '^\d$') {
                $state[$k].level = [int]$v
                $state[$k].known = $true
                $state[$k].source = "seed"
            }
        }
    }
    foreach ($r in @($reviews)) {
        if ($null -eq $r) { continue }
        $k = Get-ReviewSkill $r
        if (-not $k) { continue }
        $score = 0
        try { $score = [int]$r.score } catch { $score = 0 }
        if ($score -lt 1) { continue }
        $etype = if ($r.evidence_type) { [string]$r.evidence_type } else { "未标注" }
        $recall = if ($r.recall) { [string]$r.recall } else { "none" }
        $qualifying = (@("原话", "转述", "录像") -contains $etype) -and ($score -ge 3)
        $strong = ($score -ge 4) -and ($recall -eq "unprompted")
        $date = Get-DateOnly ([string]$r.ts)
        if (-not $date) { $date = Get-TodayText }
        $s = $state[$k]
        if (-not $s.known) {
            if ($qualifying) {
                $s.known = $true
                $s.source = "evidence"
                $s.level = 2
                $s.evidence_count = 1
                $s.last_evidence = $date
                $s.last_review = $date
                $s.review_stage = 1
                $s.next_review = Add-Days $date $reviewIntervals[1]
            }
            continue
        }
        $s.last_review = $date
        $s.source = "evidence"
        if ($score -le 2) {
            $s.level = [Math]::Max(0, [int]$s.level - 1)
            $s.review_stage = [Math]::Max(0, [int]$s.review_stage - 1)
            $s.next_review = Add-Days $date 1
            $levelDates[$k] = New-Object System.Collections.ArrayList
            $levelStrong[$k] = 0
            $levelEvidence[$k] = 0
            continue
        }
        if ($qualifying) {
            $s.evidence_count = [int]$s.evidence_count + 1
            $s.last_evidence = $date
            if (-not $levelDates[$k].Contains($date)) { [void]$levelDates[$k].Add($date) }
            $levelEvidence[$k] = [int]$levelEvidence[$k] + 1
            if ($strong) { $levelStrong[$k] = [int]$levelStrong[$k] + 1 }
            if ($levelDates[$k].Count -ge 2 -and $levelEvidence[$k] -ge 2 -and $levelStrong[$k] -ge 1) {
                $s.level = [Math]::Min(5, [int]$s.level + 1)
                $levelDates[$k] = New-Object System.Collections.ArrayList
                $levelStrong[$k] = 0
                $levelEvidence[$k] = 0
            }
            if ($score -ge 4) {
                $s.review_stage = [Math]::Min(5, [int]$s.review_stage + 1)
            }
            $s.next_review = Add-Days $date $reviewIntervals[[int]$s.review_stage]
        }
    }
    $known = 0
    $sum = 0
    foreach ($k in $skillKeys) {
        if ($state[$k].known) { $known++; $sum += [int]$state[$k].level }
    }
    $coverage = 0
    if ($skillKeys.Count -gt 0) { $coverage = [Math]::Round($known / $skillKeys.Count, 2) }
    $overall = 0
    if ($known -gt 0) { $overall = [Math]::Round($sum / ($known * 5), 2) }
    return [ordered]@{
        schema = "training-skills-v1"
        user_id = $UserId
        skills = $state
        coverage = $coverage
        overall = $overall
        updated = (NowStamp)
    }
}

function Write-SkillCache($skillState) {
    EnsureTrainingRoot
    [System.IO.File]::WriteAllText($SkillsFile, ($skillState | ConvertTo-Json -Depth 6), (New-Object System.Text.UTF8Encoding($false)))
}

function Get-SkillDue($skillState) {
    $today = Get-TodayText
    $due = @()
    foreach ($k in $skillKeys) {
        $s = $skillState.skills.$k
        if ($s -and $s.known -and $s.next_review -and ([string]$s.next_review -le $today)) { $due += $k }
    }
    return $due
}

function Render-SkillMap($skillState) {
    $lines = @()
    $pct = [Math]::Round([double]$skillState.overall * 100)
    $knownCount = 0
    foreach ($k in $skillKeys) { if ($skillState.skills.$k.known) { $knownCount++ } }
    $lines += ("技能地图  overall " + $pct + "%  coverage " + $knownCount + "/" + $skillKeys.Count)
    $lines += "-------------------------------------------------"
    $focus = ""
    $focusLevel = 99
    foreach ($k in $skillKeys) {
        $s = $skillState.skills.$k
        if ($s.known -and [int]$s.level -lt $focusLevel) { $focusLevel = [int]$s.level; $focus = $k }
    }
    foreach ($k in $skillKeys) {
        $s = $skillState.skills.$k
        if ($s.known) {
            $lv = [int]$s.level
            $filled = [Math]::Min(10, [int]([Math]::Floor($lv * 2)))
            $bar = ("#" * $filled) + ("." * (10 - $filled))
            $mark = if ($s.source -eq "seed") { "  ~" } else { "" }
            $line = ("{0,-12} [{1}] {2}/5{3}" -f $k, $bar, $lv, $mark)
            if ($s.next_review) { $line += ("  下次复习 " + $s.next_review) }
        } else {
            $line = ("{0,-12} [??????????] ?/5  未评估" -f $k)
        }
        if ($k -eq $focus) { $line += "  <- 当前重点" }
        $lines += $line
    }
    $lines += "-------------------------------------------------"
    return ($lines -join [Environment]::NewLine)
}

function Read-CommitmentEvents {
    if (-not (Test-Path $CommitmentEventsFile)) { return @() }
    $out = @()
    foreach ($l in [System.IO.File]::ReadAllLines($CommitmentEventsFile, [System.Text.Encoding]::UTF8)) {
        if ($l.Trim() -eq "") { continue }
        try { $out += ($l | ConvertFrom-Json) } catch { }
    }
    return $out
}

function Get-CommitmentList {
    $items = [ordered]@{}
    foreach ($e in @(Read-CommitmentEvents)) {
        $id = [string]$e.id
        if (-not $id) { continue }
        if ([string]$e.type -eq "add") {
            $items[$id] = [ordered]@{
                id = $id
                action = [string]$e.action
                due = [string]$e.due
                skill = [string]$e.skill
                target_code = [string]$e.target_code
                status = "pending"
                created = [string]$e.ts
                note = [string]$e.note
            }
        } elseif ($items.Contains($id)) {
            $status = [string]$e.status
            if (-not $status) { $status = if ([string]$e.type -eq "cancel") { "cancelled" } else { "done" } }
            $items[$id].status = $status
            if ($e.note) { $items[$id].note = [string]$e.note }
        }
    }
    $today = Get-TodayText
    $out = @()
    foreach ($k in $items.Keys) {
        $it = $items[$k]
        if ($it.status -eq "pending" -and $it.due -and ([string]$it.due -lt $today)) { $it.status = "overdue" }
        $out += [pscustomobject]$it
    }
    return $out
}

function Add-Commitment([string]$text, [string]$dueDate, [string]$skillKey, [string]$target, [string]$note) {
    if (-not $text) { return "" }
    EnsureTrainingRoot
    if (-not $dueDate) { $dueDate = (Get-Date).AddDays(7).ToString("yyyy-MM-dd") }
    $id = "c_" + (Get-Date -Format "yyyyMMddHHmmssfff") + "_" + ([guid]::NewGuid().ToString("N").Substring(0, 4))
    $obj = [ordered]@{
        ts = (NowStamp)
        type = "add"
        id = $id
        action = $text
        due = $dueDate
        skill = $skillKey
        target_code = $target
        status = "pending"
        note = $note
    }
    [System.IO.File]::AppendAllText($CommitmentEventsFile, (($obj | ConvertTo-Json -Compress) + "`n"), (New-Object System.Text.UTF8Encoding($false)))
    return $id
}

function Close-Commitment([string]$id, [string]$status, [string]$note) {
    if (-not $id) { return }
    if (-not $status) { $status = "done" }
    EnsureTrainingRoot
    $obj = [ordered]@{
        ts = (NowStamp)
        type = "close"
        id = $id
        status = $status
        note = $note
    }
    [System.IO.File]::AppendAllText($CommitmentEventsFile, (($obj | ConvertTo-Json -Compress) + "`n"), (New-Object System.Text.UTF8Encoding($false)))
}

function Get-CommitmentSummary {
    $list = @(Get-CommitmentList)
    $pending = @($list | Where-Object { $_.status -eq "pending" })
    $overdue = @($list | Where-Object { $_.status -eq "overdue" })
    return [pscustomobject]@{ pending = $pending.Count; overdue = $overdue.Count; items = @($list) }
}

function Update-TrainingState($review, $AssessmentOverride = $null, [string]$NextOverride = "") {
    EnsureTrainingRoot
    $reviews = @(Read-Reviews)
    $prev = $null
    if (Test-Path $StateFile) {
        try { $prev = [System.IO.File]::ReadAllText($StateFile, [System.Text.Encoding]::UTF8) | ConvertFrom-Json } catch { $prev = $null }
    }
    $n = $reviews.Count
    $last5 = if ($n -ge 5) { @($reviews[($n - 5)..($n - 1)]) } else { @($reviews) }
    $prev5 = @()
    $prevCount = $n - 5
    if ($prevCount -gt 0) {
        $start = [Math]::Max(0, $prevCount - 5)
        $prev5 = @($reviews[$start..($prevCount - 1)])
    }
    $lastAvg = Get-AvgScore $last5
    $prevAvg = Get-AvgScore $prev5
    $trend = "insufficient"
    if ($prev5.Count -ge 2) {
        $diff = $lastAvg - $prevAvg
        if ($diff -ge 0.5) { $trend = "up" }
        elseif ($diff -le -0.5) { $trend = "down" }
        else { $trend = "flat" }
    }
    $last3 = @($reviews | Select-Object -Last 3)
    $ready = $false
    $blocked = $false
    if ($last3.Count -eq 3) {
        $high = @($last3 | Where-Object { [int]$_.score -ge 4 })
        $low = @($last3 | Where-Object { [int]$_.score -le 3 })
        $scenes = @($last3 | ForEach-Object { [string]$_.scene } | Sort-Object -Unique)
        if ($high.Count -eq 3) { $ready = $true }
        if ($low.Count -eq 3 -and $scenes.Count -eq 1) { $blocked = $true }
    }
    $lowAll = @($reviews | Where-Object { [int]$_.score -le 3 })
    $pool = if ($lowAll.Count -gt 0) { $lowAll } else { $reviews }
    $topScene = ""
    if ($pool.Count -gt 0) {
        $g = $pool | Group-Object scene | Sort-Object Count -Descending | Select-Object -First 1
        if ($g) { $topScene = [string]$g.Name }
    }
    $trackVal = if ($Track) { $Track } elseif ($prev -and $prev.track) { [string]$prev.track } else { "未指定" }
    $weekVal = if ($Week -gt 0) { $Week } elseif ($prev -and $prev.week) { [int]$prev.week } else { 1 }
    $phaseVal = if ($Phase) { $Phase } elseif ($prev -and $prev.phase) { [string]$prev.phase } else { "未开始" }
    $lastTs = [string]$review.ts
    $stale = 0
    try {
        $lastDate = [datetime]::ParseExact($lastTs.Substring(0, 10), "yyyy-MM-dd", [System.Globalization.CultureInfo]::InvariantCulture)
        $stale = [int](((Get-Date).Date - $lastDate.Date).TotalDays)
    } catch { }
    $assessment = $null
    if ($null -ne $AssessmentOverride) {
        $assessment = $AssessmentOverride
    } elseif (Test-Path $AssessmentFile) {
        try { $assessment = [System.IO.File]::ReadAllText($AssessmentFile, [System.Text.Encoding]::UTF8) | ConvertFrom-Json } catch { $assessment = $null }
    }
    $levelVal = if ($Level) { $Level } elseif ($review.level) { [string]$review.level } elseif ($assessment -and $assessment.level) { [string]$assessment.level } else { "" }
    $rootCauseVal = if ($RootCause) { $RootCause } elseif ($review.root_cause) { [string]$review.root_cause } elseif ($assessment -and $assessment.bottleneck) { [string]$assessment.bottleneck } else { "" }
    $correctionVal = if ($Correction) { $Correction } elseif ($review.correction) { [string]$review.correction } elseif ($prev -and $prev.correction) { [string]$prev.correction } else { "" }
    $drillVal = if ($Drill) { $Drill } elseif ($review.drill) { [string]$review.drill } elseif ($prev -and $prev.drill) { [string]$prev.drill } else { "" }
    $nextVal = if ($NextOverride) { $NextOverride } elseif ($review.next) { [string]$review.next } elseif ($prev -and $prev.next_action) { [string]$prev.next_action } else { "" }
    $state = [ordered]@{
        schema = "training-state-v1"
        level = $levelVal
        root_cause = $rootCauseVal
        correction = $correctionVal
        drill = $drillVal
        track = $trackVal
        week = $weekVal
        phase = $phaseVal
        review_count = $n
        last_review = $lastTs
        last_scene = [string]$review.scene
        last_score = [int]$review.score
        avg_last5 = $lastAvg
        avg_prev5 = $prevAvg
        trend = $trend
        top_blocked_scene = $topScene
        blocked = $blocked
        ready_advance = $ready
        stale_days = $stale
        next_action = $nextVal
        updated = (NowStamp)
    }
    $skillState = Get-SkillState $reviews $assessment
    Write-SkillCache $skillState
    $skillDue = @(Get-SkillDue $skillState)
    $commitSummary = Get-CommitmentSummary
    $state.skill_overall = $skillState.overall
    $state.skill_coverage = $skillState.coverage
    $state.skill_due = @($skillDue)
    $state.commitments_pending = $commitSummary.pending
    $state.commitments_overdue = $commitSummary.overdue
    $enc = New-Object System.Text.UTF8Encoding($false)
    [System.IO.File]::WriteAllText($StateFile, ($state | ConvertTo-Json -Depth 4), $enc)
    $topText = if ($topScene) { $topScene } else { "无" }
    $nextText = if ($state.next_action) { $state.next_action } else { "未记录" }
    $nl = [Environment]::NewLine
    $md = "# 训练状态" + $nl + $nl
    $md += "- 能力级别：" + $(if ($state.level) { $state.level } else { "未评估" }) + $nl
    $md += "- 主根因：" + $(if ($state.root_cause) { $state.root_cause } else { "待定" }) + $nl
    $md += "- 纠正动作：" + $(if ($state.correction) { $state.correction } else { "未记录" }) + $nl
    $md += "- 本次练习：" + $(if ($state.drill) { $state.drill } else { "未记录" }) + $nl
    $md += "- 路径：" + $state.track + $nl
    $md += "- 周次：" + $state.week + " / 阶段：" + $state.phase + $nl
    $md += "- 复盘条数：" + $state.review_count + "；最近：" + $state.last_review + $nl
    $md += "- 自评：最近5次 " + $state.avg_last5 + "，前5次 " + $state.avg_prev5 + "，趋势 " + $state.trend + $nl
    $md += "- 高频卡点：" + $topText + "；blocked=" + $state.blocked + "；ready_advance=" + $state.ready_advance + $nl
    $md += "- 停滞天数：" + $state.stale_days + $nl
    $dueText = if ($skillDue.Count -gt 0) { $skillDue -join "," } else { "无" }
    $md += "- 技能：overall " + [Math]::Round([double]$state.skill_overall * 100) + "% coverage " + $state.skill_coverage + "；到期复习：" + $dueText + $nl
    $md += "- 承诺：进行中 " + $state.commitments_pending + "；逾期 " + $state.commitments_overdue + $nl
    $md += "- 下一步：" + $nextText + $nl
    [System.IO.File]::WriteAllText($StateMdFile, $md, $enc)
    return $state
}

switch ($Action) {
    "add" {
        if (-not $Stuck) { Fail "missing -Stuck (开场不敢开/聊热不敢约/约出不敢转场/临门退缩/其他)" }
        AssertPrivate $Quote "Quote"
        AssertPrivate $Handled "Handled"
        AssertPrivate $Result "Result"
        EnsureRoot
        $q = if ($Quote) { $Quote } else { "未记录" }
        $h = if ($Handled) { $Handled } else { "未记录" }
        $r = if ($Result) { $Result } else { "未记录" }
        $now = Get-Date -Format "yyyy-MM-dd HH:mm"
        $nl = [Environment]::NewLine
        if (-not (Test-Path $file)) {
            [System.IO.File]::WriteAllText($file, "# 使用者自档（他）" + $nl + $nl, (New-Object System.Text.UTF8Encoding($false)))
        }
        $entry = "## " + $now + " | " + $Stuck + $nl
        $entry += "- 当时原话：" + $q + $nl
        $entry += "- 后来怎么处理：" + $h + $nl
        $entry += "- 结果：" + $r + $nl + $nl
        [System.IO.File]::AppendAllText($file, $entry, (New-Object System.Text.UTF8Encoding($false)))
        Write-Output ("OK added " + $file)
    }
    "list" {
        if (-not (Test-Path $file)) { Write-Output "self=0"; break }
        $lines = Get-Content $file -Encoding UTF8
        $heads = @($lines | Where-Object { $_ -match '^## ' })
        Write-Output ("self=" + $heads.Count + " file=" + $file)
        foreach ($h in $heads) { Write-Output ("  " + $h.Substring(3)) }
    }
    "read" {
        if (-not (Test-Path $file)) { Fail ("self not found: " + $file) }
        Write-Output ([System.IO.File]::ReadAllText($file, [System.Text.Encoding]::UTF8))
    }
    "pattern" {
        if (-not (Test-Path $file)) { Write-Output "self=0 pattern=none"; break }
        $t = [System.IO.File]::ReadAllText($file, [System.Text.Encoding]::UTF8)
        $counts = @{}
        foreach ($l in ($t -split "\r?\n")) {
            if ($l -match '^##\s+.+\|\s*(.+?)\s*$') {
                $k = $Matches[1].Trim()
                if (-not $counts.ContainsKey($k)) { $counts[$k] = 0 }
                $counts[$k]++
            }
        }
        $total = 0
        foreach ($v in $counts.Values) { $total += $v }
        if ($counts.Count -eq 0) { Write-Output "self=0 pattern=none"; break }
        $topEntry = @($counts.GetEnumerator() | Sort-Object Value -Descending | Select-Object -First 1)
        $max = $topEntry[0].Value
        Write-Output ("self=" + $total + " pattern=" + $(if ($max -ge 3) { $topEntry[0].Key } else { "none" }) + " count=" + $max)
        $counts.GetEnumerator() | Sort-Object Value -Descending | ForEach-Object { Write-Output ("  " + $_.Key + "=" + $_.Value) }
    }
    "review" {
        if (-not $Scene) { Fail "missing -Scene (开场/搭讪/网聊/邀约/约会/收尾/关系/心态/其他)" }
        $allowed = @("开场", "搭讪", "网聊", "邀约", "约会", "收尾", "关系", "心态", "其他")
        if ($allowed -notcontains $Scene) { Fail ("invalid -Scene: " + $Scene + " (allowed: " + ($allowed -join "/") + ")") }
        if (-not $Did) { Fail "missing -Did" }
        if (-not $Outcome) { Fail "missing -Outcome" }
        if ($Score -lt 1 -or $Score -gt 5) { Fail "missing or invalid -Score (1-5)" }
        if ($Due -and -not (Test-DateText $Due)) { Fail "invalid -Due (yyyy-MM-dd)" }
        AssertPrivate $Did "Did"
        AssertPrivate $Reaction "Reaction"
        AssertPrivate $Outcome "Outcome"
        AssertPrivate $Next "Next"
        AssertPrivate $Task "Task"
        AssertPrivate $TargetCode "TargetCode"
        AssertPrivate $TargetLabel "TargetLabel"
        AssertPrivate $TargetNext "TargetNext"
        if ($TargetCode) {
            $targetScript = Join-Path $PSScriptRoot "profile.ps1"
            $targetPath = Join-Path $TargetsRoot ($TargetCode + ".md")
            if ($TargetInfo -and $TargetInfo -ne "聊天记录" -and $TargetInfo -ne "互动记录" -and $TargetInfo -ne "女生特征") {
                Fail ("unsupported target info for review: " + $TargetInfo + "; use 聊天记录/互动记录 or target code a_1")
            }
            if (-not (Test-Path $targetPath)) {
                if ($TargetStage) {
                    $createArgs = @("create", "-Root", $TargetsRoot, "-Code", $TargetCode, "-Stage", $TargetStage, "-Next", $TargetNext, "-NoSync")
                    if ($UserId) { $createArgs += @("-UserId", $UserId) }
                    & powershell -NoProfile -ExecutionPolicy Bypass -File $targetScript @createArgs
                    if ($LASTEXITCODE -ne 0) { Fail ("target create failed: " + $TargetCode) }
                } else {
                    Fail ("target not found: " + $TargetCode + "; create it first or pass -TargetStage to create from review")
                }
            }
        }
        EnsureTrainingRoot
        $reviewSkill = $Skill
        if (-not $reviewSkill) {
            if ($sceneSkillMap.ContainsKey($Scene)) { $reviewSkill = $sceneSkillMap[$Scene] }
            elseif ($RootCause -and $rootSkillMap.ContainsKey($RootCause)) { $reviewSkill = $rootSkillMap[$RootCause] }
        }
        $evidenceTypeVal = if ($EvidenceType) { $EvidenceType } else { "未标注" }
        $recallVal = if ($Recall) { $Recall } else { "none" }
        $obj = [ordered]@{
            ts = (NowStamp)
            user_id = $UserId
            track = $Track
            week = $Week
            phase = $Phase
            task = $Task
            scene = $Scene
            did = $Did
            reaction = $Reaction
            outcome = $Outcome
            score = $Score
            mood = $Mood
            level = $Level
            root_cause = $RootCause
            correction = $Correction
            drill = $Drill
            skill = $reviewSkill
            evidence_type = $evidenceTypeVal
            recall = $recallVal
            target_code = $TargetCode
            target_label = $TargetLabel
            target_info = $TargetInfo
            evidence = $Evidence
            next = $Next
            note = $Note
        }
        $line = ($obj | ConvertTo-Json -Compress) + "`n"
        [System.IO.File]::AppendAllText($ReviewFile, $line, (New-Object System.Text.UTF8Encoding($false)))
        if ($CommitId) { Close-Commitment $CommitId $CommitStatus $Note }
        if ($Next) { $null = Add-Commitment $Next $Due $reviewSkill $TargetCode "" }
        $st = Update-TrainingState ([pscustomobject]$obj)
        if ($TargetCode) {
            $noteParts = @("训练复盘", $Scene, $Did, "结果：" + $Outcome, "自评 " + $Score + "/5")
            if ($Reaction) { $noteParts += ("可见反应：" + $Reaction) }
            if ($RootCause) { $noteParts += ("根因：" + $RootCause) }
            $targetArgs = @("update", "-Root", $TargetsRoot, "-Code", $TargetCode, "-Note", ($noteParts -join "；"), "-Result", $Outcome, "-NoSync")
            if ($UserId) { $targetArgs += @("-UserId", $UserId) }
            if ($TargetStage) { $targetArgs += @("-Stage", $TargetStage) }
            if ($TargetNext) { $targetArgs += @("-Next", $TargetNext) }
            if ($TargetInterest -ge 1 -and $TargetInterest -le 5) { $targetArgs += @("-Interest", [string]$TargetInterest) }
            & powershell -NoProfile -ExecutionPolicy Bypass -File $targetScript @targetArgs
            if ($LASTEXITCODE -ne 0) {
                Write-Output ("WARN review saved but target update failed: " + $TargetCode)
            } else {
                Write-Output ("OK target linked " + $TargetCode)
            }
        }
        Write-Output ("OK review " + $ReviewFile + " count=" + $st.review_count + " trend=" + $st.trend + " skill=" + $(if ($reviewSkill) { $reviewSkill } else { "none" }))
    }
    "review-list" {
        $reviews = @(Read-Reviews)
        if ($reviews.Count -eq 0) { Write-Output "reviews=0"; break }
        $take = if ($Top -gt 0) { $Top } else { 10 }
        $sel = @($reviews | Select-Object -Last $take)
        Write-Output ("reviews=" + $reviews.Count + " showing=" + $sel.Count)
        foreach ($r in $sel) {
            $line = "  " + $r.ts + " | " + $r.scene + " | score=" + $r.score
            if ($r.task) { $line += " | task=" + $r.task }
            if ($r.outcome) { $line += " | " + $r.outcome }
            if ($r.target_code) { $line += " | target=" + $r.target_code }
            if ($r.root_cause) { $line += " | root=" + $r.root_cause }
            if ($r.correction) { $line += " | correction=" + $r.correction }
            if ($r.next) { $line += " | next=" + $r.next }
            Write-Output $line
        }
    }
    "status" {
        $s = $null
        if (Test-Path $StateFile) {
            try { $s = [System.IO.File]::ReadAllText($StateFile, [System.Text.Encoding]::UTF8) | ConvertFrom-Json }
            catch { Fail "training state invalid" }
        }
        if ($null -eq $s) {
            Write-Output "training=0"
        } else {
            Write-Output ("training=" + $s.review_count + " track=" + $s.track + " week=" + $s.week + " phase=" + $s.phase)
            Write-Output ("  last=" + $s.last_review + " scene=" + $s.last_scene + " score=" + $s.last_score)
            Write-Output ("  avg_last5=" + $s.avg_last5 + " avg_prev5=" + $s.avg_prev5 + " trend=" + $s.trend)
            Write-Output ("  blocked=" + $s.blocked + " top=" + $s.top_blocked_scene + " ready_advance=" + $s.ready_advance + " stale_days=" + $s.stale_days)
            Write-Output ("  level=" + $s.level + " root=" + $s.root_cause + " drill=" + $s.drill)
            Write-Output ("  correction=" + $s.correction)
            if (Test-Path $AssessmentFile) {
                try {
                    $a = [System.IO.File]::ReadAllText($AssessmentFile, [System.Text.Encoding]::UTF8) | ConvertFrom-Json
                    $hours = if ($null -ne $a.weekly_hours) { [string]$a.weekly_hours } else { "未知" }
                    Write-Output ("  weekly_hours=" + $hours + " field=" + $a.field_conditions)
                    Write-Output ("  goal=" + $a.goal)
                    Write-Output ("  strengths=" + $a.strengths)
                    Write-Output ("  constraints=" + $a.constraints)
                    Write-Output ("  preference=" + $a.preference)
                } catch { Write-Output "  assessment=invalid" }
            }
            Write-Output ("  next=" + $s.next_action)
        }
        $reviews = @(Read-Reviews)
        $assessment = $null
        if (Test-Path $AssessmentFile) {
            try { $assessment = [System.IO.File]::ReadAllText($AssessmentFile, [System.Text.Encoding]::UTF8) | ConvertFrom-Json } catch { $assessment = $null }
        }
        $skillState = Get-SkillState $reviews $assessment
        Write-SkillCache $skillState
        Write-Output (Render-SkillMap $skillState)
        $skillDue = @(Get-SkillDue $skillState)
        if ($skillDue.Count -gt 0) { Write-Output ("  skill_review_due=" + ($skillDue -join ",")) }
        $cs = Get-CommitmentSummary
        Write-Output ("  commitments pending=" + $cs.pending + " overdue=" + $cs.overdue)
        foreach ($it in @($cs.items | Where-Object { $_.status -in @("pending", "overdue") } | Select-Object -First 3)) {
            Write-Output ("  - " + $it.id + " | " + $it.status + " | due " + $it.due + " | " + $it.action)
        }
    }
    "assessment" {
        if ($Level -eq "") { Fail "missing -Level L0-L5" }
        if (-not $Evidence) { Fail "missing -Evidence (recent behavior or explicitly self-reported evidence)" }
        AssertPrivate $Evidence "Evidence"
        AssertPrivate $Next "Next"
        AssertPrivate $Goal "Goal"
        AssertPrivate $Strengths "Strengths"
        AssertPrivate $Constraints "Constraints"
        AssertPrivate $Preference "Preference"
        EnsureTrainingRoot
        $old = $null
        if (Test-Path $AssessmentFile) {
            try { $old = [System.IO.File]::ReadAllText($AssessmentFile, [System.Text.Encoding]::UTF8) | ConvertFrom-Json } catch { $old = $null }
        }
        $hoursValue = $null
        $hoursKnown = $false
        if ($WeeklyHours -ge 0) {
            $hoursValue = [int]$WeeklyHours
            $hoursKnown = $true
        } elseif ($old -and ($old.PSObject.Properties.Name -contains "weekly_hours_known") -and $old.weekly_hours_known -eq $true) {
            $hoursValue = [int]$old.weekly_hours
            $hoursKnown = $true
        } elseif ($old -and $null -ne $old.weekly_hours -and [int]$old.weekly_hours -gt 0) {
            # Legacy assessments used 0 as the default for "not asked"; positive values were explicit.
            $hoursValue = [int]$old.weekly_hours
            $hoursKnown = $true
        }
        $skillLevelObj = [ordered]@{}
        if ($SkillLevels) {
            foreach ($part in ($SkillLevels -split ",")) {
                if ($part -match '^\s*([a-z]+)\s*=\s*([0-5])\s*$') {
                    $sk = $Matches[1]
                    $sv = [int]$Matches[2]
                    if ($skillKeys -contains $sk) { $skillLevelObj[$sk] = $sv }
                }
            }
        } elseif ($old -and $old.skill_levels) {
            $oldLevels = $old.skill_levels
            foreach ($sk in $skillKeys) {
                $v = $null
                try { $v = $oldLevels.$sk } catch { $v = $null }
                if ($null -eq $v -and ($oldLevels -is [System.Collections.IDictionary]) -and $oldLevels.Contains($sk)) { $v = $oldLevels[$sk] }
                if ($null -ne $v -and ([string]$v) -match '^\d$') { $skillLevelObj[$sk] = [int]$v }
            }
        }
        $obj = [ordered]@{
            schema = "training-assessment-v2"
            user_id = $UserId
            level = $Level
            skill_levels = $skillLevelObj
            evidence = $Evidence
            weekly_hours = $hoursValue
            weekly_hours_known = $hoursKnown
            field_conditions = $(if ($FieldConditions) { $FieldConditions } elseif ($old -and $old.field_conditions) { [string]$old.field_conditions } else { "" })
            goal = $(if ($Goal) { $Goal } elseif ($old -and $old.goal) { [string]$old.goal } else { "" })
            strengths = $(if ($Strengths) { $Strengths } elseif ($old -and $old.strengths) { [string]$old.strengths } else { "" })
            constraints = $(if ($Constraints) { $Constraints } elseif ($old -and $old.constraints) { [string]$old.constraints } else { "" })
            preference = $(if ($Preference) { $Preference } elseif ($old -and $old.preference) { [string]$old.preference } else { "" })
            bottleneck = $(if ($RootCause) { $RootCause } elseif ($old -and $old.bottleneck) { [string]$old.bottleneck } else { "待定" })
            track = $(if ($Track) { $Track } elseif ($old -and $old.track) { [string]$old.track } else { "" })
            week = $(if ($Week -gt 0) { $Week } elseif ($old -and $old.week) { [int]$old.week } else { 1 })
            phase = $(if ($Phase) { $Phase } elseif ($old -and $old.phase) { [string]$old.phase } else { "能力评估" })
            next = $(if ($Next) { $Next } elseif ($old -and $old.next) { [string]$old.next } else { "" })
            updated = (NowStamp)
        }
        [System.IO.File]::WriteAllText($AssessmentFile, ($obj | ConvertTo-Json -Depth 4), (New-Object System.Text.UTF8Encoding($false)))
        if (-not $Track -and $obj.track) { $Track = [string]$obj.track }
        if ($Week -le 0 -and $obj.week) { $Week = [int]$obj.week }
        if (-not $Phase -and $obj.phase) { $Phase = [string]$obj.phase }
        $reviews = @(Read-Reviews)
        if ($reviews.Count -gt 0) {
            $last = $reviews[-1]
            $null = Update-TrainingState $last $obj ([string]$obj.next)
        } else {
            $enc = New-Object System.Text.UTF8Encoding($false)
            $initial = [ordered]@{
                schema = "training-state-v1"
                level = $Level
                root_cause = $obj.bottleneck
                correction = ""
                drill = ""
                track = $(if ($obj.track) { [string]$obj.track } else { "待选择" })
                week = [int]$obj.week
                phase = [string]$obj.phase
                review_count = 0
                last_review = ""
                last_scene = ""
                last_score = 0
                avg_last5 = 0
                avg_prev5 = 0
                trend = "insufficient"
                top_blocked_scene = ""
                blocked = $false
                ready_advance = $false
                stale_days = 0
                next_action = [string]$obj.next
                updated = (NowStamp)
            }
            [System.IO.File]::WriteAllText($StateFile, ($initial | ConvertTo-Json -Depth 4), $enc)
            $md = "# 训练状态" + [Environment]::NewLine + [Environment]::NewLine
            $md += "- 能力级别：" + $Level + "（仅当前证据下的起点，不是永久标签）" + [Environment]::NewLine
            $md += "- 主根因：" + $obj.bottleneck + [Environment]::NewLine
            $md += "- 路径/周次：" + $initial.track + " / 第" + $initial.week + "周（" + $initial.phase + "）" + [Environment]::NewLine
            $md += "- 复盘条数：0" + [Environment]::NewLine
            $md += "- 下一步：" + $(if ($obj.next) { $obj.next } else { "制定一个 7 天小任务" }) + [Environment]::NewLine
            [System.IO.File]::WriteAllText($StateMdFile, $md, $enc)
        }
        Write-Output ("OK assessment level=" + $Level + " file=" + $AssessmentFile)
        $freshSkillState = Get-SkillState $reviews $obj
        Write-SkillCache $freshSkillState
        Write-Output (Render-SkillMap $freshSkillState)
    }
    "rebuild-state" {
        $reviews = @(Read-Reviews)
        if ($reviews.Count -eq 0) {
            if (Test-Path $StateFile) { Write-Output "OK rebuild-state reviews=0 existing state retained"; break }
            $empty = [pscustomobject]@{ ts = ""; scene = ""; score = 0; next = "" }
            $null = Update-TrainingState $empty
        } else {
            $last = $reviews[-1]
            $null = Update-TrainingState $last
        }
        Write-Output ("OK rebuild-state reviews=" + $reviews.Count + " file=" + $StateFile + " skills=" + $skillKeys.Count)
    }
    "skillmap" {
        $reviews = @(Read-Reviews)
        $assessment = $null
        if (Test-Path $AssessmentFile) {
            try { $assessment = [System.IO.File]::ReadAllText($AssessmentFile, [System.Text.Encoding]::UTF8) | ConvertFrom-Json } catch { $assessment = $null }
        }
        $skillState = Get-SkillState $reviews $assessment
        Write-SkillCache $skillState
        if ($Json) { Write-Output ($skillState | ConvertTo-Json -Depth 6 -Compress) }
        else { Write-Output (Render-SkillMap $skillState) }
    }
    "commitment" {
        $sub = $CommitAction
        if (-not $sub) { $sub = "list" }
        switch ($sub) {
            "add" {
                if (-not $ActionText) { Fail "missing -ActionText" }
                AssertPrivate $ActionText "ActionText"
                if ($Due -and -not (Test-DateText $Due)) { Fail "invalid -Due (yyyy-MM-dd)" }
                $newId = Add-Commitment $ActionText $Due $Skill $TargetCode $Note
                $dueText = if ($Due) { $Due } else { (Get-Date).AddDays(7).ToString("yyyy-MM-dd") }
                Write-Output ("OK commitment add " + $newId + " due=" + $dueText)
            }
            "list" {
                $cs = Get-CommitmentSummary
                $all = @($cs.items)
                Write-Output ("commitments total=" + $all.Count + " pending=" + $cs.pending + " overdue=" + $cs.overdue)
                foreach ($it in $all) {
                    Write-Output ("  " + $it.id + " | " + $it.status + " | due " + $it.due + " | " + $it.action)
                }
            }
            "close" {
                if (-not $CommitId) { Fail "missing -CommitId" }
                $status = if ($CommitStatus) { $CommitStatus } else { "done" }
                if ($status -eq "pending") { Fail "close status cannot be pending" }
                Close-Commitment $CommitId $status $Note
                Write-Output ("OK commitment close " + $CommitId + " status=" + $status)
            }
            "cancel" {
                if (-not $CommitId) { Fail "missing -CommitId" }
                Close-Commitment $CommitId "cancelled" $Note
                Write-Output ("OK commitment cancel " + $CommitId)
            }
            default { Fail ("unknown commitment action: " + $sub) }
        }
    }
    default { Fail "unknown action" }
}
Complete-SelfWrite
