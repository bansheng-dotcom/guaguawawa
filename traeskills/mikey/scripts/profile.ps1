param(
    [Parameter(Position = 0)]
    [ValidateSet("init", "create", "read", "update", "list", "timeline", "trend", "archive", "resolve", "boot", "log", "recall", "state", "snapshot", "runlog")]
    [string]$Action = "list",
    [string]$Code,
    [string]$Aliases,
    [string]$Portrait,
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
    [switch]$Json
)

$ErrorActionPreference = "Stop"

if (-not $Root -or $Root.Trim() -eq "") {
    $Root = Join-Path $env:USERPROFILE ".natural-flow\targets"
}
$IndexPath = Join-Path $Root "_index.md"
$TemplatePath = Join-Path $Root "_template.md"
$EventPath = Join-Path (Split-Path $Root -Parent) "events.jsonl"
$SelfPath = Join-Path (Split-Path $Root -Parent) "self\self.md"
$StateDir = Join-Path $Root "_state"

function Fail([string]$msg) {
    Write-Output ("FAIL " + $msg)
    exit 1
}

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
    return $c.Trim()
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
    $t += "## 画像"
    $t += $portrait
    $t += ""
    $t += "## 时间线"
    return (($t -join $nl) + $nl)
}

function Read-Profile([string]$path) {
    $text = [System.IO.File]::ReadAllText($path, [System.Text.Encoding]::UTF8)
    $sp = Split-Profile $text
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
    $t += "## 画像"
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
    $files = @(Get-ChildItem $Root -File -Filter *.md | Where-Object { $_.Name -notin @("_index.md", "_template.md") } | Sort-Object LastWriteTime -Descending)
    $nl = "`n"
    $lines = @()
    $lines += "# 目标对象总览"
    $lines += ""
    $lines += "| 代号 | 阶段 | 兴趣 | 趋势 | 最近互动 | 下一步 | 更新 |"
    $lines += "|---|---|---|---|---|---|---|"
    foreach ($f in $files) {
        $rp = Read-Profile $f.FullName
        $c = Get-Field $rp.fm "code"
        $st = Get-Field $rp.fm "stage"
        $it = Get-Field $rp.fm "interest"
        $tr = Get-Field $rp.fm "interest_trend"
        $lc = Get-Field $rp.fm "last_contact"
        $na = Get-Field $rp.fm "next_action"
        $up = Get-Field $rp.fm "updated"
        $lines += ("| " + $c + " | " + $st + " | " + $it + " | " + $tr + " | " + $lc + " | " + $na + " | " + $up + " |")
    }
    [System.IO.File]::WriteAllText($IndexPath, (($lines -join $nl) + $nl), (New-Object System.Text.UTF8Encoding($false)))
    return $files.Count
}

function Write-Template {
    $nl = "`n"
    $t = @()
    $t += "---"
    $t += "code: <代号>"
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
    $t += "## 画像"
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
    $files = @(Get-ChildItem $Root -File -Filter *.md | Where-Object { $_.Name -notin @("_index.md", "_template.md") } | Sort-Object LastWriteTime -Descending)
    $items = @()
    foreach ($f in $files) {
        $rp = Read-Profile $f.FullName
        $c = Get-Field $rp.fm "code"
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
        $items += [ordered]@{ code = $c; stage = $st; interest = $it; trend = $tr; last_contact = $lc; next_action = $na }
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
    "create" {
        $c = SafeCode $Code
        if ($Aliases) { foreach ($a in @($Aliases -split ",")) { AssertPrivate $a.Trim() "Aliases" } }
        EnsureRoot
        if (-not (Test-Path $TemplatePath)) { Write-Template }
        $path = Join-Path $Root ($c + ".md")
        if ((Test-Path $path) -and -not $Force) { Fail ("target exists: " + $path + " (use -Force to overwrite)") }
        $text = New-ProfileText $c
        [System.IO.File]::WriteAllText($path, $text, (New-Object System.Text.UTF8Encoding($false)))
        Sync-Index | Out-Null
        Write-StateFile $c (Read-Profile $path)
        Write-Output ("OK created " + $path)
    }
    "read" {
        $c = SafeCode $Code
        $path = Join-Path $Root ($c + ".md")
        if (-not (Test-Path $path)) { Fail ("target not found: " + $path) }
        $rp = Read-Profile $path
        Write-Output $rp.text
    }
    "list" {
        EnsureRoot
        $n = Sync-Index
        Write-Output ("targets=" + $n + " root=" + $Root)
        $files = @(Get-ChildItem $Root -File -Filter *.md | Where-Object { $_.Name -notin @("_index.md", "_template.md") } | Sort-Object LastWriteTime -Descending)
        foreach ($f in $files) { Write-Output ("  " + $f.BaseName) }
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
        EnsureRoot
        $hits = @()
        foreach ($f in @(Get-ChildItem $Root -File -Filter *.md | Where-Object { $_.Name -notin @("_index.md", "_template.md") })) {
            $rp = Read-Profile $f.FullName
            $c = Get-Field $rp.fm "code"
            $al = @(Get-Field $rp.fm "aliases")
            if ($c -eq $Mention.Trim() -or $al -contains $Mention.Trim()) { $hits += $f.BaseName }
        }
        if ($hits.Count -eq 0) { Write-Output "NONE"; exit 0 }
        if ($hits.Count -gt 1) { Write-Output ("MULTI " + ($hits -join ",")); exit 0 }
        $path = Join-Path $Root ($hits[0] + ".md")
        $rp = Read-Profile $path
        Write-Output ("OK " + $hits[0] + " " + $path)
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
        AssertStage $Stage
        $path = Join-Path $Root ($c + ".md")
        if (-not (Test-Path $path)) { Fail ("target not found: " + $path) }
        $rp = Read-Profile $path
        $fm = @($rp.fm)
        $body = @($rp.body)
        $updated = 0
        $oldStage = Get-Field $fm "stage"
        $oldInterest = Get-Field $fm "interest"
        if ($Aliases) {
            foreach ($a in @($Aliases -split ",")) { AssertPrivate $a.Trim() "Aliases" }
            $fm = Set-Field $fm "aliases" ("[" + $Aliases + "]"); $updated++
        }
        if ($Portrait) { $body = Set-Section $body "画像" $Portrait; $updated++ }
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
