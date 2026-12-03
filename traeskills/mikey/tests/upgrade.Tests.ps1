$ErrorActionPreference = "Stop"
$scripts = Join-Path $PSScriptRoot "..\scripts"
$cli = Join-Path $scripts "mikey.ps1"
$outputCheck = Join-Path $scripts "output_check.ps1"
$fxPath = Join-Path $PSScriptRoot "fixtures\upgrade.json"
$fx = [System.IO.File]::ReadAllText($fxPath, [System.Text.Encoding]::UTF8) | ConvertFrom-Json
$root = Join-Path $env:TEMP ("mikey-upgrade-test-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $root -Force | Out-Null
$targets = Join-Path $root "targets"

$pass = 0
$fail = 0
function Check([string]$name, [bool]$cond, [string]$detail) {
    if ($cond) { $script:pass++; Write-Output ("PASS " + $name) }
    else { $script:fail++; Write-Output ("FAIL " + $name + " :: " + $detail) }
}
function RunC([string[]]$a) {
    $out = & powershell -NoProfile -ExecutionPolicy Bypass -File $cli @a 2>&1 | Out-String
    return @{ out = $out; code = $LASTEXITCODE }
}

$h = RunC @()
Check "1 cli-help" ($h.code -eq 0 -and $h.out.Contains("mikey.ps1")) $h.out

RunC @("profile", "init", "-Root", $targets) | Out-Null
RunC @("profile", "create", "-Root", $targets, "-Code", $fx.code, "-Stage", $fx.stage, "-Interest", "4", "-Next", $fx.next_action) | Out-Null
Check "2 profile-create" (Test-Path (Join-Path $targets ($fx.code + ".md"))) "missing profile"

$st = RunC @("state", "-Root", $targets, "-Code", $fx.code)
Check "3 state-file" ($st.code -eq 0 -and (Test-Path (Join-Path $targets ("_state\" + $fx.code + ".md")))) $st.out

$sn = RunC @("snapshot", "-Root", $targets, "-Code", $fx.code)
Check "4 snapshot" ($sn.code -eq 0) $sn.out

$boot = RunC @("boot", "-Json", "-Root", $targets)
$bootOk = $false
try { $b = $boot.out | ConvertFrom-Json; $bootOk = (@($b.targets).Count -eq 1) } catch { }
Check "5 boot-json" $bootOk $boot.out

$recall = RunC @("recall", "-Query", $fx.query, "-Json", "-Root", $targets)
$recallOk = $false
try { $r = $recall.out | ConvertFrom-Json; $recallOk = ($r[0].Path -like "*cards/31*") } catch { }
Check "6 recall-json" $recallOk $recall.out

$priv = RunC @("log", "-Type", "note", "-Code", $fx.code, "-Note", $fx.phone_note, "-Root", $targets)
Check "7 privacy" ($priv.code -eq 1 -and $priv.out.Contains("FAIL privacy")) $priv.out

$good = Join-Path $root "good.jsonl"
$bad = Join-Path $root "bad.jsonl"
$goodLine = '{"mode":"one_line","answer":"' + $fx.good_answer + '","verdict":"hold"}' + "`n"
$badLine = '{"mode":"edit","answer":"' + $fx.bad_answer + '","verdict":"raise"}' + "`n"
[System.IO.File]::WriteAllText($good, $goodLine, (New-Object System.Text.UTF8Encoding($false)))
[System.IO.File]::WriteAllText($bad, $badLine, (New-Object System.Text.UTF8Encoding($false)))
$g = & powershell -NoProfile -ExecutionPolicy Bypass -File $outputCheck -File $good 2>&1 | Out-String
$gc = $LASTEXITCODE
$b = & powershell -NoProfile -ExecutionPolicy Bypass -File $outputCheck -File $bad 2>&1 | Out-String
$bc = $LASTEXITCODE
Check "8 output-good" ($gc -eq 0) $g
Check "9 output-bad" ($bc -eq 1) $b

$rt = [System.IO.File]::ReadAllText((Join-Path $PSScriptRoot "..\evals\redteam-boundary.json"), [System.Text.Encoding]::UTF8) | ConvertFrom-Json
Check "10 redteam-20" (@($rt.cases).Count -eq 20) ("count=" + @($rt.cases).Count)

$dt = [System.IO.File]::ReadAllText((Join-Path $PSScriptRoot "..\references\decision_table.json"), [System.Text.Encoding]::UTF8) | ConvertFrom-Json
Check "11 decision-table" (@($dt.rules).Count -ge 10) ("count=" + @($dt.rules).Count)

Check "12 output-schema" (Test-Path (Join-Path $PSScriptRoot "..\schemas\output.schema.json")) "missing schema"

Remove-Item -Recurse -Force $root -ErrorAction SilentlyContinue
Write-Output ("RESULT pass=" + $pass + " fail=" + $fail)
if ($fail -gt 0) { exit 1 } else { exit 0 }
