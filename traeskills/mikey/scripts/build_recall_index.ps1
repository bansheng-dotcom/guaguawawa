$ErrorActionPreference = "Stop"
$root = Split-Path $PSScriptRoot -Parent
$dirs = @("references\cards", "references\book\chapters", "modules", "protocols")
$utf8 = New-Object System.Text.UTF8Encoding($false)
$tokens = New-Object 'System.Collections.Generic.Dictionary[string,System.Collections.Generic.List[string]]'

function Add-Token([string]$t, [string]$p) {
    if (-not $tokens.ContainsKey($t)) { $tokens[$t] = New-Object 'System.Collections.Generic.List[string]' }
    if (-not $tokens[$t].Contains($p)) { $tokens[$t].Add($p) }
}

$files = @()
foreach ($d in $dirs) {
    $full = Join-Path $root $d
    if (-not (Test-Path $full)) { continue }
    foreach ($f in @(Get-ChildItem $full -File -Filter *.md)) {
        $fn = $f.BaseName
        if ($fn -eq "INDEX" -or $fn.StartsWith("_")) { continue }
        $rel = $f.FullName.Substring($root.Length + 1) -replace '\\', '/'
        $files += $rel
        $t = [System.IO.File]::ReadAllText($f.FullName, [System.Text.Encoding]::UTF8)
        $head = $t
        if ($head.Length -gt 200) { $head = $head.Substring(0, 200) }
        $blob = $fn + " " + $head
        $clean = ($blob -replace '[^\p{L}\p{N}]', ' ')
        foreach ($w in @($clean -split '\s+')) {
            if (-not $w) { continue }
            if ($w -match '^[\u4e00-\u9fff]+$') {
                if ($w.Length -le 2) { Add-Token $w $rel }
                else { for ($i = 0; $i -lt $w.Length - 1; $i++) { Add-Token $w.Substring($i, 2) $rel } }
            }
            else { Add-Token $w.ToLower() $rel }
        }
    }
}

$map = [ordered]@{}
foreach ($k in $tokens.Keys) { $map[$k] = @($tokens[$k]) }
$obj = [ordered]@{
    schema = "recall-index-v1"
    generated = (Get-Date -Format "yyyy-MM-dd HH:mm:ss")
    file_count = $files.Count
    files = $files
    tokens = $map
}
$out = Join-Path $root "index\recall_index.json"
[System.IO.File]::WriteAllText($out, ($obj | ConvertTo-Json -Depth 5), $utf8)
Write-Output ("OK index files=" + $files.Count + " tokens=" + $tokens.Count + " path=" + $out)
