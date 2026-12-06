$ErrorActionPreference = "Stop"
$env:MIKEY_DISABLE_GIT_SYNC = "1"
$tests = @(
    "profile.Tests.ps1",
    "schema.Tests.ps1",
    "output_contract.Tests.ps1",
    "self_profile.Tests.ps1",
    "learning.Tests.ps1",
    "field_training.Tests.ps1",
    "training.Tests.ps1",
    "git_sync.Tests.ps1",
    "hygiene.Tests.ps1",
    "upgrade.Tests.ps1"
)
$failed = 0
foreach ($t in $tests) {
    $p = Join-Path $PSScriptRoot $t
    Write-Output ("=== " + $t + " ===")
    if (-not (Test-Path $p)) { Write-Output "MISSING"; $failed++; continue }
    $out = & powershell -NoProfile -ExecutionPolicy Bypass -File $p 2>&1 | Out-String
    Write-Output $out.TrimEnd()
    if ($LASTEXITCODE -ne 0) { $failed++ }
}
Write-Output ""
Write-Output ("ALL TESTS failed_suites=" + $failed + " total=" + $tests.Count)
if ($failed -gt 0) { exit 1 } else { exit 0 }
