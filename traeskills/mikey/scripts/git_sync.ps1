param(
    [Parameter(Position = 0)]
    [ValidateSet("enable", "restore", "pull", "push", "now", "status", "off", "rebuild-derived", "scan")]
    [string]$Action = "status",
    [string]$Repo,
    [string]$FlowRoot = "",
    [string]$UserId = "",
    [string]$ProfilesRoot,
    [string]$Root = "",
    [string]$TrainingRoot,
    [string]$SelfRoot,
    [string]$TargetsRoot,
    [switch]$Offline,
    [switch]$Json,
    [switch]$AllowPublicRemote,
    [switch]$ConfirmedPrivate,
    [switch]$EnableNetwork
)

$ErrorActionPreference = "Stop"
$script:SyncWarnings = @()
$script:SyncEnabled = $false

function NowStamp { return (Get-Date -Format "yyyy-MM-dd HH:mm:ss") }
function Utf8 { return (New-Object System.Text.UTF8Encoding($false)) }
function Read-Text([string]$path) {
    if (-not (Test-Path -LiteralPath $path)) { return "" }
    return [System.IO.File]::ReadAllText($path, [System.Text.Encoding]::UTF8)
}
function Write-Text([string]$path, [string]$text) {
    $dir = Split-Path $path -Parent
    if ($dir -and -not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    [System.IO.File]::WriteAllText($path, $text, (Utf8))
}
function Add-Warning([string]$message) {
    $script:SyncWarnings += $message
    [Console]::WriteLine("WARN " + $message)
}
function Fail-Sync([string]$message) {
    Write-Output ("FAIL sync: " + $message)
    exit 1
}
function Get-FlowRoot {
    if ($FlowRoot) { return $FlowRoot }
    if ($env:MIKEY_FLOW_ROOT) { return [string]$env:MIKEY_FLOW_ROOT }
    return (Join-Path $env:USERPROFILE ".natural-flow")
}
function Get-DefaultProfilesRoot { return (Join-Path (Get-FlowRoot) "users") }
function Get-ConfigPath { return (Join-Path (Get-FlowRoot) "sync-config.json") }
function Get-DeviceStatePath {
    if ($ProfilesRoot) { return (Join-Path $ProfilesRoot ".git\device-sync-state.json") }
    return (Join-Path (Get-FlowRoot) "sync-state.json")
}

$flowRoot = Get-FlowRoot
$configPath = Get-ConfigPath
$deviceStatePath = Get-DeviceStatePath
$policyPath = Join-Path $PSScriptRoot "..\references\profile_sync_policy.json"
if (-not (Test-Path -LiteralPath $policyPath)) { Fail-Sync "policy missing: $policyPath" }
$policy = Read-Text $policyPath | ConvertFrom-Json

if (-not $ProfilesRoot) {
    if (Test-Path -LiteralPath $configPath) {
        try {
            $cfg = Read-Text $configPath | ConvertFrom-Json
            if ($cfg.profiles_root) { $ProfilesRoot = [string]$cfg.profiles_root }
        } catch { }
    }
}
if (-not $ProfilesRoot) { $ProfilesRoot = Get-DefaultProfilesRoot }

$currentUserPath = Join-Path $flowRoot "current-user.json"
if (-not $UserId -and (Test-Path -LiteralPath $currentUserPath)) {
    try { $UserId = [string](Read-Text $currentUserPath | ConvertFrom-Json).current_user } catch { }
}
if ($UserId -and $UserId -notmatch '^[A-Za-z0-9_-]{1,32}$') { Fail-Sync "invalid UserId" }

function Read-Config {
    if (-not (Test-Path -LiteralPath $configPath)) { return $null }
    try { return (Read-Text $configPath | ConvertFrom-Json) } catch { return $null }
}
function Save-DeviceState([hashtable]$values) {
    try {
        $state = [ordered]@{}
        if (Test-Path -LiteralPath $deviceStatePath) {
            try {
                $old = Read-Text $deviceStatePath | ConvertFrom-Json
                foreach ($p in $old.PSObject.Properties) { $state[$p.Name] = $p.Value }
            } catch { }
        }
        foreach ($k in $values.Keys) { $state[$k] = $values[$k] }
        $state.updated = NowStamp
        Write-Text $deviceStatePath ($state | ConvertTo-Json -Depth 5)
    } catch {
        # Device sync state is optional telemetry; never block the profile write or Git operation.
    }
}
function ConvertTo-GitArgument([string]$value) {
    if ($null -eq $value) { return '""' }
    $sb = New-Object System.Text.StringBuilder
    [void]$sb.Append('"')
    $backslashes = 0
    foreach ($ch in $value.ToCharArray()) {
        if ($ch -eq '\') { $backslashes++; continue }
        if ($ch -eq '"') {
            [void]$sb.Append('\', ($backslashes * 2 + 1))
            [void]$sb.Append('"')
            $backslashes = 0
            continue
        }
        if ($backslashes -gt 0) { [void]$sb.Append('\', $backslashes); $backslashes = 0 }
        [void]$sb.Append($ch)
    }
    if ($backslashes -gt 0) { [void]$sb.Append('\', ($backslashes * 2)) }
    [void]$sb.Append('"')
    return $sb.ToString()
}
function Invoke-Git([string[]]$Arguments, [string]$Cwd = $ProfilesRoot, [int]$TimeoutSeconds = 45) {
    $gitCommand = Get-Command git -ErrorAction SilentlyContinue
    if (-not $gitCommand) { throw "git_not_installed" }
    if (-not (Test-Path -LiteralPath $Cwd)) { throw "git_cwd_missing: $Cwd" }
    $psi = New-Object System.Diagnostics.ProcessStartInfo
    $psi.FileName = $gitCommand.Source
    $psi.WorkingDirectory = $Cwd
    $psi.UseShellExecute = $false
    $psi.CreateNoWindow = $true
    $psi.RedirectStandardOutput = $true
    $psi.RedirectStandardError = $true
    $psi.EnvironmentVariables["GIT_TERMINAL_PROMPT"] = "0"
    $psi.EnvironmentVariables["GIT_ASKPASS"] = ""
    $argLine = "--no-pager " + (($Arguments | ForEach-Object { ConvertTo-GitArgument ([string]$_) }) -join " ")
    $psi.Arguments = $argLine
    $process = New-Object System.Diagnostics.Process
    $process.StartInfo = $psi
    try {
        [void]$process.Start()
        $stdoutTask = $process.StandardOutput.ReadToEndAsync()
        $stderrTask = $process.StandardError.ReadToEndAsync()
        if (-not $process.WaitForExit($TimeoutSeconds * 1000)) {
            try { $process.Kill() } catch { }
            throw "git_timeout"
        }
        $process.WaitForExit()
        $stdout = $stdoutTask.Result
        $stderr = $stderrTask.Result
        if ($process.ExitCode -ne 0) {
            $errorOutput = ($stdout + "`n" + $stderr).Trim()
            throw ("git_exit_" + $process.ExitCode + ": " + $errorOutput)
        }
        return $stdout.Trim()
    } finally {
        $process.Dispose()
    }
}
function Test-GitRepo {
    if (-not (Test-Path -LiteralPath $ProfilesRoot)) { return $false }
    try { $null = Invoke-Git @("rev-parse", "--git-dir") -TimeoutSeconds 10; return $true } catch { return $false }
}
function Get-RemoteUrl {
    try { return (Invoke-Git @("remote", "get-url", "origin") -TimeoutSeconds 10).Trim() } catch { return "" }
}
function Assert-SafeRemote([string]$url) {
    if (-not $url) { return }
    foreach ($blocked in @($policy.public_remote_blocklist)) {
        if ($url -match [regex]::Escape($blocked) -and -not $AllowPublicRemote) {
            Fail-Sync "public skill repository is not allowed for profiles: $blocked"
        }
    }
    if ($url -match 'https://[^/@\s]+:[^/@\s]+@') { Fail-Sync "credentials must not be embedded in remote URL" }
}
function Assert-PrivateRemote([string]$url) {
    if (-not $url) { return }
    Assert-SafeRemote $url
    if ($url -notmatch 'github\.com[:/]([^/]+)/([^/.]+?)(?:\.git)?$') { return }
    $cfg = Read-Config
    if ($ConfirmedPrivate -or ($cfg -and $cfg.private_confirmed -eq $true)) { return }
    $owner = $Matches[1]
    $repo = $Matches[2]
    try {
        $api = "https://api.github.com/repos/$owner/$repo"
        $response = Invoke-RestMethod -Uri $api -Method Get -TimeoutSec 15 -UseBasicParsing -Headers @{ "User-Agent" = "natural-flow-profile-sync" }
        if ($response.private -ne $true -and -not $AllowPublicRemote) { Fail-Sync "GitHub repository is public; profiles require a private repository" }
        if ($response.private -eq $true) { return }
    } catch { }
    Fail-Sync "cannot verify that GitHub repository is private; confirm it in GitHub browser and rerun with -ConfirmedPrivate"
}
function Get-RepoRelativeFiles {
    $files = @()
    foreach ($pattern in @($policy.allowed_paths)) {
        $leaf = Split-Path $pattern -Leaf
        $parentPattern = (Split-Path $pattern -Parent) -replace '/', '\'
        $relativeDir = ""
        if ($parentPattern -match '^\*\\.+') { $relativeDir = $parentPattern.Substring(2) }
        elseif ($parentPattern -ne '*') { continue }
        foreach ($userDir in @(Get-ChildItem -LiteralPath $ProfilesRoot -Directory -ErrorAction SilentlyContinue)) {
            $dir = if ($relativeDir) { Join-Path $userDir.FullName $relativeDir } else { $userDir.FullName }
            if (-not (Test-Path -LiteralPath $dir)) { continue }
            $items = @()
            if ($leaf -like "*.*") {
                $filter = $leaf.Replace("*", "*")
                $items = @(Get-ChildItem -LiteralPath $dir -File -Filter $filter -ErrorAction SilentlyContinue)
            }
            foreach ($f in $items) {
                $full = $f.FullName
                $rel = $full.Substring($ProfilesRoot.Length).TrimStart('\', '/') -replace '\\', '/'
                $excluded = $false
                foreach ($ex in @($policy.excluded_path_patterns)) {
                    $exRegex = '^' + [regex]::Escape($ex).Replace('\*', '.*') + '$'
                    if ($rel -match $exRegex) { $excluded = $true; break }
                }
                if (-not $excluded -and $files -notcontains $rel) { $files += $rel }
            }
        }
    }
    return @($files | Sort-Object -Unique)
}
function Assert-Privacy([string[]]$paths) {
    $hits = @()
    foreach ($rel in $paths) {
        $full = Join-Path $ProfilesRoot ($rel -replace '/', '\')
        if (-not (Test-Path -LiteralPath $full)) { continue }
        $text = Read-Text $full
        $lineNo = 0
        foreach ($line in ($text -split "\r?\n")) {
            $lineNo++
            foreach ($rule in @($policy.privacy_patterns)) {
                if ($line -match $rule.regex) {
                    $hits += ($rel + ":" + $lineNo + ":" + $rule.name)
                }
            }
        }
    }
    if ($hits.Count -gt 0) {
        Fail-Sync ("privacy scan blocked commit; " + ($hits | Select-Object -First 10) -join "; ")
    }
}
function Get-ConflictFiles {
    try {
        $out = Invoke-Git @("diff", "--name-only", "--diff-filter=U") -TimeoutSeconds 10
        return @($out -split "\r?\n" | Where-Object { $_.Trim() })
    } catch { return @() }
}
function Assert-NoConflict {
    $conflicts = Get-ConflictFiles
    if ($conflicts.Count -gt 0) { Fail-Sync ("unresolved merge conflicts: " + ($conflicts -join ", ")) }
}
function Get-PendingCount {
    try {
        $upstream = (Invoke-Git @("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}") -TimeoutSeconds 10).Trim()
        if (-not $upstream) { return 0 }
        $out = Invoke-Git @("rev-list", "--count", ($upstream + "..HEAD")) -TimeoutSeconds 10
        return [int]($out.Trim())
    } catch { return 0 }
}
function Initialize-Repo([string]$remote) {
    if (-not (Test-Path -LiteralPath $ProfilesRoot)) { New-Item -ItemType Directory -Path $ProfilesRoot -Force | Out-Null }
    if (-not (Test-GitRepo)) { $null = Invoke-Git @("init", "-b", "main") }
    $null = Invoke-Git @("config", "user.name", "natural-flow-profile-bot")
    $null = Invoke-Git @("config", "user.email", "profile-bot@users.noreply.github.com")
    $null = Invoke-Git @("config", "core.autocrlf", "false")
    $null = Invoke-Git @("config", "core.eol", "lf")
    $null = Invoke-Git @("config", "pull.rebase", "true")
    $null = Invoke-Git @("config", "push.default", "simple")
    $gitignore = @"
current-user.json
sync-state.json
sync-config.json
.sync/
*/.sync/
**/sync-device-state.json
**/_state/
**/_index.md
**/_template.md
**/snapshots/
**/logs/
**/training/weeks/
*.tmp
*.lock
"@
    Write-Text (Join-Path $ProfilesRoot ".gitignore") $gitignore
    $attributes = @"
*.jsonl merge=union
*.md text eol=lf
*.json text eol=lf
"@
    Write-Text (Join-Path $ProfilesRoot ".gitattributes") $attributes
    $readme = "# Natural Flow Profiles`n`nPrivate, de-identified user training and target records. Do not commit real names, contact details, credentials, media attachments, or raw chat exports.`n"
    if (-not (Test-Path -LiteralPath (Join-Path $ProfilesRoot "README.md"))) { Write-Text (Join-Path $ProfilesRoot "README.md") $readme }
    if ($remote) {
        Assert-SafeRemote $remote
        $existing = Get-RemoteUrl
        if (-not $existing) { $null = Invoke-Git @("remote", "add", "origin", $remote) }
        elseif ($existing -ne $remote) { Fail-Sync "origin differs; refusing to replace it automatically" }
    }
}
function Save-SyncConfig([string]$remote) {
    $cfg = [ordered]@{
        schema = "profile-sync-config-v1"
        enabled = $true
        profiles_root = $ProfilesRoot
        remote = $remote
        private_confirmed = [bool]$ConfirmedPrivate
        pull_interval_seconds = [int]$policy.pull_interval_seconds
        updated = NowStamp
    }
    Write-Text $configPath ($cfg | ConvertTo-Json -Depth 4)
}
function Invoke-Pull([switch]$Force) {
    if (-not (Test-GitRepo)) { return "disabled" }
    Assert-NoConflict
    $remote = Get-RemoteUrl
    if (-not $remote) { return "no_remote" }
    Assert-SafeRemote $remote
    $pending = Get-PendingCount
    if ($pending -gt 0) {
        Add-Warning "local pending commits exist; pull deferred until rebase/push"
        return "pending"
    }
    try {
        $null = Invoke-Git @("fetch", "origin") -TimeoutSeconds 45
        $hasHead = $true
        try { $null = Invoke-Git @("rev-parse", "--verify", "HEAD") -TimeoutSeconds 10 } catch { $hasHead = $false }
        if (-not $hasHead) {
            Save-DeviceState @{ last_pull = NowStamp; last_status = "empty_remote"; last_error = "" }
            return "empty_remote"
        }
        $branch = (Invoke-Git @("branch", "--show-current") -TimeoutSeconds 10).Trim()
        if (-not $branch) { $branch = "main" }
        $null = Invoke-Git @("pull", "--ff-only", "origin", $branch) -TimeoutSeconds 45
        Save-DeviceState @{ last_pull = NowStamp; last_status = "pulled"; last_error = "" }
        return "pulled"
    } catch {
        Save-DeviceState @{ last_status = "pull_failed"; last_error = $_.Exception.Message }
        Add-Warning ("pull failed; using local copy: " + $_.Exception.Message)
        return "offline"
    }
}
function Invoke-Push {
    if (-not (Test-GitRepo)) { return "disabled" }
    Assert-NoConflict
    $remote = Get-RemoteUrl
    if (-not $remote) { return "no_remote" }
    Assert-SafeRemote $remote
    $files = @(Get-RepoRelativeFiles)
    foreach ($rootFile in @(".gitignore", ".gitattributes", "README.md")) {
        if (Test-Path -LiteralPath (Join-Path $ProfilesRoot $rootFile)) { $files += $rootFile }
    }
    $files = @($files | Sort-Object -Unique)
    Assert-Privacy $files
    $changed = @()
    if ($files.Count -gt 0) {
        $statusArgs = @("status", "--porcelain", "--") + $files
        $status = Invoke-Git $statusArgs -TimeoutSeconds 15
        if ($status.Trim()) {
            $addArgs = @("add", "--") + $files
            $null = Invoke-Git $addArgs -TimeoutSeconds 20
            $null = Invoke-Git @("commit", "-m", ("profile update " + (Get-Date -Format "yyyy-MM-dd HH:mm:ss"))) -TimeoutSeconds 30
            $changed += $files
        }
    }
    $branch = (Invoke-Git @("branch", "--show-current") -TimeoutSeconds 10).Trim()
    if (-not $branch) { $branch = "main" }
    try {
        $null = Invoke-Git @("fetch", "origin") -TimeoutSeconds 45
        $upstream = try { (Invoke-Git @("rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{u}") -TimeoutSeconds 10).Trim() } catch { "" }
        if ($upstream) {
            $null = Invoke-Git @("rebase", "origin/$branch") -TimeoutSeconds 45
            Assert-NoConflict
        }
        $null = Invoke-Git @("push", "-u", "origin", $branch) -TimeoutSeconds 60
        $commit = (Invoke-Git @("rev-parse", "HEAD") -TimeoutSeconds 10).Trim()
        Save-DeviceState @{ last_push = NowStamp; last_commit = $commit; last_status = "synced"; pending = 0; last_error = "" }
        [Console]::WriteLine("OK sync synced commit=" + $commit)
        return "synced"
    } catch {
        $conflicts = Get-ConflictFiles
        $pending = Get-PendingCount
        Save-DeviceState @{ last_status = $(if ($conflicts.Count) { "conflict" } else { "pending" }); pending = $pending; last_error = $_.Exception.Message }
        if ($conflicts.Count -gt 0) {
            Add-Warning ("CONFLICT sync conflict; resolve manually then run sync now. Files: " + ($conflicts -join ", "))
            return "conflict"
        }
        Add-Warning ("PENDING SYNC saved locally: " + $_.Exception.Message)
        return "pending"
    }
}
function Show-Status {
    $isRepo = Test-GitRepo
    $remote = if ($isRepo) { Get-RemoteUrl } else { "" }
    $pending = if ($isRepo) { Get-PendingCount } else { 0 }
    $commit = ""
    if ($isRepo) { try { $commit = (Invoke-Git @("rev-parse", "HEAD") -TimeoutSeconds 10).Trim() } catch { } }
    $device = $null
    if (Test-Path -LiteralPath $deviceStatePath) { try { $device = Read-Text $deviceStatePath | ConvertFrom-Json } catch { } }
    $obj = [ordered]@{
        enabled = [bool](Read-Config)
        repo = $isRepo
        profiles_root = $ProfilesRoot
        remote = $remote
        user_id = $UserId
        commit = $commit
        pending = $pending
        conflicts = @(Get-ConflictFiles)
        last_pull = if ($device) { $device.last_pull } else { "" }
        last_push = if ($device) { $device.last_push } else { "" }
        last_status = if ($device) { $device.last_status } else { "not_initialized" }
    }
    if ($Json) { Write-Output ($obj | ConvertTo-Json -Depth 5 -Compress) }
    else {
        Write-Output ("sync=" + $obj.last_status + " repo=" + $obj.repo + " pending=" + $pending + " user=" + $UserId)
        Write-Output ("  root=" + $ProfilesRoot)
        Write-Output ("  remote=" + $remote)
        Write-Output ("  commit=" + $commit)
        if ($obj.conflicts.Count -gt 0) { Write-Output ("  conflicts=" + ($obj.conflicts -join ", ")) }
    }
    if ($obj.conflicts.Count -gt 0) { exit 1 }
}

switch ($Action) {
    "enable" {
        if (-not $Repo) { Fail-Sync "enable needs -Repo <private-git-url>" }
        Assert-PrivateRemote $Repo
        Initialize-Repo $Repo
        Save-SyncConfig $Repo
        Write-Output ("OK sync enabled root=" + $ProfilesRoot)
        $null = Invoke-Pull
        $pushResult = Invoke-Push
        Write-Output ("OK enable push=" + $pushResult)
    }
    "restore" {
        if (-not $Repo) { Fail-Sync "restore needs -Repo <private-git-url>" }
        Assert-PrivateRemote $Repo
        if (Test-Path -LiteralPath $ProfilesRoot) {
            if (Test-GitRepo) { Fail-Sync "profiles root is already a git repo; use pull/status instead" }
            $existing = @(Get-ChildItem -LiteralPath $ProfilesRoot -Force)
            if ($existing.Count -gt 0) { Fail-Sync "restore target is non-empty and not a git repo; choose an empty -ProfilesRoot or back up first" }
        }
        $parent = Split-Path $ProfilesRoot -Parent
        if (-not (Test-Path -LiteralPath $parent)) { New-Item -ItemType Directory -Path $parent -Force | Out-Null }
        $null = Invoke-Git @("clone", $Repo, $ProfilesRoot) -Cwd $parent -TimeoutSeconds 120
        Initialize-Repo ""
        Save-SyncConfig $Repo
        if ($UserId) {
            $current = [ordered]@{ current_user = $UserId; updated = NowStamp }
            Write-Text $currentUserPath ($current | ConvertTo-Json -Depth 3)
        }
        Write-Output ("OK restored " + $ProfilesRoot)
        Show-Status
    }
    "pull" { $r = Invoke-Pull; Write-Output ("OK pull result=" + $r) }
    "push" { $r = Invoke-Push; if ($r -eq "conflict") { exit 1 } }
    "now" {
        $null = Invoke-Pull
        $r = Invoke-Push
        if ($r -eq "conflict") { exit 1 }
    }
    "scan" { $files = @(Get-RepoRelativeFiles); Assert-Privacy $files; Write-Output ("OK privacy scan files=" + $files.Count) }
    "status" { Show-Status }
    "off" {
        if (Test-Path -LiteralPath $configPath) {
            $cfg = Read-Config
            $cfg.enabled = $false
            $cfg.updated = NowStamp
            Write-Text $configPath ($cfg | ConvertTo-Json -Depth 4)
        }
        Write-Output "OK sync disabled; local files retained"
    }
    "rebuild-derived" {
        $selfScript = Join-Path $PSScriptRoot "self_profile.ps1"
        if (-not $UserId) { Fail-Sync "rebuild-derived needs -UserId" }
        $userRoot = Join-Path $ProfilesRoot $UserId
        $tr = Join-Path $userRoot "training"
        $sr = Join-Path $userRoot "self"
        & powershell -NoProfile -ExecutionPolicy Bypass -File $selfScript rebuild-state -Root $sr -TrainingRoot $tr -UserId $UserId
        if ($LASTEXITCODE -ne 0) { Fail-Sync "training state rebuild failed" }
        $profileScript = Join-Path $PSScriptRoot "profile.ps1"
        & powershell -NoProfile -ExecutionPolicy Bypass -File $profileScript state -Root (Join-Path $userRoot "targets") -UserId $UserId -NoSync
        if ($LASTEXITCODE -ne 0) { Fail-Sync "target state rebuild failed" }
        Write-Output "OK derived state rebuilt"
    }
    default { Fail-Sync "unknown action" }
}
