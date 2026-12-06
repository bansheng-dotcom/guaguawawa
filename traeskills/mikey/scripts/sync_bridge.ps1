function Invoke-ProfileSync {
    param(
        [Parameter(Mandatory = $true)][string]$FlowRoot,
        [ValidateSet("read", "before-write", "after-write")][string]$Phase,
        [string]$UserId = "",
        [string]$EffectiveRoot = "",
        [switch]$Offline
    )
    if ($NoSync -or $env:MIKEY_DISABLE_GIT_SYNC -eq "1") { return 0 }
    $configPath = Join-Path $FlowRoot "sync-config.json"
    if (-not (Test-Path -LiteralPath $configPath)) { return 0 }
    $config = $null
    try { $config = [System.IO.File]::ReadAllText($configPath, [System.Text.Encoding]::UTF8) | ConvertFrom-Json } catch { return 0 }
    if (-not $config -or $config.enabled -ne $true -or -not $config.profiles_root) { return 0 }
    $profilesRoot = [string]$config.profiles_root
    if ($EffectiveRoot) {
        try {
            $fullRoot = [System.IO.Path]::GetFullPath($EffectiveRoot)
            $fullProfiles = [System.IO.Path]::GetFullPath($profilesRoot)
            if (-not $fullRoot.StartsWith($fullProfiles, [System.StringComparison]::OrdinalIgnoreCase)) { return 0 }
        } catch { return 0 }
    }
    if ($Phase -eq "read") {
        $statePath = Join-Path $profilesRoot ".git\device-sync-state.json"
        if (Test-Path -LiteralPath $statePath) {
            try {
                $state = [System.IO.File]::ReadAllText($statePath, [System.Text.Encoding]::UTF8) | ConvertFrom-Json
                if ($state.last_pull -and $state.last_status -in @("pulled", "synced")) {
                    $last = [datetime]::ParseExact([string]$state.last_pull, "yyyy-MM-dd HH:mm:ss", [System.Globalization.CultureInfo]::InvariantCulture)
                    $interval = 60
                    if ($config.pull_interval_seconds) { $interval = [int]$config.pull_interval_seconds }
                    if (((Get-Date) - $last).TotalSeconds -lt $interval) { return 0 }
                }
            } catch { }
        }
    }
    $syncScript = Join-Path $PSScriptRoot "git_sync.ps1"
    $action = if ($Phase -eq "after-write") { "push" } else { "pull" }
    $args = @($action, "-FlowRoot", $FlowRoot, "-ProfilesRoot", $profilesRoot)
    if ($UserId) { $args += @("-UserId", $UserId) }
    if ($Offline) { $args += @("-Offline") }
    $oldEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $output = & powershell -NoProfile -ExecutionPolicy Bypass -File $syncScript @args 2>&1 | Out-String
        $code = $LASTEXITCODE
        if ($output.Trim()) { Write-Host $output.Trim() }
        if ($code -ne 0 -and $Phase -ne "after-write") {
            [Console]::WriteLine("FAIL sync stopped before write; resolve the reported sync/conflict state first")
            exit 1
        }
        return $code
    } finally { $ErrorActionPreference = $oldEap }
}
