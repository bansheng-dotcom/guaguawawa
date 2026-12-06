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
$learningScript = Join-Path $here "learning.ps1"
$fieldScript = Join-Path $here "field_training.ps1"
$trainingScript = Join-Path $here "training.ps1"
$syncScript = Join-Path $here "git_sync.ps1"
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
        if ($Rest.Count -eq 0) { Write-Output "usage: mikey.ps1 profile <use-user|init|create|read|update|list|timeline|trend|archive|resolve|state|snapshot> ..."; exit 2 }
        Run $profileScript $Rest
        exit $script:LastCode
    }
    "self" {
        if ($Rest.Count -eq 0) { Write-Output "usage: mikey.ps1 self <add|list|read|pattern|review|review-list|status|assessment|skillmap|commitment> ..."; exit 2 }
        Run $selfScript $Rest
        exit $script:LastCode
    }
    "learn" {
        if ($Rest.Count -eq 0) { $Rest = @("status") }
        Run $learningScript $Rest
        exit $script:LastCode
    }
    "field" {
        if ($Rest.Count -eq 0) { $Rest = @("status") }
        Run $fieldScript $Rest
        exit $script:LastCode
    }
    "train" {
        if ($Rest.Count -eq 0) { $Rest = @("status") }
        Run $trainingScript $Rest
        exit $script:LastCode
    }
    "sync" {
        if ($Rest.Count -eq 0) { $Rest = @("status") }
        Run $syncScript $Rest
        exit $script:LastCode
    }
    "context" {
        Run $syncScript (@("pull") + $Rest)
        $syncCode = $script:LastCode
        Run $profileScript (@("boot", "-NoSync") + $Rest)
        $bootCode = $script:LastCode
        Run $selfScript (@("status", "-NoSync") + $Rest)
        $selfCode = $script:LastCode
        Run $trainingScript (@("status", "-NoSync") + $Rest)
        $trainCode = $script:LastCode
        if ($syncCode -ne 0 -or $bootCode -ne 0 -or $selfCode -ne 0 -or $trainCode -ne 0) { exit 1 } else { exit 0 }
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
        Write-Output "  profile use-user -UserId a"
        Write-Output "  profile read -Code a_1_<info> | update -Code a_1_<info> -Value ... | update -Code a_1_chat -Note ..."
        Write-Output "  self <add|list|read|pattern|review|review-list|status|assessment|skillmap|commitment> ..."
        Write-Output "  learn <plan|status|read|review> [-Chapter ch01] [-Summary ...] [-Question ...] [-Score 1-5] [-Recall unprompted|prompted|none]"
        Write-Output "  field <plan|status|read|drill|list> [-Week 1] [-DrillId w1-a] [-Status done] [-Summary ...]"
        Write-Output "  train <plan|status|read|drill|done|list> [-Chapter ch01] [-DrillId w1-a] [-Summary ...]"
        Write-Output "  sync <enable|restore|pull|push|now|status|off|rebuild-derived> [-Repo ...] [-UserId a]"
        Write-Output "  context [-Root <targets-dir>] [-TrainingRoot <dir>] [-Json]"
        Write-Output "  validate"
        Write-Output "  eval"
        Write-Output "  output -File <jsonl> [-Json]"
        exit 0
    }
}
