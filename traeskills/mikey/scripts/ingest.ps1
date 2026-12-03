param(
    [string]$Path,
    [switch]$Force
)
$ErrorActionPreference = "Stop"

$root = Split-Path $PSScriptRoot -Parent
$inbox = Join-Path $root "references\inbox"
$cardsDir = Join-Path $root "references\cards"
$template = Join-Path $inbox "_template-card.md"

# Chinese frontmatter keys, built from code points to keep this script ASCII-safe
$kType = [string]([char]0x7C7B + [char]0x578B) + ":"
$kSrc = [string]([char]0x6765 + [char]0x6E90) + ":"
$kDate = [string]([char]0x65E5 + [char]0x671F) + ":"
$kCh = [string]([char]0x5173 + [char]0x8054 + [char]0x7AE0 + [char]0x8282) + ":"
$kStatus = [string]([char]0x72B6 + [char]0x6001) + ":"
$okStatus = [string]([char]0x0070 + [char]0x0065 + [char]0x006E + [char]0x0064 + [char]0x0069 + [char]0x006E + [char]0x0067)  # pending

if (-not $Path) {
    Write-Output "usage: ingest.ps1 -Path <inbox-item.md> [-Force]"
    $items = @(Get-ChildItem $inbox -File -Filter *.md | Where-Object { $_.Name -notmatch '^README|^_template|^draft-' })
    Write-Output ("pending items: " + $items.Count)
    $items | ForEach-Object { Write-Output ("  " + $_.Name) }
    exit 0
}
if (-not (Test-Path $Path)) { Write-Output ("FAIL file not found: " + $Path); exit 1 }

$text = [System.IO.File]::ReadAllText((Resolve-Path $Path), [System.Text.Encoding]::UTF8)
if ($text -notmatch '(?s)^---\s*\r?\n(.*?)\r?\n---') { Write-Output "FAIL no frontmatter block"; exit 1 }
$fm = $Matches[1]

$missing = @()
foreach ($pair in @(@("type", $kType), @("source", $kSrc), @("date", $kDate), @("chapters", $kCh), @("status", $kStatus))) {
    if ($fm -notmatch ('(?m)^\s*' + [regex]::Escape($pair[1]))) { $missing += $pair[0] }
}
if ($missing.Count -gt 0) { Write-Output ("FAIL missing frontmatter: " + ($missing -join ", ")); exit 1 }

$status = ($fm -split "`n" | Where-Object { $_ -match [regex]::Escape($kStatus) } | Select-Object -First 1) -replace ('.*' + [regex]::Escape($kStatus)), ''
if ($status.Trim() -ne $okStatus) { Write-Output ("WARN status = " + $status.Trim() + " (expected pending)") }

$src = ($fm -split "`n" | Where-Object { $_ -match [regex]::Escape($kSrc) } | Select-Object -First 1) -replace ('.*' + [regex]::Escape($kSrc)), ''
$ch = ($fm -split "`n" | Where-Object { $_ -match [regex]::Escape($kCh) } | Select-Object -First 1) -replace ('.*' + [regex]::Escape($kCh)), ''
$dt = ($fm -split "`n" | Where-Object { $_ -match [regex]::Escape($kDate) } | Select-Object -First 1) -replace ('.*' + [regex]::Escape($kDate)), ''

# title: first markdown heading, else file name
$title = (Split-Path $Path -Leaf) -replace '\.md$', ''
foreach ($line in ($text -split "`n")) {
    if ($line -match '^#\s+(.+)$') { $title = $Matches[1].Trim(); break }
}

# duplicate check by Chinese bigram overlap against every card
function Get-Bigrams([string]$s) {
    $s = [regex]::Replace($s, '\s', '')
    $set = @{}
    for ($i = 0; $i -lt $s.Length - 1; $i++) {
        $g = $s.Substring($i, 2)
        if ($g -match '^[\u4e00-\u9fa5]{2}$') { $set[$g] = 1 }
    }
    return $set
}
$body = $text
if ($text -match '(?s)^---.*?\r?\n---\s*(.*)$') { $body = $Matches[1] }
$a = Get-Bigrams $body
$scores = @()
foreach ($f in (Get-ChildItem $cardsDir -File | Where-Object { $_.Name -match '^\d{2}-.+\.md$' })) {
    $b = Get-Bigrams ([System.IO.File]::ReadAllText($f.FullName, [System.Text.Encoding]::UTF8))
    $inter = 0
    foreach ($k in $a.Keys) { if ($b.ContainsKey($k)) { $inter++ } }
    $union = $a.Count + $b.Count - $inter
    if ($union -gt 0) {
        $score = [math]::Round($inter / $union, 3)
        $scores += [pscustomobject]@{ Card = $f.Name; Score = $score }
    }
}
$top = $scores | Sort-Object Score -Descending | Select-Object -First 3
Write-Output "duplicate candidates (bigram jaccard):"
$top | ForEach-Object { Write-Output ("  " + $_.Card + "  " + $_.Score) }

# next card number + draft
$nums = @(Get-ChildItem $cardsDir -File | Where-Object { $_.Name -match '^(\d{2})-.+\.md$' } | ForEach-Object { [int]$_.Name.Substring(0, 2) })
$next = [int]((($nums | Measure-Object -Maximum).Maximum) + 1)
if ($next -gt 99) { Write-Output "FAIL card numbers exhausted"; exit 1 }
$nn = $next.ToString("00")

$tpl = [System.IO.File]::ReadAllText($template, [System.Text.Encoding]::UTF8)
$tpl = $tpl -replace 'NN', $nn
$tpl = $tpl -replace ([regex]::Escape($kSrc) + '\s*.*'), ($kSrc + " " + $src.Trim())
$tpl = $tpl -replace ([regex]::Escape($kDate) + '\s*.*'), ($kDate + " " + $dt.Trim())
$tpl = $tpl -replace ([regex]::Escape($kCh) + '\s*.*'), ($kCh + " " + $ch.Trim())
$tpl = $tpl -replace '(?m)^#\s+.*$', ('# ' + $title)

$draft = Join-Path $inbox ("draft-" + $nn + ".md")
if ((Test-Path $draft) -and -not $Force) { $draft = Join-Path $inbox ("draft-" + $nn + "-" + (Get-Date -Format 'HHmmss') + ".md") }
[System.IO.File]::WriteAllText($draft, $tpl, (New-Object System.Text.UTF8Encoding($false)))
Write-Output ("draft: " + $draft)
Write-Output ("next card number: " + $nn)
Write-Output "next: fill the 6 sections, verify sources, run scripts/validate.ps1, then set status to merged"
