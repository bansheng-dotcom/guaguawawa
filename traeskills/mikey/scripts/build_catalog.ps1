param([switch]$Check, [string]$Root)

$ErrorActionPreference = "Stop"
if (-not $Root -or $Root.Trim() -eq "") { $root = Split-Path -Parent $PSScriptRoot } else { $root = $Root }
$modDir = Join-Path $root "modules"
$indexDir = Join-Path $root "index"

$required = @("module_id", "title", "triggers", "priority", "load_when", "source_layer")
$files = @(Get-ChildItem $modDir -File -Filter *.md | Sort-Object Name)
$mods = @()
$ids = @{}
$err = 0

foreach ($f in $files) {
    $t = [System.IO.File]::ReadAllText($f.FullName, [System.Text.Encoding]::UTF8)
    $lines = @($t -split "\r?\n")
    if ($lines.Count -lt 2 -or $lines[0].Trim() -ne "---") {
        Write-Output ("FAIL no frontmatter: " + $f.Name); $err++; continue
    }
    $end = -1
    for ($i = 1; $i -lt $lines.Count; $i++) {
        if ($lines[$i].Trim() -eq "---") { $end = $i; break }
    }
    if ($end -lt 0) { Write-Output ("FAIL unterminated frontmatter: " + $f.Name); $err++; continue }
    $fm = @{}
    for ($i = 1; $i -lt $end; $i++) {
        if ($lines[$i] -match '^([a-z_]+):\s*(.*)$') { $fm[$Matches[1]] = $Matches[2].Trim() }
    }
    $missing = @($required | Where-Object { -not $fm.ContainsKey($_) -or $fm[$_] -eq "" })
    if ($missing.Count -gt 0) { Write-Output ("FAIL " + $f.Name + " missing: " + ($missing -join ",")); $err++; continue }
    if ($fm["module_id"] -notmatch '^[a-z0-9][a-z0-9-]*$') { Write-Output ("FAIL " + $f.Name + " bad module_id: " + $fm["module_id"]); $err++; continue }
    $prio = 0
    if (-not [int]::TryParse($fm["priority"], [ref]$prio) -or $prio -lt 0 -or $prio -gt 100) { Write-Output ("FAIL " + $f.Name + " bad priority: " + $fm["priority"]); $err++; continue }
    if ($ids.ContainsKey($fm["module_id"])) { Write-Output ("FAIL duplicate module_id: " + $fm["module_id"]); $err++; continue }
    $ids[$fm["module_id"]] = $true
    $tr = $fm["triggers"].Trim()
    if ($tr.StartsWith("[") -and $tr.EndsWith("]")) { $tr = $tr.Substring(1, $tr.Length - 2) }
    $arr = @($tr -split "," | ForEach-Object { $_.Trim() } | Where-Object { $_ -ne "" })
    $mods += [PSCustomObject]@{
        module_id    = $fm["module_id"]
        title        = $fm["title"]
        triggers     = $arr
        priority     = $prio
        load_when    = $fm["load_when"]
        source_layer = $fm["source_layer"]
        path         = "modules/" + $f.Name
    }
}

if ($err -gt 0) { Write-Output ("FAILED errors=" + $err); exit 1 }

$catalog = [PSCustomObject]@{
    schema  = "module-catalog-v1"
    count   = $mods.Count
    modules = $mods
}

if (-not $Check) {
    if (-not (Test-Path $indexDir)) { New-Item -ItemType Directory -Path $indexDir -Force | Out-Null }
    $json = $catalog | ConvertTo-Json -Depth 6
    [System.IO.File]::WriteAllText((Join-Path $indexDir "module_catalog.json"), $json, (New-Object System.Text.UTF8Encoding($false)))
    Write-Output ("OK wrote index/module_catalog.json modules=" + $mods.Count)
} else {
    Write-Output ("OK check modules=" + $mods.Count)
}
exit 0
