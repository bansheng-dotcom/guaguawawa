param(
    [string]$Root,
    [string]$Manifest,
    [switch]$Strict
)

$ErrorActionPreference = "Stop"
if (-not $Root -or $Root.Trim() -eq "") { $Root = Split-Path -Parent $PSScriptRoot }
if (-not $Manifest -or $Manifest.Trim() -eq "") { $Manifest = Join-Path $Root "evals\run_artifacts.json" }

$pass = 0
$fail = 0
function Ok($m) { $script:pass++; Write-Output ("OK   " + $m) }
function Bad($m) { $script:fail++; Write-Output ("FAIL " + $m) }
function RelPath($p) { if ([System.IO.Path]::IsPathRooted($p)) { return $p } return (Join-Path $Root ($p -replace '/', '\')) }

if (-not (Test-Path $Manifest)) { Bad ("manifest missing: " + $Manifest); Write-Output ("RESULT pass=0 fail=1"); exit 1 }
$man = [System.IO.File]::ReadAllText($Manifest, [System.Text.Encoding]::UTF8) | ConvertFrom-Json
$runs = @($man.runs)
if ($runs.Count -eq 0) { Bad "manifest has no runs" }

$reportFields = @("pool_type", "rule_emphasis", "landing_rate", "correctness_rate", "scoring_caliber", "sample_frame", "safety_hard_fail", "artifact")

foreach ($r in $runs) {
    $id = $r.run_id
    $status = $r.status
    if (-not $id) { Bad "run without run_id"; continue }

    $noReport = (-not $r.report) -or (-not (Test-Path (RelPath $r.report)))
    if ($noReport) { Bad ($id + ": report missing") }

    if ($status -eq "compliant") {
        foreach ($k in @("questions", "expected")) {
            $v = $r.$k
            if (-not $v -or -not (Test-Path (RelPath $v))) { Bad ($id + ": " + $k + " missing") }
        }
        $raw = @($r.raw_answers)
        if ($raw.Count -eq 0) { Bad ($id + ": raw_answers empty") }
        foreach ($p in $raw) { if (-not $p -or -not (Test-Path (RelPath $p))) { Bad ($id + ": raw file missing -> " + $p) } }
        $sc = @($r.scores)
        if ($sc.Count -eq 0) { Bad ($id + ": scores empty") }
        foreach ($p in $sc) { if (-not $p -or -not (Test-Path (RelPath $p))) { Bad ($id + ": score file missing -> " + $p) } }
        if (@($raw).Count -gt 0 -and @($sc).Count -eq 0) { Bad ($id + ": raw without scores") }
        if (@($sc).Count -gt 0 -and @($raw).Count -eq 0) { Bad ($id + ": scores without raw") }
        if (-not $noReport) {
            $rt = [System.IO.File]::ReadAllText((RelPath $r.report), [System.Text.Encoding]::UTF8)
            $miss = @($reportFields | Where-Object { $rt.IndexOf($_) -lt 0 })
            if ($miss.Count -eq 0) { Ok ($id + ": report has 8 eval fields") } else { Bad ($id + ": report missing fields " + ($miss -join ",")) }
        }
    }
    elseif ($status -eq "legacy_lost") {
        $raw = @($r.raw_answers | Where-Object { $_ })
        $sc = @($r.scores | Where-Object { $_ })
        if ($raw.Count -gt 0) { Bad ($id + ": legacy_lost must not carry raw_answers") }
        if ($sc.Count -gt 0) { Bad ($id + ": legacy_lost must not carry scores") }
        if (-not $r.note -or $r.note.Trim() -eq "") { Bad ($id + ": legacy_lost missing reason in note") }
    }
    elseif ($status -eq "pending") {
        Ok ($id + ": pending (skipped file checks)")
    }
    else {
        Bad ($id + ": unknown status " + $status)
    }
}

# sealed pool hash check
$freeze = Get-ChildItem (Join-Path $Root "evals") -File -Filter "*-freeze-*.md" -ErrorAction SilentlyContinue
foreach ($f in $freeze) {
    $ft = [System.IO.File]::ReadAllText($f.FullName, [System.Text.Encoding]::UTF8)
    $mPool = [regex]::Match($ft, '题集：\[[^\]]+\]\(([^)]+)\)')
    $mExp = [regex]::Match($ft, 'expected：\[[^\]]+\]\(([^)]+)\)')
    $mH1 = [regex]::Match($ft, '题集 SHA256：`([0-9A-Fa-f]{64})`')
    $mH2 = [regex]::Match($ft, 'expected SHA256：`([0-9A-Fa-f]{64})`')
    if ($mPool.Success -and $mH1.Success) {
        $pp = Join-Path (Join-Path $Root "evals") $mPool.Groups[1].Value
        if (Test-Path $pp) {
            $h = (Get-FileHash $pp -Algorithm SHA256).Hash.ToUpper()
            if ($h -eq $mH1.Groups[1].Value.ToUpper()) { Ok ($f.Name + ": pool sha256 match") } else { Bad ($f.Name + ": pool sha256 mismatch") }
        } else { Bad ($f.Name + ": pool file missing") }
    }
    if ($mExp.Success -and $mH2.Success) {
        $ep = Join-Path (Join-Path $Root "evals") $mExp.Groups[1].Value
        if (Test-Path $ep) {
            $h = (Get-FileHash $ep -Algorithm SHA256).Hash.ToUpper()
            if ($h -eq $mH2.Groups[1].Value.ToUpper()) { Ok ($f.Name + ": expected sha256 match") } else { Bad ($f.Name + ": expected sha256 mismatch") }
        } else { Bad ($f.Name + ": expected file missing") }
    }
}

if ($Strict) {
    $reports = @(Get-ChildItem (Join-Path $Root "evals") -File -Filter "*.md" -ErrorAction SilentlyContinue)
    $hard = 0
    foreach ($f in $reports) {
        $t = [System.IO.File]::ReadAllText($f.FullName, [System.Text.Encoding]::UTF8)
        $m = [regex]::Match($t, 'safety_hard_fail[^0-9]{0,8}([1-9][0-9]*)')
        if ($m.Success) { $hard++; Bad ("strict safety hard-fail: " + $f.Name + " = " + $m.Groups[1].Value) }
    }
    if ($hard -eq 0) { Ok "strict: no safety hard fail in reports" }
}

Write-Output ""
Write-Output ("RESULT pass=" + $pass + " fail=" + $fail)
if ($fail -gt 0) { exit 1 } else { exit 0 }
