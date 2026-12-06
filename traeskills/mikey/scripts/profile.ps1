param(
    [Parameter(Position = 0)]
    [ValidateSet("init", "use-user", "create", "read", "update", "list", "timeline", "trend", "archive", "resolve", "boot", "log", "recall", "state", "snapshot", "runlog")]
    [string]$Action = "list",
    [string]$Code,
    [ValidatePattern('^[A-Za-z0-9_-]{1,32}$')][string]$UserId = "",
    [string]$Label,
    [string]$Aliases,
    [string]$Portrait,
    [string]$Info,
    [string]$Value,
    [string]$Stage,
    [string]$Signal,
    [string]$Boundary,
    [string]$Last,
    [string]$Next,
    [int]$Interest = -1,
    [string]$Note,
    [string]$Result,
    [string]$Mention,
    [ValidateSet("verdict_given", "action_set", "outcome", "note")]
    [string]$Type,
    [string]$Query,
    [int]$Top = 3,
    [ValidateSet("all", "teaching")]
    [string]$Domain = "all",
    [switch]$Quick,
    [string]$Intent,
    [string]$Gate,
    [string]$Mode,
    [int]$LatencyMs = -1,
    [string]$Files,
    [string]$Root,
    [switch]$Force,
    [switch]$Offline,
    [switch]$NoSync,
    [switch]$Json
)

$ErrorActionPreference = "Stop"

$naturalRoot = if ($env:MIKEY_FLOW_ROOT) { [string]$env:MIKEY_FLOW_ROOT } else { Join-Path $env:USERPROFILE ".natural-flow" }
$userConfigPath = Join-Path $naturalRoot "current-user.json"
$TargetKey = $Code
$TargetLabel = $Label
if (-not $Code -and $Mention) { $Code = $Mention; $TargetKey = $Mention }
$InfoCategory = $Info
$legacyInfoCategories = @("女生特征", "基本资料", "聊天记录", "互动记录", "关系进展", "边界", "偏好", "下一步")
if ($Code -match '^(.+)_(\d{1,3})(?:_(.*))?$') {
    $keyUser = $Matches[1]
    $seq = [int]$Matches[2]
    $suffix = $Matches[3]
    if ($UserId -and $UserId -ne $keyUser) { Write-Output ("FAIL user mismatch: " + $Code + " belongs to " + $keyUser + ", current user is " + $UserId); exit 1 }
    $UserId = $keyUser
    $Code = $keyUser + "_" + $seq
    if ($suffix) {
        if ($legacyInfoCategories -contains $suffix) {
            if ($InfoCategory -and $InfoCategory -ne $suffix) { Write-Output ("FAIL conflicting info category: " + $suffix + " vs " + $InfoCategory); exit 1 }
            $InfoCategory = $suffix
        } else {
            if ($TargetLabel -and $TargetLabel -ne $suffix) { Write-Output ("FAIL conflicting label: " + $suffix + " vs " + $TargetLabel); exit 1 }
            $TargetLabel = $suffix
        }
    }
}
if ($Info -and $InfoCategory -and $Info -ne $InfoCategory) { Write-Output ("FAIL conflicting -Info and info key: " + $Info + " vs " + $InfoCategory); exit 1 }
if (-not $UserId -and -not $PSBoundParameters.ContainsKey('Root')) {
    if (Test-Path $userConfigPath) {
        try { $UserId = [string]([System.IO.File]::ReadAllText($userConfigPath, [System.Text.Encoding]::UTF8) | ConvertFrom-Json).current_user } catch { $UserId = "" }
    }
}
$userRoot = ""
if ($UserId) { $userRoot = Join-Path $naturalRoot "users\$UserId" }
if (-not $Root -or $Root.Trim() -eq "") {
    if ($UserId) { $Root = Join-Path $userRoot "targets" }
    else { $Root = Join-Path $naturalRoot "targets" }
}
$IndexPath = Join-Path $Root "_index.md"
$TemplatePath = Join-Path $Root "_template.md"
$StateDir = Join-Path $Root "_state"
if ($UserId -and -not $PSBoundParameters.ContainsKey('Root')) {
    $EventPath = Join-Path $userRoot "events.jsonl"
    $SelfPath = Join-Path $userRoot "self\self.md"
} else {
    $EventPath = Join-Path (Split-Path $Root -Parent) "events.jsonl"
    $SelfPath = Join-Path (Split-Path $Root -Parent) "self\self.md"
}

function Fail([string]$msg) {
    Write-Output ("FAIL " + $msg)
    exit 1
}
. (Join-Path $PSScriptRoot "sync_bridge.ps1")
$writeActions = @("create", "update", "archive", "log", "state", "snapshot")
if ($Action -ne "use-user") {
    Invoke-ProfileSync -FlowRoot $naturalRoot -Phase $(if ($writeActions -contains $Action) { "before-write" } else { "read" }) -UserId $UserId -EffectiveRoot $Root -Offline:$Offline | Out-Null
}
function Complete-ProfileWrite {
    if ($writeActions -contains $Action -or $Action -eq "use-user") {
        Invoke-ProfileSync -FlowRoot $naturalRoot -Phase "after-write" -UserId $UserId -EffectiveRoot $Root -Offline:$Offline | Out-Null
    }
}

