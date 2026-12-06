$ErrorActionPreference = "Stop"
$syncScript = Join-Path $PSScriptRoot "..\scripts\git_sync.ps1"
$base = Join-Path $env:TEMP ("mikey-git-test-" + [guid]::NewGuid().ToString("N"))
$flow = Join-Path $base "flow"
$profiles = Join-Path $flow "users"
$bare = Join-Path $base "remote.git"
New-Item -ItemType Directory -Path $base -Force | Out-Null
New-Item -ItemType Directory -Path $profiles -Force | Out-Null
& git --no-pager init --bare -b main $bare | Out-Null

$pass = 0
$fail = 0
function Check([string]$name, [bool]$cond, [string]$detail) {
    if ($cond) { $script:pass++; Write-Output ("PASS " + $name) }
    else { $script:fail++; Write-Output ("FAIL " + $name + " :: [" + $detail + "]") }
}
function RunG([string[]]$a) {
    $oldEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $out = & powershell -NoProfile -ExecutionPolicy Bypass -File $syncScript @a 2>&1 | Out-String -Width 300
        return [string]$out
    } finally { $ErrorActionPreference = $oldEap }
}
function WriteProfile([string]$userId = "a", [string]$feature = "设计师，喜欢猫") {
    $dir = Join-Path $profiles "$userId\targets"
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
    $userFile = Join-Path $profiles "$userId\user.json"
    if (-not (Test-Path -LiteralPath $userFile)) {
        [System.IO.File]::WriteAllText($userFile, ('{"user_id":"' + $userId + '"}'), (New-Object System.Text.UTF8Encoding($false)))
    }
    $text = "---`ncode: ${userId}_1`nuser_id: $userId`n---`n## 女生特征`n$feature`n`n## 时间线`n"
    [System.IO.File]::WriteAllText((Join-Path $dir "${userId}_1.md"), $text, (New-Object System.Text.UTF8Encoding($false)))
}
function Invoke-TestGit([string]$cwd, [string[]]$a) {
    $oldEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $out = & git --no-pager -C $cwd @a 2>&1 | Out-String
        if ($LASTEXITCODE -ne 0) { throw $out }
        return $out
    } finally { $ErrorActionPreference = $oldEap }
}

WriteProfile
$enable = RunG @("enable", "-FlowRoot", $flow, "-ProfilesRoot", $profiles, "-UserId", "a", "-Repo", $bare)
Check "enable-first-push" ($enable.Contains("OK sync enabled") -and $enable.Contains("synced")) $enable
Check "config-isolated" ((Test-Path (Join-Path $flow "sync-config.json")) -and -not (Test-Path (Join-Path $env:USERPROFILE ".natural-flow\sync-config.json.tmp-never"))) "config path wrong"

$remoteFiles = Invoke-TestGit $bare @("ls-tree", "-r", "--name-only", "HEAD")
Check "allowed-files-pushed" ($remoteFiles.Contains("a/user.json") -and $remoteFiles.Contains("a/targets/a_1.md")) $remoteFiles
Check "no-derived-or-weeks" (-not $remoteFiles.Contains("_state") -and -not $remoteFiles.Contains("training/weeks")) $remoteFiles

# A second working copy simulates a web/remote edit.
$other = Join-Path $base "other"
Invoke-TestGit $base @("clone", $bare, $other) | Out-Null
Invoke-TestGit $other @("config", "user.name", "other") | Out-Null
Invoke-TestGit $other @("config", "user.email", "other@example.invalid") | Out-Null
$otherTarget = Join-Path $other "a\targets\a_1.md"
$otherText = [System.IO.File]::ReadAllText($otherTarget, [System.Text.Encoding]::UTF8).Replace("设计师，喜欢猫", "喜欢展览和手冲")
[System.IO.File]::WriteAllText($otherTarget, $otherText, (New-Object System.Text.UTF8Encoding($false)))
Invoke-TestGit $other @("add", "a/targets/a_1.md") | Out-Null
Invoke-TestGit $other @("commit", "-m", "remote edit") | Out-Null
Invoke-TestGit $other @("push", "origin", "main") | Out-Null
$pull = RunG @("pull", "-FlowRoot", $flow, "-ProfilesRoot", $profiles, "-UserId", "a")
$localText = [System.IO.File]::ReadAllText((Join-Path $profiles "a\targets\a_1.md"), [System.Text.Encoding]::UTF8)
Check "pull-remote-edit" ($pull.Contains("pulled") -and $localText.Contains("喜欢展览和手冲")) $pull

