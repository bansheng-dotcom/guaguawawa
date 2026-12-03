$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$claimSchemaPath = Join-Path $root "schemas\claim.schema.json"
$sourceSchemaPath = Join-Path $root "schemas\source.schema.json"
$claimsPath = Join-Path $root "references\claims.jsonl"
$sourcesPath = Join-Path $root "references\sources.json"
$cardsDir = Join-Path $root "references\cards"

$pass = 0
$fail = 0
function Check([string]$name, [bool]$cond, [string]$detail) {
    if ($cond) { $script:pass++; Write-Output ("PASS " + $name) }
    else { $script:fail++; Write-Output ("FAIL " + $name + " :: " + $detail) }
}

# schemas parse
$cs = [System.IO.File]::ReadAllText($claimSchemaPath, [System.Text.Encoding]::UTF8) | ConvertFrom-Json
$ss = [System.IO.File]::ReadAllText($sourceSchemaPath, [System.Text.Encoding]::UTF8) | ConvertFrom-Json
Check "schemas-parse" ($cs.required -contains "quote" -and $ss.required -contains "sha256") "schema required missing"

# claims load
$claims = @()
foreach ($l in [System.IO.File]::ReadAllLines($claimsPath, [System.Text.Encoding]::UTF8)) {
    if ($l.Trim() -ne "") { $claims += ($l | ConvertFrom-Json) }
}
Check "claims>=144" ($claims.Count -ge 144) ("claims=" + $claims.Count)

# per card >=3
$per = @{}
foreach ($c in $claims) {
    $card = ($c.locator -split "#")[0]
    if (-not $per.ContainsKey($card)) { $per[$card] = 0 }
    $per[$card]++
}
$below = @($per.Keys | Where-Object { $per[$_] -lt 3 })
Check "each-card>=3" ($below.Count -eq 0) ("below3=" + ($below -join ","))

# quote verbatim
$badQuote = @()
foreach ($c in $claims) {
    $card = ($c.locator -split "#")[0]
    $cp = Join-Path $cardsDir $card
    if (-not (Test-Path $cp)) { $badQuote += $c.locator; continue }
    $ct = [System.IO.File]::ReadAllText($cp, [System.Text.Encoding]::UTF8)
    if (-not $ct.Contains($c.quote)) { $badQuote += $c.locator }
}
Check "quotes-verbatim" ($badQuote.Count -eq 0) ("bad=" + ($badQuote -join ";"))

# negative: fake quote rejected
$fake = [PSCustomObject]@{ claim_type = "direct"; claim = "fake"; quote = "这句绝对不在卡里XYZ"; locator = ($claims[0].locator) }
$fakeCard = ($fake.locator -split "#")[0]
$fakeText = [System.IO.File]::ReadAllText((Join-Path $cardsDir $fakeCard), [System.Text.Encoding]::UTF8)
Check "negative-fake-quote" (-not $fakeText.Contains($fake.quote)) "fake quote unexpectedly accepted"

# negative: missing sha256
$src = [System.IO.File]::ReadAllText($sourcesPath, [System.Text.Encoding]::UTF8) | ConvertFrom-Json
$badSrc = [PSCustomObject]@{ source_id = "x"; size_bytes = 1; status = "complete"; aliases = @() }
$required = @($ss.required)
$missing = @($required | Where-Object { $badSrc.PSObject.Properties.Name -notcontains $_ })
Check "negative-missing-sha256" ($missing -contains "sha256") ("missing=" + ($missing -join ","))

# negative: invalid claim_type
$validTypes = @($cs.properties.claim_type.enum)
Check "negative-bad-claim-type" ($validTypes -notcontains "guess") ("enum=" + ($validTypes -join ","))

Write-Output ""
Write-Output ("RESULT pass=" + $pass + " fail=" + $fail + " claims=" + $claims.Count + " sources=" + @($src.sources).Count)
if ($fail -gt 0) { exit 1 } else { exit 0 }