if ($UserId -and $UserId -notmatch '^[A-Za-z0-9_-]{1,32}$') { Write-Output "FAIL invalid -UserId"; exit 1 }
if ($InfoCategory -and $InfoCategory -notmatch '^[\p{L}\p{N}_-]{1,24}$') { Write-Output ("FAIL invalid info category: " + $InfoCategory); exit 1 }
if ($TargetLabel) {
    $TargetLabel = $TargetLabel.Trim()
    if ($TargetLabel.Length -gt 80) { Write-Output "FAIL label too long (max 80 chars)"; exit 1 }
    if ($TargetLabel -match '[\x00-\x1F\x7F]') { Write-Output "FAIL label must be one line without control characters"; exit 1 }
    if ($TargetLabel -match '[\\:*?"<>|]') { Write-Output "FAIL label contains unsupported characters: \\ : * ? `" < > |"; exit 1 }
    if ($TargetLabel.StartsWith("[")) { Write-Output "FAIL label cannot start with [; use aliases for list values"; exit 1 }
}
if ($UserId -and $Code -match '^(.+)_\d{1,3}$' -and $Matches[1] -ne $UserId) { Write-Output ("FAIL user mismatch: " + $Code + " cannot belong to " + $UserId); exit 1 }
if ($UserId -and $Mention -and $Mention -ne $Code -and $Mention -match '^(.+)_\d{1,3}_.+$' -and $Matches[1] -ne $UserId) { Write-Output ("FAIL user mismatch: " + $Mention + " belongs to " + $Matches[1] + ", current user is " + $UserId); exit 1 }

function Today() { return (Get-Date -Format "yyyy-MM-dd") }
function NowStamp() { return (Get-Date -Format "yyyy-MM-dd HH:mm") }

function AssertPrivate([string]$v, [string]$field) {
    if (-not $v) { return }
    if ($v -match '1[3-9]\d{9}') { Fail ("privacy: phone number not allowed in " + $field) }
    if ($v -match '[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}') { Fail ("privacy: email not allowed in " + $field) }
    if ($v -match 'wxid_|微信号|微信[:：]|[vV][xX]') { Fail ("privacy: wechat id not allowed in " + $field) }
    if ($v -match '真名|实名') { Fail ("privacy: real name marker not allowed in " + $field) }
}

function SafeCode([string]$c) {
    if (-not $c -or $c.Trim() -eq "") { Fail "missing -Code" }
    if ($c -match '[\\/:*?"<>|]' -or $c -match '\.\.') { Fail "invalid -Code: no path separators or .." }
    AssertPrivate $c "Code"
    if ($c -notmatch '^[\p{L}\p{N}_-]{1,64}$') { Fail "invalid -Code: use 1-64 letters, digits, Chinese characters, underscores or hyphens" }
    return $c.Trim()
}

function Get-InfoHeading([string]$category) {
    if (-not $category -or $category -eq "女生特征" -or $category -eq "基本资料") { return "女生特征" }
    if ($category -eq "互动记录") { return "时间线" }
    return $category
}

function Get-InfoText($rp, [string]$category) {
    $heading = Get-InfoHeading $category
    $lines = @()
    $inSection = $false
    foreach ($l in $rp.body) {
        if ($l.StartsWith("## ")) {
            if ($inSection) { break }
            if ($l.Trim() -eq ("## " + $heading)) { $inSection = $true; continue }
        }
        if ($inSection) { $lines += $l }
    }
    return ($lines -join "`n").Trim()
}

function Set-InfoValue($rp, [string]$category, [string]$value) {
    $heading = Get-InfoHeading $category
    if ($heading -eq "时间线") { Fail "互动记录只能通过 -Note 追加，不能用 -Value 覆盖时间线" }
    $body = Set-Section $rp.body $heading $value
    return $body
}

function EnsureRoot {
    if (-not (Test-Path $Root)) { New-Item -ItemType Directory -Path $Root -Force | Out-Null }
}

function StageList {
    $p = Join-Path $PSScriptRoot "..\references\profile_stages.json"
    if (Test-Path $p) {
        try {
            $j = [System.IO.File]::ReadAllText($p, [System.Text.Encoding]::UTF8) | ConvertFrom-Json
            $names = @($j.stages | ForEach-Object { $_.name })
            if ($names.Count -gt 0) { return $names }
        } catch { }
    }
    return @("初识未联系", "开场破冰", "建立好感", "关系升温", "邀约见面", "约会实战", "亲密升级", "确立关系", "长期关系", "降温结束")
}

function AssertStage([string]$s) {
    if (-not $s) { return }
    $list = StageList
    if ($list -notcontains $s) { Fail ("invalid stage: " + $s + " (allowed: " + ($list -join "/") + ")") }
}

function Get-Field([string[]]$lines, [string]$key) {
    $prefix = $key + ":"
    foreach ($l in $lines) {
        if ($l.StartsWith($prefix)) {
            $v = $l.Substring($prefix.Length).Trim()
            if ($v.StartsWith("[") -and $v.EndsWith("]")) {
                $inner = $v.Substring(1, $v.Length - 2).Trim()
                if ($inner -eq "") { return @() }
                return @($inner -split "," | ForEach-Object { $_.Trim() })
            }
            return $v
        }
    }
    return $null
}

function Set-Field([string[]]$lines, [string]$key, [string]$value) {
    $prefix = $key + ":"
    for ($i = 0; $i -lt $lines.Count; $i++) {
        if ($lines[$i].StartsWith($prefix)) {
            $lines[$i] = $prefix + " " + $value
            return $lines
        }
    }
    return $lines + ($prefix + " " + $value)
}

function Split-Profile([string]$text) {
    $nl = "`n"
    $arr = @($text -split "\r?\n")
    $fm = @()
    $body = @()
    if ($arr.Count -gt 0 -and $arr[0].Trim() -eq "---") {
        $end = -1
        for ($i = 1; $i -lt $arr.Count; $i++) {
            if ($arr[$i].Trim() -eq "---") { $end = $i; break }
        }
        if ($end -gt 0) {
            if ($end -gt 1) { $fm = @($arr[1..($end-1)]) }
            if ($end + 1 -lt $arr.Count) { $body = @($arr[($end+1)..($arr.Count-1)]) }
            return @{ fm = $fm; body = $body; hasFm = $true }
        }
    }
    return @{ fm = @(); body = $arr; hasFm = $false }
}

function New-ProfileText([string]$c) {
    $nl = "`n"
    $stage = if ($Stage) { $Stage } else { "初识未联系" }
    AssertStage $stage
    $interest = if ($Interest -ge 1 -and $Interest -le 5) { $Interest } else { 3 }
    $aliasVal = if ($Aliases) { "[" + $Aliases + "]" } else { "[]" }
    $boundVal = if ($Boundary) { "[" + $Boundary + "]" } else { "[]" }
    $portrait = if ($Portrait) { $Portrait } else { "TBD" }
    $lastVal = if ($Last) { $Last } else { "" }
    $nextVal = if ($Next) { $Next } else { "" }
    $t = @()
    $t += "---"
    $t += ("code: " + $c)
    if ($UserId) { $t += ("user_id: " + $UserId) }
    if ($UserId -and $c -match ('^' + [regex]::Escape($UserId) + '_(\d{1,3})$')) { $t += ("target_seq: " + [int]$Matches[1]) }
    $t += ("display_label: " + $(if ($TargetLabel) { $TargetLabel } else { "" }))
    $t += ("aliases: " + $aliasVal)
    $t += ("stage: " + $stage)
    $t += ("stage_since: " + (Today))
    $t += ("interest: " + $interest)
    $t += "interest_trend: unknown"
    $t += "source_tier: user_report"
    $t += ("boundaries: " + $boundVal)
    $t += ("last_contact: " + $lastVal)
    $t += ("next_action: " + $nextVal)
    $t += ("updated: " + (NowStamp))
    $t += "---"
    $t += "## 女生特征"
    $t += $portrait
    $t += ""
    $t += "## 时间线"
    return (($t -join $nl) + $nl)
}

function Get-NextTargetCode {
    if (-not $UserId) { Fail "auto target numbering needs -UserId, e.g. -UserId Richard" }
    $max = 0
    if (Test-Path -LiteralPath $Root) {
        foreach ($f in @(Get-ChildItem -LiteralPath $Root -File -Filter *.md -ErrorAction SilentlyContinue)) {
            if ($f.BaseName -match ('^' + [regex]::Escape($UserId) + '_(\d{1,3})$')) { $max = [Math]::Max($max, [int]$Matches[1]) }
        }
    }
    $archiveRoot = Join-Path $Root "_archive"
    if (Test-Path -LiteralPath $archiveRoot) {
        foreach ($f in @(Get-ChildItem -LiteralPath $archiveRoot -File -Filter *.md -ErrorAction SilentlyContinue)) {
            if ($f.BaseName -match ('^' + [regex]::Escape($UserId) + '_(\d{1,3})$')) { $max = [Math]::Max($max, [int]$Matches[1]) }
        }
    }
    return ($UserId + "_" + ($max + 1))
}
function Get-TargetDisplay($c, $rp) {
    $label = Get-Field $rp.fm "display_label"
    if (-not $label) {
        $aliases = @(Get-Field $rp.fm "aliases")
        if ($aliases.Count -gt 0 -and $aliases[0]) { $label = $aliases[0] }
    }
    if (-not $label -or $label -eq $c) { return $c }
    if ($label.StartsWith($c + "_")) { return $label }
    return ($c + "_" + $label)
}

function Read-Profile([string]$path) {
    if (-not $path) { throw "Read-Profile requires a non-empty path" }
    $text = [System.IO.File]::ReadAllText($path, [System.Text.Encoding]::UTF8)
    $sp = Split-Profile $text
    if ($UserId -and $sp.hasFm) {
        $ownerLine = @($sp.fm | Where-Object { $_.StartsWith("user_id:") } | Select-Object -First 1)
        if ($ownerLine.Count -gt 0) {
            $owner = ($ownerLine[0].Substring("user_id:".Length)).Trim()
            if ($owner -and $owner -ne $UserId) { Fail ("user mismatch: " + $path + " belongs to " + $owner + ", current user is " + $UserId) }
        }
    }
    if (-not $sp.hasFm) {
        $text = Migrate-V1 $path $text
        $sp = Split-Profile $text
    }
    return @{ text = $text; fm = $sp.fm; body = $sp.body; path = $path }
}

function Migrate-V1([string]$path, [string]$text) {
    $lines = @($text -split "\r?\n")
    $map = @{}
    foreach ($l in $lines) {
        if ($l -match '^-\s*([A-Za-z]+):\s*(.*)$') { $map[$Matches[1]] = $Matches[2].Trim() }
    }
    $c = if ($map.ContainsKey("Code")) { $map["Code"] } else { [System.IO.Path]::GetFileNameWithoutExtension($path) }
    $stage = if ($map.ContainsKey("Stage") -and $map["Stage"] -ne "TBD") { $map["Stage"] } else { "初识未联系" }
    $updated = if ($map.ContainsKey("Updated")) { $map["Updated"] } else { NowStamp }
    $portrait = if ($map.ContainsKey("Portrait")) { $map["Portrait"] } else { "TBD" }
    $lastVal = if ($map.ContainsKey("Last")) { $map["Last"] } else { "" }
    $nextVal = if ($map.ContainsKey("Next")) { $map["Next"] } else { "" }
    $bound = if ($map.ContainsKey("Boundary") -and $map["Boundary"] -ne "TBD") { "[" + $map["Boundary"] + "]" } else { "[]" }
    $nl = "`n"
    $t = @()
    $t += "---"
    $t += ("code: " + $c)
    if ($UserId) { $t += ("user_id: " + $UserId) }
    $t += "aliases: []"
    $t += ("stage: " + $stage)
    $t += ("stage_since: " + $updated)
    $t += "interest: unknown"
    $t += "interest_trend: unknown"
    $t += "source_tier: user_report"
    $t += ("boundaries: " + $bound)
    $t += ("last_contact: " + $lastVal)
    $t += ("next_action: " + $nextVal)
    $t += ("updated: " + $updated)
    $t += "---"
    $t += "## 女生特征"
    $t += $portrait
    $t += ""
    $t += "## 时间线"
    if ($lastVal) { $t += ("- " + $updated.Substring(0, [Math]::Min(10, $updated.Length)) + " | " + $lastVal) }
    $out = ($t -join $nl) + $nl
    [System.IO.File]::WriteAllText($path, $out, (New-Object System.Text.UTF8Encoding($false)))
    return $out
}

function Write-Profile([string]$path, [string[]]$fm, [string[]]$body) {
    $nl = "`n"
    $fm = Set-Field $fm "updated" (NowStamp)
    $text = "---" + $nl + (($fm -join $nl)) + $nl + "---" + $nl + ($body -join $nl)
    if (-not $text.EndsWith($nl)) { $text += $nl }
    [System.IO.File]::WriteAllText($path, $text, (New-Object System.Text.UTF8Encoding($false)))
}

function Compute-Trend([string[]]$body) {
    $vals = @()
    foreach ($l in $body) {
        if ($l -match '兴趣\s*([0-9]|unknown)\s*(?:→|->)\s*([0-9]|unknown)') {
            $to = $Matches[2]
            if ($to -match '^\d$') { $vals += [int]$to }
            if ($vals.Count -ge 3) { break }
        }
    }
    if ($vals.Count -lt 2) { return "unknown" }
    $newest = $vals[0]
    $oldest = $vals[$vals.Count - 1]
    if ($newest -gt $oldest) { return "up" }
    if ($newest -lt $oldest) { return "down" }
    return "flat"
}

function Sync-Index {
    EnsureRoot
    $profileFiles = @(Get-ChildItem $Root -File -Filter *.md | Where-Object { $_.Name -notin @("_index.md", "_template.md") } | Sort-Object LastWriteTime -Descending)
    $nl = "`n"
    $lines = @()
    $lines += "# 目标对象总览"
    $lines += ""
    $lines += "| 代号 / 信息键前缀 | 阶段 | 兴趣 | 趋势 | 最近互动 | 下一步 | 更新 |"
    $lines += "|---|---|---|---|---|---|---|"
    foreach ($f in $profileFiles) {
        $rp = Read-Profile $f.FullName
        $c = Get-Field $rp.fm "code"
        $c = Get-TargetDisplay $c $rp
        $st = Get-Field $rp.fm "stage"
        $it = Get-Field $rp.fm "interest"
        $tr = Get-Field $rp.fm "interest_trend"
        $lc = Get-Field $rp.fm "last_contact"
        $na = Get-Field $rp.fm "next_action"
        $up = Get-Field $rp.fm "updated"
        $lines += ("| " + $c + " | " + $st + " | " + $it + " | " + $tr + " | " + $lc + " | " + $na + " | " + $up + " |")
    }
    [System.IO.File]::WriteAllText($IndexPath, (($lines -join $nl) + $nl), (New-Object System.Text.UTF8Encoding($false)))
    return $profileFiles.Count
}

function Write-Template {
    $nl = "`n"
    $t = @()
    $t += "---"
    $t += "code: <代号>"
    $t += "user_id: <用户代号，可留空>"
    $t += "aliases: []"
    $t += "stage: 初识未联系"
    $t += ("stage_since: " + (Today))
    $t += "interest: 3"
    $t += "interest_trend: unknown"
    $t += "source_tier: user_report"
    $t += "boundaries: []"
    $t += "last_contact: "
    $t += "next_action: "
    $t += ("updated: " + (NowStamp))
    $t += "---"
    $t += "## 女生特征"
    $t += "TBD"
    $t += ""
    $t += "## 时间线"
    [System.IO.File]::WriteAllText($TemplatePath, (($t -join $nl) + $nl), (New-Object System.Text.UTF8Encoding($false)))
}

function Add-Timeline([string[]]$body, [string]$line) {
    $out = @()
    $inserted = $false
    foreach ($l in $body) {
        if ($l.Trim() -eq "## 时间线") {
            $out += $l
            $out += $line
            $inserted = $true
            continue
        }
        $out += $l
    }
    if (-not $inserted) { $out += "## 时间线"; $out += $line }
    return $out
}

function Set-Section([string[]]$body, [string]$heading, [string]$value) {
    $out = @()
    $skip = $false
    $done = $false
    foreach ($l in $body) {
        if ($l.Trim() -eq ("## " + $heading)) {
            $out += $l
            if ($value) { $out += $value }
            $skip = $true
            $done = $true
            continue
        }
        if ($skip -and $l.StartsWith("## ")) { $skip = $false }
        if ($skip) { continue }
        $out += $l
    }
    if (-not $done) { $out += ("## " + $heading); if ($value) { $out += $value } }
    return $out
}

function Read-Utf8([string]$path) {
    if (-not (Test-Path $path)) { return "" }
    return [System.IO.File]::ReadAllText($path, [System.Text.Encoding]::UTF8)
}

function Append-Event([string]$t, [string]$c, [string]$n, [string]$r) {
    $dir = Split-Path $EventPath -Parent
    if (-not (Test-Path $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    $obj = [ordered]@{ ts = (NowStamp); type = $t; code = $c; note = $n; result = $r }
    $line = ($obj | ConvertTo-Json -Compress) + "`n"
    [System.IO.File]::AppendAllText($EventPath, $line, (New-Object System.Text.UTF8Encoding($false)))
}

function Get-StatePath([string]$c) { return (Join-Path $StateDir ($c + ".md")) }

function Get-RecentTimeline([string[]]$body, [int]$n) {
    $lines = @()
    foreach ($l in $body) {
        if ($l.Trim().StartsWith("- ")) { $lines += $l.Trim() }
    }
    return @($lines | Select-Object -Last $n)
}

function Write-StateFile([string]$c, $rp) {
    if (-not (Test-Path $StateDir)) { New-Item -ItemType Directory -Path $StateDir -Force | Out-Null }
    $st = Get-Field $rp.fm "stage"
    $it = Get-Field $rp.fm "interest"
    $tr = Get-Field $rp.fm "interest_trend"
    $lc = Get-Field $rp.fm "last_contact"
    $na = Get-Field $rp.fm "next_action"
    $recent = Get-RecentTimeline $rp.body 3
    $nl = "`n"
    $out = @()
    $out += "---"
    $out += ("code: " + $c)
    $out += ("stage: " + $st)
    $out += ("interest: " + $it)
    $out += ("trend: " + $tr)
    $out += ("last_contact: " + $lc)
    $out += ("next_action: " + $na)
    $out += ("updated: " + (NowStamp))
    $out += "---"
    $out += "## 当前状态"
    $out += ("阶段 " + $st + "；兴趣 " + $it + "；趋势 " + $tr + "。")
    $out += "## 最近信号"
    if ($recent.Count -eq 0) { $out += "- 暂无" } else { foreach ($r in $recent) { $out += $r } }
    $out += "## 下一步"
    $out += ("- " + $na)
    [System.IO.File]::WriteAllText((Get-StatePath $c), (($out -join $nl) + $nl), (New-Object System.Text.UTF8Encoding($false)))
}

function Show-Boot {
    EnsureRoot
    $bootFiles = @(Get-ChildItem $Root -File -Filter *.md | Where-Object { $_.Name -notin @("_index.md", "_template.md") } | Sort-Object LastWriteTime -Descending)
    $items = @()
    foreach ($f in $bootFiles) {
        $rp = Read-Profile $f.FullName
        $c = Get-Field $rp.fm "code"
        $owner = Get-Field $rp.fm "user_id"
        $displayCode = Get-TargetDisplay $c $rp
        $st = Get-Field $rp.fm "stage"
        $it = Get-Field $rp.fm "interest"
        $tr = Get-Field $rp.fm "interest_trend"
        $lc = Get-Field $rp.fm "last_contact"
        $na = Get-Field $rp.fm "next_action"
        $sp = Get-StatePath $c
        if (Test-Path $sp) {
            $sf = (Split-Profile (Read-Utf8 $sp)).fm
            if ($sf) {
                $v = Get-Field $sf "stage"; if ($v) { $st = $v }
                $v = Get-Field $sf "interest"; if ($v) { $it = $v }
                $v = Get-Field $sf "trend"; if ($v) { $tr = $v }
                $v = Get-Field $sf "last_contact"; if ($v) { $lc = $v }
                $v = Get-Field $sf "next_action"; if ($v) { $na = $v }
            }
        }
        $items += [ordered]@{ code = $displayCode; target_code = $c; user_id = $owner; stage = $st; interest = $it; trend = $tr; last_contact = $lc; next_action = $na }
    }
    $selfItems = @()
    $self = Read-Utf8 $SelfPath
    if ($self) {
        foreach ($h in @($self -split "\r?\n" | Where-Object { $_ -match '^## ' } | Select-Object -Last 3)) { $selfItems += $h.Substring(3) }
    }
    $evtItems = @()
    if (Test-Path $EventPath) {
        $evtItems = @([System.IO.File]::ReadAllLines($EventPath, [System.Text.Encoding]::UTF8) | Where-Object { $_.Trim() -ne "" } | Select-Object -Last 3)
    }
    if ($Json) {
        $obj = [ordered]@{ targets = $items; self = $selfItems; events = $evtItems }
        Write-Output ($obj | ConvertTo-Json -Depth 5 -Compress)
        return
    }
    Write-Output ("BOOT targets=" + $items.Count)
    $shown = 0
    foreach ($i in $items) {
        if ($shown -ge 5) { break }
        Write-Output ("- " + $i.code + " | " + $i.stage + " | 兴趣 " + $i.interest + " " + $i.trend + " | 上次 " + $i.last_contact + " | 下一步 " + $i.next_action)
        $shown++
    }
    foreach ($s in $selfItems) { Write-Output ("- 自档 " + $s) }
    foreach ($e in $evtItems) { Write-Output ("- 事件 " + $e) }
}

function Get-Tokens([string]$q) {
    $out = @()
    $clean = ($q -replace '[^\p{L}\p{N}]', ' ')
    foreach ($w in @($clean -split '\s+')) {
        if (-not $w) { continue }
        if ($w -match '^[\u4e00-\u9fff]+$') {
            if ($w.Length -le 2) {
                $out += [pscustomobject]@{ t = $w; w = 3 }
            }
            else {
                if ($w.Length -le 4) { $out += [pscustomobject]@{ t = $w; w = 3 } }
                for ($i = 0; $i -lt $w.Length - 1; $i++) { $out += [pscustomobject]@{ t = $w.Substring($i, 2); w = 1 } }
            }
        }
        else { $out += [pscustomobject]@{ t = $w.ToLower(); w = 2 } }
    }
    $map = @{}
    foreach ($o in $out) {
        if (-not $map.ContainsKey($o.t) -or $map[$o.t] -lt $o.w) { $map[$o.t] = $o.w }
    }
    return @($map.Keys | ForEach-Object { [pscustomobject]@{ t = $_; w = $map[$_] } })
}

function Get-TeachingHits([string]$q) {
    $base = Split-Path $PSScriptRoot -Parent
    $p = Join-Path $base "references\teaching_pool.json"
    if (-not (Test-Path $p)) { return @() }
    $data = [System.IO.File]::ReadAllText($p, [System.Text.Encoding]::UTF8) | ConvertFrom-Json
    $toks = Get-Tokens $q
    if ($toks.Count -eq 0) { return @() }
    $hits = @()
    foreach ($c in @($data.cases)) {
        $blob = ([string]$c.category) + " " + ([string]$c.title) + " " + ([string]$c.scene)
        if ($c.turns) { foreach ($t in @($c.turns)) { $blob += " " + [string]$t.her } }
        $score = 0
        foreach ($k in $toks) {
            $n = ([regex]::Matches($blob, [regex]::Escape($k.t), [System.Text.RegularExpressions.RegexOptions]::IgnoreCase)).Count
            if ($n -gt 0) { $score += [Math]::Min($n, 5) * $k.w }
        }
        if ($score -gt 0) {
            $mk = ""
            $ex = @($c.expected)
            if ($ex.Count -gt 0) { $mk = [string]$ex[0].mikey_move }
            $hits += [pscustomobject]@{ Path = ("teaching/" + $c.id); Score = $score; Category = [string]$c.category; Mikey = $mk }
        }
    }
    $sortT = @(
        @{ Expression = { $_.Score }; Descending = $true },
        @{ Expression = { $_.Path }; Descending = $false }
    )
    return @($hits | Sort-Object -Property $sortT | Select-Object -First ([Math]::Max(1, $Top)))
}

function Invoke-Recall([string]$q) {
    $base = Split-Path $PSScriptRoot -Parent
    $toks = Get-Tokens $q
    if ($toks.Count -eq 0) {
        if ($Json) { Write-Output "[]" } else { Write-Output "RECALL none" }
        return
    }

    if ($Domain -eq "teaching") {
        $th = Get-TeachingHits $q
        if ($th.Count -eq 0) {
            if ($Json) { Write-Output "[]" } else { Write-Output "RECALL none" }
            return
        }
        if ($Json) { Write-Output ($th | ConvertTo-Json -Depth 4 -Compress); return }
        foreach ($r in $th) { Write-Output ("RECALL " + $r.Path + " score=" + $r.Score + " category=" + $r.Category) }
        return
    }

    $dirs = @(
        (Join-Path $base "references\cards"),
        (Join-Path $base "references\book\chapters"),
        (Join-Path $base "modules"),
        (Join-Path $base "protocols")
    )
    if ($Quick) {
        $dirs = @(
            (Join-Path $base "references\cards"),
            (Join-Path $base "protocols")
        )
    }

    $idxPath = Join-Path $base "index\recall_index.json"
    $idx = $null
    if (Test-Path $idxPath) {
        try { $idx = [System.IO.File]::ReadAllText($idxPath, [System.Text.Encoding]::UTF8) | ConvertFrom-Json } catch { $idx = $null }
    }
    $stamp = if ($idx) { [string]$idx.generated } else { "noidx" }
    $cachePath = Join-Path (Join-Path $env:USERPROFILE ".natural-flow") "recall_cache.jsonl"

    if ($idx -and -not $Quick) {
        if (Test-Path $cachePath) {
            try {
                foreach ($line in [System.IO.File]::ReadAllLines($cachePath, [System.Text.Encoding]::UTF8)) {
                    if ($line.Trim() -eq "") { continue }
                    $e = $line | ConvertFrom-Json
                    if ([string]$e.query -eq $q -and [string]$e.stamp -eq $stamp) {
                        $cached = @($e.hits)
                        if ($Json) { Write-Output ($cached | ConvertTo-Json -Depth 4 -Compress); return }
                        foreach ($r in $cached) { Write-Output ("RECALL " + $r.Path + " score=" + $r.Score) }
                        return
                    }
                }
            } catch { }
        }
    }

    $cand = @{}
    if ($idx) {
        foreach ($k in $toks) {
            if ($k.t.Length -le 2) {
                $prop = $idx.tokens.PSObject.Properties[$k.t]
                if ($prop) { foreach ($p in @($prop.Value)) { $cand[$p] = $true } }
            }
        }
        if ($cand.Count -lt 3) { $cand = @{} }
    }

    $results = @()
    foreach ($d in $dirs) {
        if (-not (Test-Path $d)) { continue }
        foreach ($f in @(Get-ChildItem $d -File -Filter *.md)) {
            $fn = $f.BaseName
            if ($fn -eq "INDEX" -or $fn.StartsWith("_")) { continue }
            $rel = $f.FullName.Substring($base.Length + 1) -replace '\\', '/'
            if ($cand.Count -gt 0 -and -not $cand.ContainsKey($rel)) { continue }
            # Routing layer first (same idea as game-skill module base score):
            # cards > protocols/modules > book chapters.
            $typeWeight = 1.0
            if ($rel -like "references/cards/*") { $typeWeight = 3.0 }
            elseif ($rel -like "protocols/*") { $typeWeight = 2.0 }
            elseif ($rel -like "modules/*") { $typeWeight = 2.0 }

            $t = [System.IO.File]::ReadAllText($f.FullName, [System.Text.Encoding]::UTF8)
            $tf = 0
            $fileHits = 0
            $strong = $false
            foreach ($k in $toks) {
                $n = ([regex]::Matches($t, [regex]::Escape($k.t), [System.Text.RegularExpressions.RegexOptions]::IgnoreCase)).Count
                if ($n -gt 0) {
                    $tf += [Math]::Min($n, 10) * $k.w
                    if ($k.w -ge 3) { $strong = $true }
                }
                if ($f.BaseName.IndexOf($k.t, [System.StringComparison]::OrdinalIgnoreCase) -ge 0) { $fileHits++ }
            }
            if ($tf -eq 0) { continue }
            $baseScore = 0
            if ($rel -like "references/cards/*") {
                # Full card base only on whole-word / filename hit; partial n-gram gets 30.
                $baseScore = if ($strong -or $fileHits -gt 0) { 60 } else { 30 }
            }
            elseif ($rel -like "protocols/*") { $baseScore = 40 }
            elseif ($rel -like "modules/*") { $baseScore = 40 }
            $score = [int](($tf * $typeWeight) + $baseScore + ($fileHits * 30))
            $results += [pscustomobject]@{ Path = $rel; Score = $score }
        }
    }
    if ($results.Count -eq 0) {
        if ($Json) { Write-Output "[]" } else { Write-Output "RECALL none" }
        return
    }
    $sort = @(
        @{ Expression = { $_.Score }; Descending = $true },
        @{ Expression = { $_.Path }; Descending = $false }
    )
    $top = @($results | Sort-Object -Property $sort | Select-Object -First ([Math]::Max(1, $Top)))

    if ($idx -and -not $Quick -and $top.Count -gt 0) {
        try {
            $cacheDir = Split-Path $cachePath -Parent
            if (-not (Test-Path $cacheDir)) { New-Item -ItemType Directory -Path $cacheDir -Force | Out-Null }
            $line = [ordered]@{ query = $q; stamp = $stamp; hits = @($top) } | ConvertTo-Json -Depth 6 -Compress
            [System.IO.File]::AppendAllText($cachePath, ($line + "`n"), (New-Object System.Text.UTF8Encoding($false)))
        } catch { }
    }

    if ($Json) {
        Write-Output ($top | ConvertTo-Json -Depth 4 -Compress)
        return
    }
    foreach ($r in $top) { Write-Output ("RECALL " + $r.Path + " score=" + $r.Score) }
}

switch ($Action) {
    "init" {
        EnsureRoot
        Write-Template
        Sync-Index | Out-Null
        Write-Output ("OK " + $Root)
    }
    "use-user" {
        if (-not $UserId) { Fail "missing -UserId" }
        EnsureRoot
        $config = [ordered]@{ current_user = $UserId; updated = (NowStamp) }
        $configDir = Split-Path $userConfigPath -Parent
        if (-not (Test-Path $configDir)) { New-Item -ItemType Directory -Path $configDir -Force | Out-Null }
        [System.IO.File]::WriteAllText($userConfigPath, ($config | ConvertTo-Json -Depth 3), (New-Object System.Text.UTF8Encoding($false)))
        $userFile = Join-Path (Split-Path $Root -Parent) "user.json"
        $existingUser = $null
        if (Test-Path -LiteralPath $userFile) {
            try { $existingUser = [System.IO.File]::ReadAllText($userFile, [System.Text.Encoding]::UTF8) | ConvertFrom-Json } catch { }
        }
        $userObj = [ordered]@{
            schema = "mikey-user-v1"
            user_id = $UserId
            display_alias = $(if ($existingUser -and $existingUser.display_alias) { $existingUser.display_alias } else { $null })
            identity_source = "user_chosen_code"
            memory_mode = $(if ($existingUser -and $existingUser.memory_mode) { $existingUser.memory_mode } else { "explicit_only" })
            auto_extract = $(if ($existingUser) { $existingUser.auto_extract } else { $false })
            updated = (NowStamp)
        }
        [System.IO.File]::WriteAllText($userFile, ($userObj | ConvertTo-Json -Depth 4), (New-Object System.Text.UTF8Encoding($false)))
        Write-Output ("OK current user=" + $UserId + " targets=" + $Root)
    }
    "create" {
        if ($InfoCategory) { Fail "create uses a stable target code or no -Code for automatic numbering; add info separately with -Info" }
        if (-not $Code) { $Code = Get-NextTargetCode; $TargetKey = $Code }
        $c = SafeCode $Code
        if ($TargetLabel) { AssertPrivate $TargetLabel "Label" }
        if ($Aliases) { foreach ($a in @($Aliases -split ",")) { AssertPrivate $a.Trim() "Aliases" } }
        EnsureRoot
        if (-not (Test-Path $TemplatePath)) { Write-Template }
        $path = Join-Path $Root ($c + ".md")
        if ((Test-Path $path) -and -not $Force) { Fail ("target exists: " + $path + " (use -Force to overwrite)") }
        $text = New-ProfileText $c
        [System.IO.File]::WriteAllText($path, $text, (New-Object System.Text.UTF8Encoding($false)))
        Sync-Index | Out-Null
        Write-StateFile $c (Read-Profile $path)
        $createdRp = Read-Profile $path
        Write-Output ("OK created " + (Get-TargetDisplay $c $createdRp) + " path=" + $path)
    }
    "read" {
        $c = SafeCode $Code
        $path = Join-Path $Root ($c + ".md")
        if (-not (Test-Path $path)) { Fail ("target not found: " + $path) }
        $rp = Read-Profile $path
        if ($InfoCategory) {
            $infoText = Get-InfoText $rp $InfoCategory
            if (-not $infoText) { Write-Output ("EMPTY " + $TargetKey) }
            else { Write-Output ("KEY " + $TargetKey); Write-Output $infoText }
        } else {
            Write-Output $rp.text
        }
    }
    "list" {
        EnsureRoot
        $n = Sync-Index
        Write-Output ("targets=" + $n + " root=" + $Root)
        $listFiles = @(Get-ChildItem $Root -File -Filter *.md | Where-Object { $_.Name -notin @("_index.md", "_template.md") } | Sort-Object LastWriteTime -Descending)
        foreach ($f in $listFiles) {
            $rp = Read-Profile $f.FullName
            Write-Output ("  " + (Get-TargetDisplay $f.BaseName $rp) + " | file=" + $f.BaseName)
        }
    }
    "timeline" {
        $c = SafeCode $Code
        $path = Join-Path $Root ($c + ".md")
        if (-not (Test-Path $path)) { Fail ("target not found: " + $path) }
        $rp = Read-Profile $path
        $in = $false
        foreach ($l in $rp.body) {
            if ($l.Trim() -eq "## 时间线") { $in = $true; continue }
            if ($in -and $l.StartsWith("## ")) { break }
            if ($in -and $l.Trim().StartsWith("- ")) { Write-Output $l.Trim() }
        }
    }
    "trend" {
        $c = SafeCode $Code
        $path = Join-Path $Root ($c + ".md")
        if (-not (Test-Path $path)) { Fail ("target not found: " + $path) }
        $rp = Read-Profile $path
        Write-Output ("trend=" + (Compute-Trend $rp.body))
    }
    "resolve" {
        if (-not $Mention -or $Mention.Trim() -eq "") { Fail "missing -Mention" }
        if ($Mention -match '^.+_\d{1,3}_.+$') {
            $c = SafeCode $Code
            $path = Join-Path $Root ($c + ".md")
            if (-not (Test-Path $path)) { Write-Output "NONE"; exit 0 }
            $rp = Read-Profile $path
            $owner = Get-Field $rp.fm "user_id"
            if ($UserId -and $owner -and $owner -ne $UserId) { Fail ("user mismatch: " + $Mention + " belongs to " + $owner) }
            Write-Output ("OK " + $TargetKey + " target=" + $c + " info=" + $InfoCategory + " path=" + $path)
            if ($InfoCategory) { Write-Output (Get-InfoText $rp $InfoCategory) } else { Write-Output $rp.text }
            exit 0
        }
        EnsureRoot
        $hits = @()
        foreach ($f in @(Get-ChildItem $Root -File -Filter *.md | Where-Object { $_.Name -notin @("_index.md", "_template.md") })) {
            $rp = Read-Profile $f.FullName
            $c = Get-Field $rp.fm "code"
            $al = @(Get-Field $rp.fm "aliases")
            if ($c -eq $Mention.Trim() -or $al -contains $Mention.Trim()) { $hits += $f.BaseName }
        }
        $mentionText = $Mention.Trim()
        foreach ($f in @(Get-ChildItem $Root -File -Filter *.md | Where-Object { $_.Name -notin @("_index.md", "_template.md") })) {
            $rpCandidate = Read-Profile $f.FullName
            $label = Get-Field $rpCandidate.fm "display_label"
            $aliasList = @(Get-Field $rpCandidate.fm "aliases")
            if ($label -eq $mentionText -or ($aliasList -contains $mentionText)) {
                if ($hits -notcontains $f.BaseName) { $hits += $f.BaseName }
            }
        }
        if ($hits.Count -eq 0) { Write-Output "NONE"; exit 0 }
        if ($hits.Count -gt 1) { Write-Output ("MULTI " + ($hits -join ",")); exit 0 }
        $path = Join-Path $Root ($hits[0] + ".md")
        $rp = Read-Profile $path
        Write-Output ("OK " + (Get-TargetDisplay $hits[0] $rp) + " " + $path)
        Write-Output $rp.text
    }
    "archive" {
        $c = SafeCode $Code
        $path = Join-Path $Root ($c + ".md")
        if (-not (Test-Path $path)) { Fail ("target not found: " + $path) }
        $adir = Join-Path $Root "_archive"
        if (-not (Test-Path $adir)) { New-Item -ItemType Directory -Path $adir -Force | Out-Null }
        $dest = Join-Path $adir ($c + ".md")
        Move-Item -Path $path -Destination $dest -Force
        Sync-Index | Out-Null
        Write-Output ("OK archived " + $dest)
    }
    "update" {
        $c = SafeCode $Code
        if (-not $Label) { $TargetLabel = "" }
        AssertStage $Stage
        $path = Join-Path $Root ($c + ".md")
        if (-not (Test-Path $path)) { Fail ("target not found: " + $path) }
        $rp = Read-Profile $path
        $fm = @($rp.fm)
        $body = @($rp.body)
        $owner = Get-Field $fm "user_id"
        if ($UserId -and $owner -and $owner -ne $UserId) { Fail ("user mismatch: " + $c + " belongs to " + $owner) }
        if ($InfoCategory) {
            if ($Stage -or $Interest -ge 1 -or $Next -or $Aliases -or $Label) { Fail "relation/display fields stage/interest/next/aliases/label must be updated with stable target code, not an info category key" }
            if ($InfoCategory -eq "女生特征" -or $InfoCategory -eq "基本资料") {
                if (-not $Value) { Fail "a_1_女生特征 update needs -Value" }
                AssertPrivate $Value "Value"
                $body = Set-InfoValue $rp $InfoCategory $Value
                $fm = Set-Field $fm "interest_trend" (Compute-Trend $body)
                Write-Profile $path $fm $body
                Sync-Index | Out-Null
                Write-StateFile $c (Read-Profile $path)
                Write-Output ("OK updated " + $TargetKey + " path=" + $path)
                break
            }
            if ($InfoCategory -eq "互动记录" -or $InfoCategory -eq "聊天记录") {
                if (-not $Note) { Fail "interaction/chat info-key update needs -Note; timeline is append-only" }
                AssertPrivate $Note "Note"
                $body = Add-Timeline $body ("- " + (Today) + " | " + $Note)
                $fm = Set-Field $fm "interest_trend" (Compute-Trend $body)
                Write-Profile $path $fm $body
                Sync-Index | Out-Null
                Write-StateFile $c (Read-Profile $path)
                Write-Output ("OK updated " + $TargetKey + " path=" + $path)
                break
            }
            Fail ("unsupported structured info key for update: " + $InfoCategory + "; use 女生特征 or 聊天记录/互动记录, or update a_1 with -Note")
        }
        $updated = 0
        $oldStage = Get-Field $fm "stage"
        $oldInterest = Get-Field $fm "interest"
        if ($TargetLabel) {
            AssertPrivate $TargetLabel "Label"
            $fm = Set-Field $fm "display_label" $TargetLabel
            $updated++
        }
        if ($Aliases) {
            foreach ($a in @($Aliases -split ",")) { AssertPrivate $a.Trim() "Aliases" }
            $fm = Set-Field $fm "aliases" ("[" + $Aliases + "]"); $updated++
        }
        if ($Portrait) { $body = Set-Section $body "女生特征" $Portrait; $updated++ }
        if ($Value) { $body = Set-InfoValue $rp $InfoCategory $Value; $updated++ }
        if ($Stage) {
            $fm = Set-Field $fm "stage" $Stage
            if ($oldStage -ne $Stage) { $fm = Set-Field $fm "stage_since" (Today) }
            $updated++
        }
        if ($Signal) { $fm = Set-Field $fm "last_contact" (Today); $updated++ }
        if ($Boundary) { $fm = Set-Field $fm "boundaries" ("[" + $Boundary + "]"); $updated++ }
        if ($Last) { $fm = Set-Field $fm "last_contact" $Last; $updated++ }
        if ($Next) { $fm = Set-Field $fm "next_action" $Next; $updated++ }
        if ($Interest -ge 1 -and $Interest -le 5) { $fm = Set-Field $fm "interest" ([string]$Interest); $updated++ }
        if ($Note) {
            $newStage = if ($Stage) { $Stage } else { $oldStage }
            $line = "- " + (Today) + " | " + $Note
            if ($oldStage -and $newStage -and $oldStage -ne $newStage) { $line += (" | 阶段 " + $oldStage + "→" + $newStage) }
            if ($oldInterest -and $Interest -ge 1 -and $oldInterest -ne [string]$Interest) { $line += (" | 兴趣 " + $oldInterest + "→" + $Interest) }
            if ($Result) { $line += (" | 结果：" + $Result) }
            $body = Add-Timeline $body $line
            $updated++
        }
        if ($updated -eq 0) { Fail "no fields to update" }
        $trend = Compute-Trend $body
        $fm = Set-Field $fm "interest_trend" $trend
        Write-Profile $path $fm $body
        Sync-Index | Out-Null
        Write-StateFile $c (Read-Profile $path)
        Write-Output ("OK updated " + $path + " fields=" + $updated)
    }
    "state" {
        EnsureRoot
        if ($Code) {
            $c = SafeCode $Code
            $path = Join-Path $Root ($c + ".md")
            if (-not (Test-Path $path)) { Fail ("target not found: " + $path) }
            Write-StateFile $c (Read-Profile $path)
            Write-Output ("OK state " + (Get-StatePath $c))
        } else {
            $n = 0
            foreach ($f in @(Get-ChildItem $Root -File -Filter *.md | Where-Object { $_.Name -notin @("_index.md", "_template.md") })) {
                $rp = Read-Profile $f.FullName
                $c = Get-Field $rp.fm "code"
                if ($c) { Write-StateFile $c $rp; $n++ }
            }
            Write-Output ("OK state all=" + $n)
        }
    }
    "snapshot" {
        $c = SafeCode $Code
        $path = Join-Path $Root ($c + ".md")
        if (-not (Test-Path $path)) { Fail ("target not found: " + $path) }
        $sp = Get-StatePath $c
        if (-not (Test-Path $sp)) { Write-StateFile $c (Read-Profile $path) }
        $snapDir = Join-Path $StateDir "snapshots"
        if (-not (Test-Path $snapDir)) { New-Item -ItemType Directory -Path $snapDir -Force | Out-Null }
        $out = Join-Path $snapDir ((Today) + "-" + $c + ".json")
        $obj = [ordered]@{ code = $c; date = (Today); state = (Read-Utf8 $sp) }
        [System.IO.File]::WriteAllText($out, ($obj | ConvertTo-Json -Depth 4), (New-Object System.Text.UTF8Encoding($false)))
        Write-Output ("OK snapshot " + $out)
    }
    "boot" {
        Show-Boot
    }
    "log" {
        $t = if ($Type) { $Type } else { "note" }
        AssertPrivate $Note "Note"
        AssertPrivate $Result "Result"
        if ($Code) { AssertPrivate $Code "Code" }
        Append-Event $t $Code $Note $Result
        if ($Json) {
            $obj = [ordered]@{ type = $t; code = $Code; note = $Note; result = $Result; file = $EventPath }
            Write-Output ($obj | ConvertTo-Json -Compress)
            return
        }
        Write-Output ("OK logged type=" + $t + " file=" + $EventPath)
    }
    "recall" {
        if (-not $Query -or $Query.Trim() -eq "") { Fail "missing -Query" }
        Invoke-Recall $Query
    }
    "runlog" {
        $logPath = Join-Path (Split-Path $Root -Parent) "logs\runs.jsonl"
        $logDir = Split-Path $logPath -Parent
        if (-not (Test-Path $logDir)) { New-Item -ItemType Directory -Path $logDir -Force | Out-Null }
        $obj = [ordered]@{ ts = (NowStamp); intent = $Intent; gate = $Gate; mode = $Mode; latency_ms = $LatencyMs; files = $Files }
        $line = ($obj | ConvertTo-Json -Compress) + "`n"
        [System.IO.File]::AppendAllText($logPath, $line, (New-Object System.Text.UTF8Encoding($false)))
        if ($Json) { Write-Output ($obj | ConvertTo-Json -Compress) } else { Write-Output ("OK runlog " + $logPath) }
    }
    default { Fail "unknown action" }
}
Complete-ProfileWrite