# Privacy scan blocks phone-like data before commit.
WriteProfile "a" "电话 13800138000"
$privacy = RunG @("push", "-FlowRoot", $flow, "-ProfilesRoot", $profiles, "-UserId", "a")
Check "privacy-blocks-commit" ($privacy.Contains("privacy scan blocked") -and $privacy.Contains("mobile_phone")) $privacy

# Public skill repository is rejected even before network access.
$public = RunG @("enable", "-FlowRoot", $flow, "-ProfilesRoot", $profiles, "-UserId", "a", "-Repo", "https://github.com/bansheng-dotcom/guaguawawa.git")
Check "public-remote-blocked" ($public.Contains("public skill repository is not allowed")) $public

# Restore into an empty directory from bare remote.
$restored = Join-Path $base "restored-users"
$restore = RunG @("restore", "-FlowRoot", $flow, "-ProfilesRoot", $restored, "-UserId", "a", "-Repo", $bare)
Check "restore-clones" ($restore.Contains("OK restored") -and (Test-Path (Join-Path $restored "a\targets\a_1.md"))) $restore
$current = [System.IO.File]::ReadAllText((Join-Path $flow "current-user.json"), [System.Text.Encoding]::UTF8) | ConvertFrom-Json
Check "restore-sets-current-user" ($current.current_user -eq "a") ($current | ConvertTo-Json -Compress)

# Offline commit stays local; a later remote change to the same file must stop on conflict, not force-overwrite.
$offlineRemote = Join-Path $base "offline-remote.git"
$offlineProfiles = Join-Path $base "offline-users"
New-Item -ItemType Directory -Path (Join-Path $offlineProfiles "a\targets") -Force | Out-Null
& git --no-pager init --bare -b main $offlineRemote | Out-Null
$offlineUser = Join-Path $offlineProfiles "a\user.json"
[System.IO.File]::WriteAllText($offlineUser, '{"user_id":"a"}', (New-Object System.Text.UTF8Encoding($false)))
$offlineTarget = Join-Path $offlineProfiles "a\targets\a_1.md"
[System.IO.File]::WriteAllText($offlineTarget, "base", (New-Object System.Text.UTF8Encoding($false)))
RunG @("enable", "-FlowRoot", $flow, "-ProfilesRoot", $offlineProfiles, "-UserId", "a", "-Repo", $offlineRemote) | Out-Null
$remoteClone = Join-Path $base "offline-other"
Invoke-TestGit $base @("clone", $offlineRemote, $remoteClone) | Out-Null
Invoke-TestGit $remoteClone @("config", "user.name", "other") | Out-Null
Invoke-TestGit $remoteClone @("config", "user.email", "other@example.invalid") | Out-Null
[System.IO.File]::WriteAllText((Join-Path $remoteClone "a\targets\a_1.md"), "remote change", (New-Object System.Text.UTF8Encoding($false)))
Invoke-TestGit $remoteClone @("add", "a/targets/a_1.md") | Out-Null
Invoke-TestGit $remoteClone @("commit", "-m", "remote change") | Out-Null
Invoke-TestGit $remoteClone @("push", "origin", "main") | Out-Null
# Go offline before the local edit so no fetch/rebase can consume the divergence.
$deadRemote = Join-Path $base "missing-remote.git"
Invoke-TestGit $offlineProfiles @("remote", "set-url", "origin", $deadRemote) | Out-Null
[System.IO.File]::WriteAllText($offlineTarget, "local offline change", (New-Object System.Text.UTF8Encoding($false)))
$offline = RunG @("push", "-FlowRoot", $flow, "-ProfilesRoot", $offlineProfiles, "-UserId", "a")
$localLogAfterOffline = Invoke-TestGit $offlineProfiles @("log", "--oneline", "-n", "3")
Check "offline-pending-preserved" ($offline.Contains("PENDING SYNC") -and $localLogAfterOffline.Contains("profile update")) $offline
# Restore reachable remote; rebase should conflict and preserve both histories.
Invoke-TestGit $offlineProfiles @("remote", "set-url", "origin", $offlineRemote) | Out-Null
$conflict = RunG @("now", "-FlowRoot", $flow, "-ProfilesRoot", $offlineProfiles, "-UserId", "a")
$conflictFiles = Invoke-TestGit $offlineProfiles @("diff", "--name-only", "--diff-filter=U")
Check "conflict-stops-without-force" ($conflict.Contains("conflict") -and $conflictFiles.Contains("a_1.md")) $conflict
$headLog = Invoke-TestGit $offlineProfiles @("log", "--oneline", "-n", "4")
Check "conflict-keeps-local-commit" $headLog.Contains("profile update") $headLog

