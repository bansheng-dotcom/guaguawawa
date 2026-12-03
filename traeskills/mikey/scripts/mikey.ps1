param(
    [Parameter(Position = 0)]
    [string]$Command = "help",
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Rest
)

$ErrorActionPreference = "Stop"
$here = $PSScriptRoot
$profileScript = Join-Path $here "profile.ps1"
$selfScript = Join-Path $here "self_profile.ps1"
$validateScript = Join-Path $here "validate.ps1"
$evalScript = Join-Path $here "eval_check.ps1"
$outputScript = Join-Path $here "output_check.ps1"
$script:LastCode = 0

function Run([string]$script, [string[]]$argsList) {
    $out = & powershell -NoProfile -ExecutionPolicy Bypass -File $script @argsList 2>&1 | Out-String
    $script:LastCode = $LASTEXITCODE
    if ($out.Trim().Length -gt 0) { Write-Output $out.TrimEnd() }
}

switch ($Command) {
    "boot" { Run $profileScript (@("boot") + $Rest); exit $script:LastCode }
    "log" { Run $profileScript (@("log") + $Rest); exit $script:LastCode }
    "recall" { Run $profileScript (@("recall") + $Rest); exit $script:LastCode }
    "state" { Run $profileScript (@("state") + $Rest); exit $script:LastCode }
    "snapshot" { Run $profileScript (@("snapshot") + $Rest); exit $script:LastCode }
    "runlog" { Run $profileScript (@("runlog") + $Rest); exit $script:LastCode }
    "profile" {
        if ($Rest.Count -eq 0) { Write-Output "usage: mikey.ps1 profile <init|create|read|update|list|timeline|trend|archive|resolve|state|snapshot> ..."; exit 2 }
        Run $profileScript $Rest
        exit $script:LastCode
    }
    "self" {
        if ($Rest.Count -eq 0) { Write-Output "usage: mikey.ps1 self <add|list|read|pattern> ..."; exit 2 }
        Run $selfScript $Rest
        exit $script:LastCode
    }
    "validate" { Run $validateScript $Rest; exit $script:LastCode }
    "eval" { Run $evalScript $Rest; exit $script:LastCode }
    "output" {
        if ($Rest.Count -eq 0) { Write-Output "usage: mikey.ps1 output -File <jsonl> [-Json]"; exit 2 }
        Run $outputScript $Rest
        exit $script:LastCode
    }
    default {
        Write-Output "mikey.ps1 - unified CLI"
        Write-Output "  boot [-Json] [-Root <dir>]"
        Write-Output "  log -Type <verdict_given|action_set|outcome|note> [-Code X] [-Note ..] [-Result ..]"
        Write-Output "  recall -Query <text> [-Top 3] [-Json]"
        Write-Output "  state [-Code X]"
        Write-Output "  snapshot -Code X"
        Write-Output "  profile <action> ..."
        Write-Output "  self <action> ..."
        Write-Output "  validate"
        Write-Output "  eval"
        Write-Output "  output -File <jsonl> [-Json]"
        exit 0
    }
}
