param(
    [Parameter(Position = 0)]
    [ValidateSet("add", "list", "read", "pattern")]
    [string]$Action = "list",
    [ValidateSet("开场不敢开", "聊热不敢约", "约出不敢转场", "临门退缩", "其他")]
    [string]$Stuck,
    [string]$Quote,
    [string]$Handled,
    [string]$Result,
    [string]$Root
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
        $top = @($counts.GetEnumerator() | Sort-Object Value -Descending | Select-Object -First 1)
        $max = $top[0].Value
        Write-Output ("self=" + $total + " pattern=" + $(if ($max -ge 3) { $top[0].Key } else { "none" }) + " count=" + $max)
        $counts.GetEnumerator() | Sort-Object Value -Descending | ForEach-Object { Write-Output ("  " + $_.Key + "=" + $_.Value) }
    }
    default { Fail "unknown action" }
}