# Bridge integration: profile update auto-commits and pushes when its root belongs to the configured repo.
$bridgeRemote = Join-Path $base "bridge-remote.git"
$bridgeProfiles = Join-Path $base "bridge-users"
New-Item -ItemType Directory -Path (Join-Path $bridgeProfiles "a\targets") -Force | Out-Null
& git --no-pager init --bare -b main $bridgeRemote | Out-Null
$bridgeUser = Join-Path $bridgeProfiles "a\user.json"
[System.IO.File]::WriteAllText($bridgeUser, '{"user_id":"a"}', (New-Object System.Text.UTF8Encoding($false)))
$bridgeTarget = Join-Path $bridgeProfiles "a\targets\a_1.md"
[System.IO.File]::WriteAllText($bridgeTarget, "initial", (New-Object System.Text.UTF8Encoding($false)))
RunG @("enable", "-FlowRoot", $flow, "-ProfilesRoot", $bridgeProfiles, "-UserId", "a", "-Repo", $bridgeRemote) | Out-Null
$profileScript = Join-Path $PSScriptRoot "..\scripts\profile.ps1"
$oldDisable = $env:MIKEY_DISABLE_GIT_SYNC
$oldFlow = $env:MIKEY_FLOW_ROOT
$env:MIKEY_DISABLE_GIT_SYNC = "0"
$env:MIKEY_FLOW_ROOT = $flow
try {
    $auto = & powershell -NoProfile -ExecutionPolicy Bypass -File $profileScript update -Root (Join-Path $bridgeProfiles "a\targets") -UserId a -Code a_1_女生特征 -Value "自动同步特征" 2>&1 | Out-String
} finally { $env:MIKEY_DISABLE_GIT_SYNC = $oldDisable; $env:MIKEY_FLOW_ROOT = $oldFlow }
Check "profile-auto-sync-output" ($auto.Contains("OK updated") -and $auto.Contains("synced")) $auto
$remoteLog = Invoke-TestGit $bridgeRemote @("log", "--oneline", "-n", "3")
Check "profile-auto-sync-pushed" $remoteLog.Contains("profile update") $remoteLog
$unrelatedRoot = Join-Path $base "unrelated-targets"
New-Item -ItemType Directory -Path $unrelatedRoot -Force | Out-Null
$beforeHead = (Invoke-TestGit $bridgeProfiles @("rev-parse", "HEAD")).Trim()
$env:MIKEY_DISABLE_GIT_SYNC = "0"
$env:MIKEY_FLOW_ROOT = $flow
try {
    & powershell -NoProfile -ExecutionPolicy Bypass -File $profileScript create -Root $unrelatedRoot -UserId a -Code a_9 2>&1 | Out-Null
} finally { $env:MIKEY_DISABLE_GIT_SYNC = $oldDisable; $env:MIKEY_FLOW_ROOT = $oldFlow }
$afterHead = (Invoke-TestGit $bridgeProfiles @("rev-parse", "HEAD")).Trim()
Check "explicit-outside-root-does-not-sync" ($beforeHead -eq $afterHead) "unrelated root changed configured repo"

Write-Output ""
Write-Output ("RESULT pass=" + $pass + " fail=" + $fail + " base=" + $base)
if ($fail -gt 0) { exit 1 } else { exit 0 }
