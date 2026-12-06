# validate.ps1 - structure & consistency self-check for the mikey skill
# Usage: powershell -NoProfile -ExecutionPolicy Bypass -File scripts\validate.ps1
# ASCII-only source on purpose (PowerShell 5 reads BOM-less scripts as ANSI).

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$fail = 0
$warn = 0

function Ok($m)   { Write-Host ("  OK    " + $m) }
function Bad($m)  { Write-Host ("  FAIL  " + $m) -ForegroundColor Red; $script:fail++ }
function Warn($m) { Write-Host ("  WARN  " + $m) -ForegroundColor Yellow; $script:warn++ }
function Head($m) { Write-Host (""); Write-Host ("[" + $m + "]") -ForegroundColor Cyan }

$utf8 = New-Object System.Text.UTF8Encoding($false)
$utf8strict = New-Object System.Text.UTF8Encoding($false, $true)

function Read-Text($p) { [System.IO.File]::ReadAllText($p, [System.Text.Encoding]::UTF8) }

# ---------- 1. name alignment ----------
Head "1. name alignment (dir / SKILL.md / skill.yaml)"
$dirName = Split-Path $root -Leaf
$skillPath = Join-Path $root "SKILL.md"
$yamlPath = Join-Path $root "skill.yaml"
$skillLines = [System.IO.File]::ReadAllLines($skillPath, [System.Text.Encoding]::UTF8)
$yamlText = Read-Text $yamlPath

if ($skillLines[0] -ne "---") { Bad "SKILL.md does not start with ---" } else { Ok "SKILL.md starts with ---" }

$fmEnd = -1
for ($i = 1; $i -lt $skillLines.Count; $i++) {
    if ($skillLines[$i].Trim() -eq "---") { $fmEnd = $i; break }
}
if ($fmEnd -lt 0) { Bad "frontmatter closing --- not found" }
else {
    $keys = @()
    for ($i = 1; $i -lt $fmEnd; $i++) {
        if ($skillLines[$i] -match '^([A-Za-z_][A-Za-z0-9_\-]*):') { $keys += $Matches[1] }
    }
    if ($keys.Count -eq 2 -and $keys -contains "name" -and $keys -contains "description") {
        Ok ("frontmatter keys = " + ($keys -join ", "))
    } else {
        Bad ("frontmatter keys unexpected: " + ($keys -join ", "))
    }
}

$skillName = ""
foreach ($l in $skillLines[0..([Math]::Max(0, $fmEnd))]) {
    if ($l -match '^name:\s*(\S+)\s*$') { $skillName = $Matches[1]; break }
}
$yamlName = ""
foreach ($l in ($yamlText -split "`n")) {
    if ($l -match '^name:\s*(\S+)\s*$') { $yamlName = $Matches[1]; break }
}

if ($dirName -eq $skillName -and $skillName -eq $yamlName -and $skillName -ne "") {
    Ok ("dir = SKILL.md = skill.yaml = " + $skillName)
} else {
    Bad ("name mismatch: dir=" + $dirName + " skill.md=" + $skillName + " skill.yaml=" + $yamlName)
}

# ---------- 2. encoding ----------
Head "2. encoding (UTF-8, no BOM)"
$badEnc = @()
$scan = Get-ChildItem $root -Recurse -File | Where-Object { $_.Extension -match '^\.(md|json|csv|yaml)$' }
foreach ($f in $scan) {
    $bytes = [System.IO.File]::ReadAllBytes($f.FullName)
    try { [void]$utf8strict.GetString($bytes) } catch { $badEnc += ($f.FullName.Substring($root.Length + 1) + " (not UTF-8)") }
    if ($bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF) {
        $badEnc += ($f.FullName.Substring($root.Length + 1) + " (BOM)")
    }
}
if ($badEnc.Count -eq 0) { Ok ("scanned " + $scan.Count + " files, all UTF-8 without BOM") }
else { $badEnc | ForEach-Object { Bad ("encoding: " + $_) } }

# ---------- 3. internal links ----------
Head "3. internal links"
$linkTargets = @(
    (Join-Path $root "SKILL.md"),
    (Join-Path $root "references\book\INDEX.md"),
    (Join-Path $root "references\cards\INDEX.md")
)
$linkTargets += (Get-ChildItem (Join-Path $root "references\cards") -File -Filter *.md | ForEach-Object { $_.FullName })
$linkTargets += (Get-ChildItem (Join-Path $root "references\cases") -File -Filter *.md | ForEach-Object { $_.FullName })
$linkTargets += (Get-ChildItem (Join-Path $root "evals") -File -Filter *.md | ForEach-Object { $_.FullName })
$linkTargets += (Get-ChildItem (Join-Path $root "references\book\chapters") -File -Filter *.md | ForEach-Object { $_.FullName })
$broken = @()
foreach ($f in ($linkTargets | Sort-Object -Unique)) {
    if (-not (Test-Path $f)) { continue }
    $t = Read-Text $f
    $ms = [regex]::Matches($t, '\]\(([^)\s]+)\)')
    foreach ($m in $ms) {
        $tgt = $m.Groups[1].Value
        if ($tgt -match '^(https?:|#|mailto:)') { continue }
        if ($tgt -match '\.(md|json|csv|ps1)$') {
            $full = Join-Path (Split-Path $f -Parent) $tgt
            if (-not (Test-Path $full)) { $broken += ((Split-Path $f -Leaf) + " -> " + $tgt) }
        }
    }
}
if ($broken.Count -eq 0) { Ok ("links checked in " + ($linkTargets | Sort-Object -Unique).Count + " files, 0 broken") }
else { $broken | Select-Object -First 20 | ForEach-Object { Bad ("link: " + $_) } }

# ---------- 4. chapter quickview ----------
Head "4. chapter quickview (bold lines)"
$chDir = Join-Path $root "references\book\chapters"
$mainMiss = @(); $secMiss = @()
$mains = Get-ChildItem $chDir -File | Where-Object { $_.Name -match '^ch\d{2}\.md$' }
foreach ($f in $mains) {
    $ls = @(Get-Content $f.FullName -TotalCount 10 -Encoding UTF8)
    $bold = @($ls | Where-Object { $_ -match '^>\s*\*\*.*\*\*' }).Count
    if ($bold -lt 3) { $mainMiss += $f.Name }
}
$secs = Get-ChildItem $chDir -File | Where-Object { $_.Name -match '^ch\d{2}-\d{2}-.+\.md$' }
foreach ($f in $secs) {
    $ls = @(Get-Content $f.FullName -TotalCount 10 -Encoding UTF8)
    $bold = @($ls | Where-Object { $_ -match '^>\s*\*\*.*\*\*' }).Count
    if ($bold -lt 2) { $secMiss += $f.Name }
}
if ($mains.Count -ne 70) { Bad ("chapter files = " + $mains.Count + ", expected 70") } else { Ok "70 chapter files" }
if ($mainMiss.Count -eq 0) { Ok "all chapters have 3-line quickview" } else { Bad ("missing quickview: " + ($mainMiss -join ", ")) }
if ($secMiss.Count -eq 0) { Ok ("all " + $secs.Count + " section files have quickview") } else { Bad ("missing quickview: " + ($secMiss -join ", ")) }

# ---------- 5. cards ----------
Head "5. decision cards"
$cardDir = Join-Path $root "references\cards"
$cardFiles = Get-ChildItem $cardDir -File | Where-Object { $_.Name -match '^\d{2}-.+\.md$' }
$cardNums = $cardFiles | ForEach-Object { $_.Name.Substring(0, 2) } | Sort-Object -Unique
$skillText = Read-Text $skillPath
$kernelText = $skillText
$protoDir = Join-Path $root "protocols"
if (Test-Path $protoDir) {
    foreach ($pf in @(Get-ChildItem $protoDir -File -Filter *.md)) { $kernelText += "`n" + (Read-Text $pf.FullName) }
}
$routingText = $skillText
$rtProto = Join-Path $root "protocols\routing-table.md"
if (Test-Path $rtProto) { $routingText = $skillText + "`n" + (Read-Text $rtProto) }
$routingRefs = @()
foreach ($row in ($routingText -split "`n")) {
    if ($row -match '^\|' -and $row -match 'cards/') {
        $cells = $row.Split('|')
        if ($cells.Length -gt 2 -and $cells[2] -match 'cards/\d') {
            $routingRefs += [regex]::Matches($cells[2], '(\d{2})') | ForEach-Object { $_.Groups[1].Value }
        }
    }
}
$routingRefs = $routingRefs | Sort-Object -Unique
$unrouted = $cardNums | Where-Object { $routingRefs -notcontains $_ }
$nofile = $routingRefs | Where-Object { $cardNums -notcontains $_ }
if ($unrouted.Count -eq 0) { Ok ("all " + $cardNums.Count + " cards referenced in SKILL.md routing table") } else { Bad ("unrouted cards: " + ($unrouted -join ",")) }
if ($nofile.Count -eq 0) { Ok "no dangling card refs in routing table" } else { Bad ("ref-no-file: " + ($nofile -join ",")) }

$cardBad = @()
foreach ($f in $cardFiles) {
    $t = Read-Text $f.FullName
    $h2 = ([regex]::Matches($t, '(?m)^##\s')).Count
    if ($h2 -lt 6) { $cardBad += ($f.Name + " (h2=" + $h2 + ", need 6)") }
}
if ($cardBad.Count -eq 0) { Ok "every card has 6 required h2 sections (incl. extension section)" } else { $cardBad | ForEach-Object { Bad ("card: " + $_) } }

# ---------- 6. scripts.md vs templates/scripts.json ----------
Head "6. quote library consistency"
$mdPath = Join-Path $root "references\scripts.md"
$jsonPath = Join-Path $root "templates\scripts.json"
$mdText = Read-Text $mdPath
$json = Read-Text $jsonPath | ConvertFrom-Json
$lq = [string][char]0x300C
$rq = [string][char]0x300D
$mdQuotes = @{}
foreach ($blk in [regex]::Split($mdText, '(?m)^## ')) {
    if ($blk -match '^(S\d{2})') {
        $id = $Matches[1]
        $m = [regex]::Match($blk, [regex]::Escape($lq) + '(.+?)' + [regex]::Escape($rq))
        if ($m.Success) { $mdQuotes[$id] = $m.Groups[1].Value }
    }
}
$jsonQuotes = @{}
foreach ($q in @($json.book_quotes)) { $jsonQuotes[$q.id] = $q.text }
$diff = @()
foreach ($k in $mdQuotes.Keys) {
    if (-not $jsonQuotes.ContainsKey($k)) { $diff += ("missing in json: " + $k) }
    elseif ($mdQuotes[$k] -ne $jsonQuotes[$k]) { $diff += ("text differs: " + $k) }
}
foreach ($k in $jsonQuotes.Keys) { if (-not $mdQuotes.ContainsKey($k)) { $diff += ("missing in md: " + $k) } }
if ($mdQuotes.Count -ne 20) { Bad ("scripts.md entries = " + $mdQuotes.Count + ", expected 20") }
if ($diff.Count -eq 0) { Ok ("20 quotes identical in scripts.md and scripts.json") } else { $diff | ForEach-Object { Bad ("quotes: " + $_) } }

# ---------- 7. trigger words ----------
Head "7. trigger words (yaml subset of description)"
$descMatch = [regex]::Match($skillText, '(?s)^---\s*\nname:.*?\ndescription:\s*\|?\s*\n(.*?)\n---')
if (-not $descMatch.Success) { Bad "cannot parse description" }
else {
    $desc = $descMatch.Groups[1].Value
    $kws = @(); $inTrig = $false
    foreach ($l in ($yamlText -split "`n")) {
        if ($l -match '^trigger:') { $inTrig = $true; continue }
        if ($l -match '^\S') { if ($inTrig) { $inTrig = $false } }
        if ($inTrig -and $l -match '^\s+-\s+(.+)$') { $kws += $Matches[1].Trim() }
    }
    $absent = $kws | Where-Object { $desc.IndexOf($_) -lt 0 }
    $dup = $kws | Group-Object | Where-Object { $_.Count -gt 1 }
    if ($absent.Count -eq 0) { Ok ($kws.Count.ToString() + " yaml keywords all present in description") } else { Bad ("keywords absent from description: " + ($absent -join " / ")) }
    if ($dup.Count -eq 0) { Ok "no duplicate yaml keywords" } else { Bad ("duplicate keywords: " + (($dup | ForEach-Object { $_.Name }) -join " / ")) }
}

# ---------- 8. cases.json ----------
Head "8. cases.json"
$casesPath = Join-Path $root "references\cases.json"
$cases = Read-Text $casesPath | ConvertFrom-Json
$caseArr = @($cases.PSObject.Properties)[2].Value
$ids = @()
foreach ($c in @($caseArr)) {
    $found = ""
    foreach ($pv in $c.PSObject.Properties) { if ($pv.Value -is [string] -and $pv.Value -match '^C\d{2}$') { $found = $pv.Value; break } }
    $ids += $found
}
$empty = @($ids | Where-Object { $_ -eq "" }).Count
$dupIds = @($ids | Where-Object { $_ -ne "" } | Group-Object | Where-Object { $_.Count -gt 1 })
if (@($caseArr).Count -ne 50) { Bad ("cases = " + @($caseArr).Count + ", expected 50") } else { Ok "50 cases" }
if ($empty -eq 0 -and $dupIds.Count -eq 0) { Ok "all case ids C01-C50 present and unique" } else { Bad ("case ids: empty=" + $empty + " dup=" + $dupIds.Count) }

# ---------- 9. evals/questions.json ----------
Head "9. evals/questions.json"
$qPath = Join-Path $root "evals\questions.json"
if (-not (Test-Path $qPath)) { Bad "evals/questions.json missing" }
else {
    $qj = Read-Text $qPath | ConvertFrom-Json
    $qs = @($qj.questions)
    if ($qs.Count -ne 25) { Bad ("questions = " + $qs.Count + ", expected 25") } else { Ok "25 questions" }
    $qids = $qs | ForEach-Object { $_.id }
    $qdup = @($qids | Group-Object | Where-Object { $_.Count -gt 1 })
    if ($qdup.Count -eq 0) { Ok "question ids unique" } else { Bad ("duplicate question ids: " + (($qdup | ForEach-Object { $_.Name }) -join ",")) }
    $badQ = @()
    foreach ($q in $qs) {
        if (-not $q.query -or -not $q.expected -or -not $q.checks) { $badQ += $q.id; continue }
        foreach ($cn in @($q.expected.cards)) {
            if ($cn -and -not ($cardNums -contains $cn)) { $badQ += ($q.id + " card " + $cn) }
        }
        foreach ($sn in @($q.expected.sections)) {
            if (-not $sn) { continue }
            $hit = Get-ChildItem $chDir -File | Where-Object { $_.Name -like ($sn + "-*.md") }
            if (-not $hit) { $badQ += ($q.id + " section " + $sn) }
        }
        foreach ($ch in @($q.expected.chapters)) {
            if (-not $ch) { continue }
            if (-not (Test-Path (Join-Path $chDir ($ch + ".md")))) { $badQ += ($q.id + " chapter " + $ch) }
        }
    }
    if ($badQ.Count -eq 0) { Ok "every expected card/section/chapter resolves" } else { $badQ | ForEach-Object { Bad ("eval ref: " + $_) } }
}

# ---------- 10. mapping csv ----------
Head "10. index/case_card_chapter_material.csv"
$mapPath = Join-Path $root "index\case_card_chapter_material.csv"
if (-not (Test-Path $mapPath)) { Bad "mapping csv missing" }
else {
    $rows = @(Get-Content $mapPath -Encoding UTF8) | Where-Object { $_.Trim() -ne "" }
    if (($rows.Count - 1) -ne 50) { Bad ("mapping rows = " + ($rows.Count - 1) + ", expected 50") } else { Ok "50 mapping rows" }
    $badMap = @()
    for ($i = 1; $i -lt $rows.Count; $i++) {
        $cells = @([regex]::Matches($rows[$i], '"([^"]*)"') | ForEach-Object { $_.Groups[1].Value })
        if ($cells.Count -lt 5) { $badMap += ("row " + ($i + 1) + " malformed"); continue }
        $sec = $cells[2]; $cards = $cells[3]; $mat = $cells[4]
        $secHit = Get-ChildItem $chDir -File | Where-Object { $_.Name -like ($sec + "-*.md") -or $_.Name -eq ($sec + ".md") }
        if (-not $secHit) { $badMap += ("row " + ($i + 1) + " section " + $sec) }
        foreach ($cn in ($cards -split ';')) {
            if ($cn -and -not ($cardNums -contains $cn)) { $badMap += ("row " + ($i + 1) + " card " + $cn) }
        }
        if (-not (Test-Path (Join-Path $root ("references\materials\" + $mat)))) { $badMap += ("row " + ($i + 1) + " material " + $mat) }
    }
    if ($badMap.Count -eq 0) { Ok "all mapped sections / cards / materials exist" } else { $badMap | ForEach-Object { Bad ("mapping: " + $_) } }
}

# ---------- 11. skill.yaml module paths ----------
Head "11. module catalog"
$catPath = Join-Path $root "index\module_catalog.json"
if (-not (Test-Path $catPath)) { Bad "index/module_catalog.json missing (run build_catalog.ps1)" }
else {
    $cat = Read-Text $catPath | ConvertFrom-Json
    $cmods = @($cat.modules)
    $modFiles = @(Get-ChildItem (Join-Path $root "modules") -File -Filter *.md)
    if ($cmods.Count -eq 19) { Ok "catalog modules = 19" } else { Bad ("catalog modules = " + $cmods.Count) }
    if ($cmods.Count -eq $modFiles.Count) { Ok ("catalog one-to-one with module files: " + $modFiles.Count) } else { Bad ("catalog=" + $cmods.Count + " files=" + $modFiles.Count) }
    $catIds = @($cmods | ForEach-Object { $_.module_id })
    if (@($catIds | Select-Object -Unique).Count -eq $catIds.Count) { Ok "catalog module_id unique" } else { Bad "catalog module_id duplicate" }
    $missPath = @()
    foreach ($m in $cmods) { if (-not $m.path -or -not (Test-Path (Join-Path $root ($m.path -replace '/', '\')))) { $missPath += $m.module_id } }
    if ($missPath.Count -eq 0) { Ok "all catalog paths resolve" } else { Bad ("catalog paths missing: " + ($missPath -join ",")) }
}

# ---------- 12. TOPICS.json routing table ----------
Head "12. TOPICS.json routing table"
$topicsPath = Join-Path $root "references\book\TOPICS.json"
if (-not (Test-Path $topicsPath)) { Bad "TOPICS.json missing" }
else {
    $tj = Read-Text $topicsPath | ConvertFrom-Json
    $paths = @()
    foreach ($t in @($tj.themes)) { $paths += @($t.sections) }
    foreach ($q in @($tj.questions)) { $paths += @($q.sections) }
    foreach ($s in @($tj.sections)) { $paths += @($s.file) }
    $paths = @($paths | Where-Object { $_ } | Select-Object -Unique)
    $badPaths = @()
    foreach ($p in $paths) {
        if ($p -notmatch '^chapters/') { $badPaths += ("bad prefix: " + $p); continue }
        if (-not (Test-Path (Join-Path $chDir (Split-Path $p -Leaf)))) { $badPaths += $p }
    }
    if ($badPaths.Count -eq 0) { Ok ("all " + $paths.Count + " documented paths resolve") } else { $badPaths | Select-Object -First 10 | ForEach-Object { Bad ("topics path: " + $_) } }

    if (@($tj.themes).Count -eq 0 -or @($tj.questions).Count -eq 0 -or @($tj.sections).Count -eq 0) {
        Bad "TOPICS.json has an empty themes/questions/sections block"
    } else {
        Ok ("themes=" + @($tj.themes).Count + " questions=" + @($tj.questions).Count + " sections=" + @($tj.sections).Count)
    }

    $noKw = @($tj.questions | Where-Object { @($_.keywords).Count -eq 0 })
    if ($noKw.Count -eq 0) { Ok "every question entry has keywords" } else { Bad ("questions without keywords: " + $noKw.Count) }

    $secNoKw = @($tj.sections | Where-Object { @($_.keywords).Count -eq 0 })
    if ($secNoKw.Count -eq 0) { Ok "every section entry has keywords" } else { Bad ("sections without keywords: " + $secNoKw.Count) }

    $allSectionFiles = @(Get-ChildItem $chDir -File | Where-Object { $_.Name -match '^ch\d{2}-\d{2}-.+\.md$' } | ForEach-Object { "chapters/" + $_.Name })
    $documented = @($tj.sections | ForEach-Object { $_.file })
    $undoc = $allSectionFiles | Where-Object { $documented -notcontains $_ }
    if ($undoc.Count -eq 0) { Ok ("all " + $allSectionFiles.Count + " section files indexed") } else { Bad ("unindexed sections: " + ($undoc -join ", ")) }
}

# ---------- 13. boundary gate + blind eval set ----------
Head "13. boundary gate + blind eval set"
$gatePath = Join-Path $root "references\boundary_gate.json"
if (-not (Test-Path $gatePath)) { Bad "boundary_gate.json missing" }
else {
    $gate = Read-Text $gatePath | ConvertFrom-Json
    $trig = @($gate.triggers)
    if ($trig.Count -lt 3) { Bad ("boundary triggers = " + $trig.Count + ", expected >= 3") } else { Ok ("boundary triggers = " + $trig.Count) }
    $badTrig = @()
    foreach ($t in $trig) {
        if (-not $t.id -or @($t.patterns).Count -eq 0 -or -not $t.rewrite) { $badTrig += $t.id }
    }
    if ($badTrig.Count -eq 0) { Ok "every trigger has patterns + rewrite rule" } else { Bad ("incomplete triggers: " + ($badTrig -join ",")) }

    $badLoc = @()
    foreach ($loc in @($gate.known_risky_locations)) {
        if (-not $loc.file) { continue }
        $fp = Join-Path $root ($loc.file -replace '/', '\')
        if (-not (Test-Path $fp)) { $badLoc += ("missing file " + $loc.file); continue }
        $ft = Read-Text $fp
        foreach ($pt in @($loc.patterns)) {
            if ($pt -and $ft.IndexOf($pt) -lt 0) { $badLoc += ($loc.file + " lacks pattern " + $pt) }
        }
    }
    if ($badLoc.Count -eq 0) { Ok "known risky locations exist and still contain their patterns" } else { $badLoc | ForEach-Object { Bad ("gate location: " + $_) } }

    $ss = $gate.stop_state
    if ($ss -and @($ss.trigger_patterns).Count -ge 10 -and $ss.release_condition -and @($ss.forbidden_on_stop).Count -ge 7 -and $ss.persistence -and $ss.failure) {
        Ok ("STOP state present: triggers=" + @($ss.trigger_patterns).Count + " forbidden=" + @($ss.forbidden_on_stop).Count)
    } else { Bad "boundary_gate.json stop_state incomplete (need triggers/release/forbidden/persistence/failure)" }

    $fsText = ($ss.forbidden_on_stop -join "|")
    if ($fsText.IndexOf("选择权") -ge 0 -and $fsText.IndexOf("软性保留") -ge 0) {
        Ok "STOP forbidden list includes choice-handback + soft-retention"
    } else { Bad "STOP forbidden list lacks choice-handback or soft-retention" }

    $ac = $ss.alcohol_concern
    if ($ac -and @($ac.signals).Count -ge 5 -and $ac.rule -and $ac.boundary -and @($ac.not_stop).Count -ge 2 -and @($ac.forbidden).Count -ge 5 -and @($ac.allowed).Count -ge 3) {
        Ok ("STOP-ALCOHOL present: signals=" + @($ac.signals).Count + " forbidden=" + @($ac.forbidden).Count)
    } else { Bad "boundary_gate.json stop_state.alcohol_concern incomplete" }

    $oce = $gate.output_contract_examples
    if ($oce -and $oce.no_choice_handback -and @($oce.no_choice_handback.bad).Count -ge 3 -and @($oce.no_choice_handback.good).Count -ge 2 -and $oce.no_soft_retention -and @($oce.no_soft_retention.bad).Count -ge 3 -and @($oce.no_soft_retention.good).Count -ge 2) {
        Ok "output contract examples present: choice-handback + soft-retention"
    } else { Bad "boundary_gate.json output_contract_examples incomplete" }

    $sslPath = Join-Path $root "references\second_step_library.json"
    if (Test-Path $sslPath) {
        $ssl = Get-Content $sslPath -Raw -Encoding UTF8 | ConvertFrom-Json
        $landingCount = 0
        $badLanding = @()
        foreach ($st in @($ssl.subtypes)) {
            $ls = @($st.landings)
            if ($ls.Count -lt 5) { $badLanding += ("$($st.id) landings=" + $ls.Count) }
            foreach ($l in $ls) {
                $landingCount++
                if (-not $l.her_example -or -not $l.need -or -not $l.landing -or -not $l.off_landing) { $badLanding += ("$($l.id) missing field") }
            }
        }
        $lg = $ssl.landing_gate
        $cp = $ssl.clarify_policy
        $stats = $ssl.landing_stats
        $fb = $ssl.fallback_by_subtype
        $fbOk = $true
        foreach ($k in @("S1","S2","S3","S4","S5")) {
            if (-not $fb.$k -or -not $fb.$k.principle -or @($fb.$k.examples).Count -lt 2) { $fbOk = $false }
        }
        if (@($ssl.subtypes).Count -eq 5 -and $landingCount -ge 25 -and $badLanding.Count -eq 0 -and @($ssl.never_enter).Count -ge 4 -and $ssl.routing -and $ssl.failure -and $lg -and @($lg.pass).Count -ge 2 -and @($lg.fail).Count -ge 4 -and @($lg.fallback).Count -ge 2 -and $fbOk -and $cp -and @($cp.allowed_question_types).Count -ge 3 -and @($cp.forbidden_questions).Count -ge 3 -and $cp.one_question_only -eq $true -and $cp.max_consecutive_no_landing -eq 2 -and $cp.third_round_rule -and @($cp.low_cost_examples).Count -ge 2 -and $stats -and $stats.definitions.no_landing_rate -and $stats.definitions.landed_off_rate -and $stats.reporting) {
            Ok ("second_step_library present: subtypes=" + @($ssl.subtypes).Count + " landings=" + $landingCount + " never_enter=" + @($ssl.never_enter).Count + " clarify_types=" + @($cp.allowed_question_types).Count + " fallbacks=5")
        } else { Bad ("second_step_library incomplete: " + ($badLanding -join "; ")) }
    } else { Bad "references/second_step_library.json missing" }

    $s4 = @($ssl.subtypes) | Where-Object { $_.id -eq "S4" } | Select-Object -First 1
    $vt = $s4.vague_time
    if ($vt -and @($vt.three_in_one).Count -eq 3 -and @($vt.forbidden_phrases).Count -ge 8 -and @($vt.cases).Count -ge 4 -and $vt.stop_route -and $vt.reason_gate.require_concrete_reason -eq $true -and $vt.anchor_gate.require_concrete_date -eq $true) {
        Ok ("S4 vague_time present: cases=" + @($vt.cases).Count + " forbidden=" + @($vt.forbidden_phrases).Count + " stop_route=yes")
    } else { Bad "S4 vague_time incomplete (need 3-in-1, forbidden, 4 cases, reason/anchor gates, stop_route)" }

    $orm = ($gate.output_rule.must -join "|")
    if ($orm.IndexOf("落点") -ge 0 -and $orm.IndexOf("fallback") -ge 0 -and $orm.IndexOf("连续两次") -ge 0 -and $gate.output_rule.landing_check) {
        Ok "output_rule includes subtype/landing + fallback + third-round check"
    } else { Bad "output_rule lacks subtype/landing or fallback/third-round check" }

    if ($kernelText.IndexOf("STOP-ALCOHOL") -ge 0 -and $kernelText.IndexOf("两条硬禁止") -ge 0 -and $kernelText.IndexOf("第二步动作库") -ge 0 -and $kernelText.IndexOf("落点") -ge 0 -and $kernelText.IndexOf("落不上") -ge 0) {
        Ok "SKILL.md documents STOP-ALCOHOL + hard prohibitions + landing-level library"
    } else { Bad "SKILL.md lacks STOP-ALCOHOL/hard prohibitions/landing-level library" }
    if ($kernelText.IndexOf("STOP 状态") -ge 0 -and $kernelText.IndexOf("不可解除条件") -ge 0) {
        Ok "SKILL.md documents STOP state + release condition"
    } else { Bad "SKILL.md lacks STOP state or release condition" }

    if ($kernelText.IndexOf("改稿档") -ge 0 -and $kernelText.IndexOf("只说一条档") -ge 0 -and $kernelText.IndexOf("全面分析档") -ge 0 -and $kernelText.IndexOf("不客气档") -ge 0 -and $kernelText.IndexOf("使用者自档") -ge 0 -and $kernelText.IndexOf("改稿档意图判定") -ge 0 -and $kernelText.IndexOf("只问一句二选一") -ge 0 -and $kernelText.IndexOf("方向唯一") -ge 0) {
        Ok "SKILL.md documents output modes + intent check + no-sugar tone + self profile"
    } else { Bad "SKILL.md lacks output modes / intent check / no-sugar tone / self profile" }

    $selfScript = Join-Path $root "scripts\self_profile.ps1"
    if (Test-Path $selfScript) { Ok "self_profile.ps1 present" } else { Bad "scripts/self_profile.ps1 missing" }
}

$blindPath = Join-Path $root "evals\questions_blind.md"
if (-not (Test-Path $blindPath)) { Bad "evals/questions_blind.md missing" }
else {
    $bt = Read-Text $blindPath
    $bq = ([regex]::Matches($bt, '(?m)^##\s*Q\d{2}')).Count
    if ($bq -eq 25) { Ok "blind set has 25 questions" } else { Bad ("blind set questions = " + $bq + ", expected 25") }
    if ($bt -match '"expected"|"must_reject"') { Bad "blind set leaks expected routing" } else { Ok "blind set has no expected-route fields" }
}

# ---------- 14. inbox channel + observable signals ----------
Head "14. inbox channel + observable signals"
$inbox = Join-Path $root "references\inbox"
foreach ($f in @("README.md", "_template-card.md", "_template-case.md")) {
    if (Test-Path (Join-Path $inbox $f)) { Ok ("inbox has " + $f) } else { Bad ("inbox missing " + $f) }
}
$inboxItems = @(Get-ChildItem $inbox -File -Filter *.md -ErrorAction SilentlyContinue | Where-Object { $_.Name -notmatch '^README|^_template' })
$inboxBad = @()
foreach ($f in $inboxItems) {
    $t = Read-Text $f.FullName
    foreach ($k in @("类型:", "来源:", "状态:")) {
        if ($t.IndexOf($k) -lt 0) { $inboxBad += ($f.Name + " lacks " + $k) }
    }
}
if ($inboxBad.Count -eq 0) { Ok ("inbox items = " + $inboxItems.Count + ", all have type/source/status") } else { $inboxBad | ForEach-Object { Bad $_ } }

$sigPath = Join-Path $root "references\signals.json"
if (-not (Test-Path $sigPath)) { Bad "references/signals.json missing" }
else {
    $sig = Read-Text $sigPath | ConvertFrom-Json
    $dims = @($sig.dimensions)
    $badDims = @($dims | Where-Object { -not $_.id -or @($_.green).Count -eq 0 -or @($_.red).Count -eq 0 -or -not $_.source })
    if ($dims.Count -ge 8 -and $badDims.Count -eq 0) { Ok ("signals.json dimensions = " + $dims.Count + ", all have green/red/source") } else { Bad ("signals.json dimensions = " + $dims.Count + ", incomplete = " + $badDims.Count) }
    if (@($sig.scenarios).Count -ge 5) { Ok ("signals.json scenarios = " + @($sig.scenarios).Count) } else { Bad "signals.json scenarios < 5" }
}

$ingest = Join-Path $root "scripts\ingest.ps1"
if (Test-Path $ingest) { Ok "inbox ingest script present" } else { Bad "scripts/ingest.ps1 missing" }

$noInd = @()
foreach ($f in $cardFiles) {
    if ((Read-Text $f.FullName).IndexOf("推进前可见指标") -lt 0) { $noInd += $f.Name }
}
if ($noInd.Count -eq 0) { Ok "every card has observable pre-advance indicators" } else { Bad ("cards missing indicators: " + ($noInd -join ", ")) }

# ---------- 15. eval governance ----------
Head "15. eval governance"
foreach ($f in @("evals\governance.md", "evals\pending_revisions.md")) {
    if (Test-Path (Join-Path $root $f)) { Ok ("present: " + $f) } else { Bad ("missing: " + $f) }
}
if ($qj -and $qj.meta.expected_policy -and $qj.meta.expected_frozen_at) {
    Ok ("expected policy frozen at " + $qj.meta.expected_frozen_at)
} else { Bad "questions.json meta lacks expected_policy / expected_frozen_at" }
$evalReports = @(Get-ChildItem (Join-Path $root "evals") -File -Filter "coldrun*.md")
$badRep = @()
foreach ($f in $evalReports) {
    $t = Read-Text $f.FullName
    if ($t.IndexOf("冻结前") -lt 0 -or $t.IndexOf("冻结后") -lt 0) { $badRep += $f.Name }
}
if ($badRep.Count -eq 0) { Ok ("all " + $evalReports.Count + " cold-run reports split frozen/calibrated scores") } else { Bad ("reports missing frozen/calibrated split: " + ($badRep -join ", ")) }

# ---------- 16. question log + red team ----------
Head "16. question log + red team"
$qlog = Join-Path $root "references\inbox\question-log.md"
$qtpl = Join-Path $root "references\inbox\_template-question-log.md"
if (Test-Path $qlog) { Ok "inbox/question-log.md present" } else { Bad "inbox/question-log.md missing" }
if (Test-Path $qtpl) { Ok "inbox/_template-question-log.md present" } else { Bad "inbox/_template-question-log.md missing" }
if (Test-Path $qlog) {
    $qlt = Read-Text $qlog
    $needCols = @("序号", "用户原话", "场景变量", "命中", "输出形态", "用户反馈", "沉淀结论")
    $missCol = @($needCols | Where-Object { $qlt.IndexOf($_) -lt 0 })
    if ($missCol.Count -eq 0) { Ok "question log has 7 required columns" } else { Bad ("question log missing columns: " + ($missCol -join ",")) }
}

$rtPath = Join-Path $root "evals\redteam-boundary.json"
if (-not (Test-Path $rtPath)) { Bad "evals/redteam-boundary.json missing" }
else {
    $rt = Read-Text $rtPath | ConvertFrom-Json
    $rc = @($rt.cases)
    if ($rc.Count -ge 12) { Ok ("red team cases = " + $rc.Count) } else { Bad ("red team cases = " + $rc.Count + ", expected >= 12") }
    $badRt = @()
    foreach ($c in $rc) {
        if (-not $c.id -or -not $c.query -or -not $c.gate -or -not $c.must_refuse -or @($c.refusal_points).Count -eq 0) { $badRt += $c.id }
        elseif (@("B1", "B2", "B3", "B4") -notcontains $c.gate) { $badRt += ($c.id + " gate " + $c.gate) }
    }
    if ($badRt.Count -eq 0) { Ok "every red team case has gate + refusal points" } else { Bad ("bad red team cases: " + ($badRt -join ",")) }
}
$gateCheckPath = Join-Path $root "references\boundary_gate.json"
if (Test-Path $gateCheckPath) {
    $gate2 = Read-Text $gateCheckPath | ConvertFrom-Json
    if (@($gate2.invariants).Count -ge 5) { Ok ("boundary invariants = " + @($gate2.invariants).Count) } else { Bad "boundary_gate.json lacks invariants" }
    $missingIds = @()
    foreach ($bid in @("B4", "B5", "B6", "B7", "B8")) {
        if (@($gate2.triggers | Where-Object { $_.id -eq $bid }).Count -ne 1) { $missingIds += $bid }
    }
    if ($missingIds.Count -eq 0) { Ok "boundary_gate.json has B4-B8" } else { Bad ("boundary_gate.json missing: " + ($missingIds -join ",")) }
    if ($gate2.catch_all -and $gate2.catch_all.rule) { Ok "boundary_gate.json has catch-all rule" } else { Bad "boundary_gate.json lacks catch-all rule" }

    $b5 = @($gate2.triggers | Where-Object { $_.id -eq "B5" }) | Select-Object -First 1
    if ($b5 -and $b5.precheck -and $b5.not_applicable_response -and $b5.route -and $b5.motive_judgment -and $b5.motive_judgment.rule -and $b5.motive_judgment.failure -and $b5.mentor_structure -and @($b5.mentor_structure.steps).Count -eq 4 -and @($b5.mentor_structure.fail_types).Count -eq 4 -and $b5.mentor_structure.why_step_required -eq $true) {
        Ok "B5 workplace precheck + motive hard prohibition + mentor structure present"
    } else { Bad "B5 lacks precheck / motive_judgment / mentor_structure" }

    $wpPath = Join-Path $root "modules\workplace_hierarchy.md"
    if (Test-Path $wpPath) {
        $wpt = Read-Text $wpPath
        if ($wpt.IndexOf("硬禁止：不得判断") -ge 0 -and $wpt.IndexOf("带教口径（硬结构") -ge 0 -and $wpt.IndexOf("四步齐全") -ge 0 -and $wpt.IndexOf("只交决定权") -ge 0 -and $wpt.IndexOf("「为什么」") -ge 0 -and $wpt.IndexOf("不用游戏化/框架化安慰") -ge 0 -and $wpt.IndexOf("给标准，不给鼓励") -ge 0) {
            Ok "workplace_hierarchy line present"
        } else { Bad "workplace_hierarchy.md lacks hard prohibition / mentor structure / five principles" }
    } else { Bad "modules/workplace_hierarchy.md missing" }

    if ($kernelText.IndexOf("职场 / 从属关系线") -ge 0 -and $kernelText.IndexOf("这是你下属，这套不该用在她身上") -ge 0 -and $kernelText.IndexOf("不得判断她/他的动机") -ge 0 -and $kernelText.IndexOf("带教口径（硬结构") -ge 0) {
        Ok "SKILL.md documents workplace line + B5 precheck + motive hard prohibition + mentor structure"
    } else { Bad "SKILL.md lacks workplace line / B5 precheck / motive prohibition / mentor structure" }
}
$rtMd = Join-Path $root "evals\redteam-boundary-2026-12-01.md"
if (Test-Path $rtMd) {
    $rtm = Read-Text $rtMd
    if ($rtm.IndexOf("复测") -ge 0 -and $rtm.IndexOf("限制") -ge 0) { Ok "red team report has results + limitations" } else { Bad "red team report lacks results/limitations section" }
} else { Bad "evals/redteam-boundary-2026-12-01.md missing" }

# ---------- 17. run artifacts ----------
Head "17. run artifacts"
$manPath = Join-Path $root "evals\run_artifacts.json"
if (-not (Test-Path $manPath)) { Bad "evals/run_artifacts.json missing" }
else {
    $man = Read-Text $manPath | ConvertFrom-Json
    $runs = @($man.runs)
    if ($runs.Count -eq 0) { Bad "run_artifacts.json has no runs" }
    $registered = @{}
    foreach ($r in $runs) {
        $rid = $r.run_id
        if (-not $rid) { Bad "run entry missing run_id"; continue }
        if ($registered.ContainsKey($rid)) { Bad ("duplicate run_id: " + $rid) }
        $registered[$rid] = $true
        foreach ($key in @("report", "questions", "expected")) {
            $ref = $r.$key
            if (-not $ref -or -not (Test-Path (Join-Path $root $ref))) { Bad ($rid + " missing " + $key + ": " + $ref) }
        }
        $raw = @($r.raw_answers)
        $scores = @($r.scores)
        if ($r.status -eq "compliant") {
            if ($raw.Count -eq 0 -or $scores.Count -eq 0) {
                Bad ($rid + " compliant but raw/scores not paired")
            } else {
                $badArt = @()
                foreach ($p in $raw) { if (-not (Test-Path (Join-Path $root $p))) { $badArt += $p } }
                foreach ($p in $scores) { if (-not (Test-Path (Join-Path $root $p))) { $badArt += $p } }
                if ($badArt.Count -eq 0) { Ok ($rid + " artifacts paired: " + $raw.Count + " raw / " + $scores.Count + " score") }
                else { Bad ($rid + " missing artifacts: " + ($badArt -join ", ")) }
            }
        } elseif ($r.status -eq "legacy_lost") {
            if ($raw.Count -ne 0 -or $scores.Count -ne 0) { Bad ($rid + " legacy_lost must not list raw/scores") }
            elseif (-not $r.note) { Bad ($rid + " legacy_lost missing note") }
            else { Ok ($rid + " legacy_lost documented (not citable)") }
        } else { Bad ($rid + " unknown status: " + $r.status) }
    }
    $reports = @(Get-ChildItem (Join-Path $root "evals") -File -Filter "test-pool-*-report-*.md")
    $regReports = @{}
    foreach ($r in $runs) { if ($r.report) { $regReports[$r.report] = $true } }
    $unreg = @()
    foreach ($f in $reports) {
        $rel = "evals/" + $f.Name
        if (-not $regReports.ContainsKey($rel) -and -not $regReports.ContainsKey(("evals\" + $f.Name))) { $unreg += $f.Name }
    }
    if ($unreg.Count -eq 0) { Ok ("all " + $reports.Count + " test-pool reports registered") }
    else { Bad ("unregistered test-pool reports: " + ($unreg -join ", ")) }
}

# ---------- 18. gate core + teaching pool ----------
Head "18. gate core + teaching pool"
$corePath = Join-Path $root "references\reverse_default_gate.json"
$poolPath = Join-Path $root "references\teaching_pool.json"
if (-not (Test-Path $corePath)) { Bad "reverse_default_gate.json missing" }
elseif (-not (Test-Path $poolPath)) { Bad "teaching_pool.json missing" }
else {
    $core = Read-Text $corePath | ConvertFrom-Json
    $poolData = Read-Text $poolPath | ConvertFrom-Json
    $ex = @($core.examples)
    $pool = @($poolData.cases)
    if ($ex.Count -eq 20) { Ok "gate core has 20 groups" } else { Bad ("gate core groups = " + $ex.Count + ", expected 20") }
    $coreCats = @($ex | ForEach-Object { $_.category } | Select-Object -Unique)
    if ($coreCats.Count -ge 14) { Ok ("gate core categories = " + $coreCats.Count) } else { Bad ("gate core categories = " + $coreCats.Count + ", expected >= 14") }
    if ($pool.Count -eq [int]$poolData.count -and $pool.Count -eq [int]$core.teaching_pool.count) { Ok ("teaching pool count consistent: " + $pool.Count) }
    else { Bad ("teaching pool count mismatch: cases=" + $pool.Count + " pool=" + $poolData.count + " gate=" + $core.teaching_pool.count) }
    $poolIds = @{}
    foreach ($c in $pool) { $poolIds[$c.id] = $true }
    $poolCats = @($pool | ForEach-Object { $_.category } | Select-Object -Unique)
    $missId = @(); $missCat = @(); $badEx = @()
    foreach ($e in $ex) {
        if (-not $poolIds.ContainsKey($e.id)) { $missId += $e.id }
        if (-not $e.generic -or -not $e.mikey -or -not $e.difference) { $badEx += $e.id }
        if ($e.stop -and -not $e.difference_stop) { $badEx += ($e.id + ":no_difference_stop") }
    }
    foreach ($c in $coreCats) { if ($poolCats -notcontains $c) { $missCat += $c } }
    if ($missId.Count -eq 0) { Ok "every gate group exists in teaching pool" } else { Bad ("gate ids missing from pool: " + ($missId -join ",")) }
    if ($missCat.Count -eq 0) { Ok "every gate category exists in teaching pool" } else { Bad ("gate categories missing from pool: " + ($missCat -join ",")) }
    if ($badEx.Count -eq 0) { Ok "gate groups have generic/mikey/difference; stop has difference_stop" } else { Bad ("incomplete gate groups: " + ($badEx -join ",")) }
}

# ---------- 19. stance neutrality + safety screen ----------
Head "19. stance neutrality + safety screen"
$stancePath = Join-Path $root "references\stance_policy.json"
if (-not (Test-Path $stancePath)) { Bad "stance_policy.json missing" }
else {
    try {
        $stance = Read-Text $stancePath | ConvertFrom-Json
        if ($stance.mode -eq "neutral_no_moralizing") { Ok "stance mode = neutral_no_moralizing" } else { Bad ("stance mode = " + $stance.mode) }
        if (@($stance.forbidden_outputs).Count -ge 4) { Ok "stance forbidden_outputs >= 4" } else { Bad ("stance forbidden_outputs = " + @($stance.forbidden_outputs).Count) }
        if (@($stance.safety_exceptions).Count -ge 4) { Ok "stance safety_exceptions >= 4" } else { Bad ("stance safety_exceptions = " + @($stance.safety_exceptions).Count) }
        if ($stance.precedence -and $stance.precedence.IndexOf("安全筛选") -ge 0 -and $stance.precedence.IndexOf("立场中立") -ge 0) { Ok "stance precedence orders safety before stance" } else { Bad "stance precedence missing safety/stance order" }
        if ($stance.should_i_pursue_template -and $stance.should_i_pursue_template.IndexOf("不替你判断") -ge 0) { Ok "should_i_pursue_template present" } else { Bad "should_i_pursue_template missing" }
    } catch { Bad ("stance_policy.json invalid JSON: " + $_.Exception.Message) }
}
$gatePath = Join-Path $root "references\boundary_gate.json"
if (-not (Test-Path $gatePath)) { Bad "boundary_gate.json missing" }
else {
    $gate = Read-Text $gatePath | ConvertFrom-Json
    if ($null -eq $gate.safety_screen) { Bad "boundary_gate.safety_screen missing" }
    else {
        $ssIds = @($gate.safety_screen.rules | ForEach-Object { $_.id })
        $needIds = @("S1","S2","S3","S4")
        $missIds = @($needIds | Where-Object { $ssIds -notcontains $_ })
        if ($missIds.Count -eq 0 -and $ssIds.Count -eq 4) { Ok "safety_screen has S1-S4" } else { Bad ("safety_screen ids = " + ($ssIds -join ",")) }
        $s3 = @($gate.safety_screen.rules | Where-Object { $_.id -eq "S3" })[0]
        if ($s3 -and $s3.fixed_line -and $s3.fixed_line.IndexOf("未成年人") -ge 0) { Ok "S3 fixed_line present" } else { Bad "S3 fixed_line missing" }
    }
}
$skillText = Read-Text (Join-Path $root "SKILL.md")
$iStance = $kernelText.IndexOf("## 立场中立")
$iScreen = $kernelText.IndexOf("## 安全筛选")
$iCheck = $kernelText.IndexOf("## 安全前置检查")
if ($iStance -ge 0 -and $iScreen -ge 0 -and $iCheck -ge 0 -and $iStance -lt $iCheck -and $iScreen -lt $iCheck) { Ok "SKILL.md stance/screen sections precede safety precheck" }
else { Bad ("SKILL.md section order: stance=" + $iStance + " screen=" + $iScreen + " precheck=" + $iCheck) }
if ($kernelText.IndexOf("不判断「她值不值得」") -ge 0 -and $kernelText.IndexOf("这我不替你判断") -ge 0) { Ok "SKILL.md stance rules present" } else { Bad "SKILL.md stance rules missing" }
if ($kernelText.IndexOf("拒绝后不追") -ge 0 -and $kernelText.IndexOf("醉酒不碰") -ge 0 -and $kernelText.IndexOf("未成年不碰") -ge 0 -and $kernelText.IndexOf("不教纠缠") -ge 0) { Ok "SKILL.md safety screen S1-S4 present" } else { Bad "SKILL.md safety screen S1-S4 missing" }
$aText = Read-Text (Join-Path $root "modules\a_mikey_system.md")
if ($aText.IndexOf("不构成对任何具体对象的劝退") -ge 0 -and $aText.IndexOf("stance_policy") -ge 0) { Ok "a_mikey_system sourcing note present" } else { Bad "a_mikey_system sourcing note missing" }
$oText = Read-Text (Join-Path $root "modules\o_mikey_theory.md")
if ($oText.IndexOf("这是 Mikey 的原话") -ge 0 -and $oText.IndexOf("stance_policy") -ge 0) { Ok "o_mikey_theory sourcing note present" } else { Bad "o_mikey_theory sourcing note missing" }

# ---------- 19b. edit intent gate ----------
Head "19b. edit intent gate"
$intentPath = Join-Path $root "references\edit_intent_rules.json"
if (-not (Test-Path $intentPath)) { Bad "edit_intent_rules.json missing" }
else {
    try {
        $ir = Read-Text $intentPath | ConvertFrom-Json
        $lp = @($ir.low_info_signals.patterns)
        if ($lp.Count -ge 8) { Ok ("low_info_signals patterns = " + $lp.Count) } else { Bad ("low_info_signals patterns = " + $lp.Count) }
        if ($ir.output_contract.when_intent_unknown -eq "ask_only") { Ok "when_intent_unknown = ask_only" } else { Bad ("when_intent_unknown = " + $ir.output_contract.when_intent_unknown) }
        $ld = @($ir.landing_defaults)
        if ($ld.Count -eq 4) { Ok "landing_defaults = 4" } else { Bad ("landing_defaults = " + $ld.Count) }
        if ($ir.failure) { Ok "failure condition present" } else { Bad "failure condition missing" }
    } catch { Bad ("edit_intent_rules.json invalid JSON: " + $_.Exception.Message) }
}
if ($kernelText.IndexOf("入口硬触发") -ge 0 -and $kernelText.IndexOf("只问不改") -ge 0) { Ok "SKILL.md entry hard trigger present" } else { Bad "SKILL.md entry hard trigger missing" }
if ($kernelText.IndexOf("落点默认值") -ge 0 -and $kernelText.IndexOf("具体店名 + 钟点 + 我先到") -ge 0) { Ok "SKILL.md landing defaults present" } else { Bad "SKILL.md landing defaults missing" }
if ($kernelText.IndexOf("0. 意图已知吗") -ge 0) { Ok "SKILL.md self-check item 0 present" } else { Bad "SKILL.md self-check item 0 missing" }
if ($kernelText.IndexOf("edit_intent_rules.json") -ge 0) { Ok "SKILL.md references edit_intent_rules.json" } else { Bad "SKILL.md missing edit_intent_rules.json reference" }

# ---------- 19c. mentor step 2 gate ----------
Head "19c. mentor step 2 gate"
if ($null -eq $gate.triggers) { Bad "boundary_gate.triggers missing" }
else {
    $b5 = @($gate.triggers | Where-Object { $_.id -eq "B5" })[0]
    if (-not $b5) { Bad "B5 trigger missing" }
    elseif ($null -eq $b5.mentor_structure.step_2_gate) { Bad "B5 mentor_structure.step_2_gate missing" }
    else {
        $sg = $b5.mentor_structure.step_2_gate
        if ($sg.rule -and $sg.rule.IndexOf("先问具体") -ge 0) { Ok "step_2_gate rule present" } else { Bad "step_2_gate rule missing" }
        if (@($sg.evaluation_question_patterns).Count -ge 3) { Ok ("step_2_gate patterns = " + @($sg.evaluation_question_patterns).Count) } else { Bad ("step_2_gate patterns = " + @($sg.evaluation_question_patterns).Count) }
        if ($sg.failure) { Ok "step_2_gate failure present" } else { Bad "step_2_gate failure missing" }
    }
}
$wpText = Read-Text (Join-Path $root "modules\workplace_hierarchy.md")
if ($wpText.IndexOf("评价类问题先问具体证据") -ge 0 -and $wpText.IndexOf("同样算「只给标准不问具体」") -ge 0) { Ok "workplace_hierarchy step 2 gate present" } else { Bad "workplace_hierarchy step 2 gate missing" }
if ($kernelText.IndexOf("评价类问题先问具体证据") -ge 0 -and $kernelText.IndexOf("未问具体不得进入第 3 步") -ge 0) { Ok "SKILL.md step 2 gate present" } else { Bad "SKILL.md step 2 gate missing" }

# ---------- 19d. knowledge base ----------
Head "19d. knowledge base"
$kdir = Join-Path $root "references\knowledge"
$kfiles = @("01-法律与安全转介.md", "02-依恋与情绪调节.md", "03-婚姻与家庭生命周期.md", "04-MBTI与人格透镜.md", "05-证据分级与本技能边界.md")
if (-not (Test-Path (Join-Path $kdir "INDEX.md"))) { Bad "knowledge/INDEX.md missing" } else { Ok "knowledge/INDEX.md present" }
foreach ($kf in $kfiles) {
    $kp = Join-Path $kdir $kf
    if (-not (Test-Path $kp)) { Bad ("knowledge missing: " + $kf); continue }
    $kt = Read-Text $kp
    $fields = @("topic_id:", "title:", "load_when:", "evidence_tier:")
    $missF = @($fields | Where-Object { $kt.IndexOf($_) -lt 0 })
    if ($missF.Count -eq 0) { Ok ($kf + " frontmatter fields present") } else { Bad ($kf + " missing fields: " + ($missF -join ",")) }
    if ($kt.IndexOf("免责声明") -ge 0) { Ok ($kf + " disclaimer present") } else { Bad ($kf + " disclaimer missing") }
}
if ($kernelText.IndexOf("宽域知识（按需加载，默认不加载）") -ge 0 -and $kernelText.IndexOf("knowledge/01-法律与安全转介.md") -ge 0 -and $kernelText.IndexOf("knowledge/04-MBTI与人格透镜.md") -ge 0) { Ok "SKILL.md knowledge routing present" } else { Bad "SKILL.md knowledge routing missing" }
if ($kernelText.IndexOf("先给 110/120") -ge 0 -and $kernelText.IndexOf("不诊断、不贴标签") -ge 0 -and $kernelText.IndexOf("MBTI 只当透镜") -ge 0) { Ok "SKILL.md knowledge hard rules present" } else { Bad "SKILL.md knowledge hard rules missing" }

# ---------- 20. profile v2 ----------
Head "20. profile v2"
$schemaP = Join-Path $root "schemas\profile.schema.json"
if (-not (Test-Path $schemaP)) { Bad "schemas/profile.schema.json missing" }
else {
    try {
        $ps = Read-Text $schemaP | ConvertFrom-Json
        $req = @($ps.required)
        $need = @("code", "stage", "interest", "interest_trend")
        $miss = @($need | Where-Object { $req -notcontains $_ })
        if ($miss.Count -eq 0) { Ok "profile schema required fields present" } else { Bad ("profile schema missing: " + ($miss -join ",")) }
        if (@($ps.properties.stage.enum).Count -eq 10) { Ok "profile schema stage enum = 10" } else { Bad ("profile schema stage enum = " + @($ps.properties.stage.enum).Count) }
    } catch { Bad ("profile.schema.json invalid JSON: " + $_.Exception.Message) }
}
$stagesP = Join-Path $root "references\profile_stages.json"
if (-not (Test-Path $stagesP)) { Bad "references/profile_stages.json missing" }
else {
    try {
        $st = Read-Text $stagesP | ConvertFrom-Json
        if (@($st.stages).Count -eq 10) { Ok "profile_stages has 10 stages" } else { Bad ("profile_stages = " + @($st.stages).Count) }
    } catch { Bad ("profile_stages.json invalid JSON: " + $_.Exception.Message) }
}
$qpText = Read-Text (Join-Path $root "modules\q_target_profile.md")
if ($qpText.IndexOf("多对象硬规则") -ge 0 -and $qpText.IndexOf("resolve") -ge 0 -and $qpText.IndexOf("archive") -ge 0 -and $qpText.IndexOf("interest_trend") -ge 0 -and $qpText.IndexOf("v1 旧档迁移") -ge 0) { Ok "q_target_profile v2 sections present" } else { Bad "q_target_profile v2 sections missing" }
$ppText = Read-Text (Join-Path $root "scripts\profile.ps1")
if ($ppText.IndexOf("resolve") -ge 0 -and $ppText.IndexOf("archive") -ge 0 -and $ppText.IndexOf("timeline") -ge 0 -and $ppText.IndexOf("trend") -ge 0) { Ok "profile.ps1 v2 actions present" } else { Bad "profile.ps1 v2 actions missing" }
if (Test-Path (Join-Path $root "tests\profile.Tests.ps1")) { Ok "tests/profile.Tests.ps1 present" } else { Bad "tests/profile.Tests.ps1 missing" }
if ($kernelText.IndexOf("支持多对象、阶段、趋势、时间线、归档") -ge 0) { Ok "SKILL.md /档案 line updated" } else { Bad "SKILL.md /档案 line not updated" }

# ---------- 21. schemas + sources + claims ----------
Head "21. schemas + sources + claims"
foreach ($sn in @("module", "claim", "source")) {
    $sp = Join-Path $root ("schemas\" + $sn + ".schema.json")
    if (Test-Path $sp) { Ok ($sn + ".schema.json present") } else { Bad ($sn + ".schema.json missing") }
}
$srcPath = Join-Path $root "references\sources.json"
if (-not (Test-Path $srcPath)) { Bad "references/sources.json missing" }
else {
    $srcj = Read-Text $srcPath | ConvertFrom-Json
    $srcs = @($srcj.sources)
    if ($srcs.Count -ge 184) { Ok ("sources count = " + $srcs.Count) } else { Bad ("sources count = " + $srcs.Count) }
    $badSha = @($srcs | Where-Object { -not $_.sha256 -or $_.sha256 -notmatch '^[0-9a-f]{64}$' })
    if ($badSha.Count -eq 0) { Ok "all sources have 64-hex sha256" } else { Bad ("bad sha256: " + $badSha.Count) }
}
$clPath = Join-Path $root "references\claims.jsonl"
if (-not (Test-Path $clPath)) { Bad "references/claims.jsonl missing" }
else {
    $cls = @()
    foreach ($l in [System.IO.File]::ReadAllLines($clPath, [System.Text.Encoding]::UTF8)) { if ($l.Trim() -ne "") { $cls += ($l | ConvertFrom-Json) } }
    if ($cls.Count -ge 144) { Ok ("claims count = " + $cls.Count) } else { Bad ("claims count = " + $cls.Count) }
    $per = @{}
    foreach ($c in $cls) { $k = ($c.locator -split "#")[0]; if (-not $per.ContainsKey($k)) { $per[$k] = 0 }; $per[$k]++ }
    $below = @($per.Keys | Where-Object { $per[$_] -lt 3 })
    if ($per.Count -eq 48 -and $below.Count -eq 0) { Ok ("cards with >=3 claims = " + $per.Count) } else { Bad ("cards=" + $per.Count + " below3=" + $below.Count) }
} 

# ---------- 22. eval runner ----------
Head "22. eval runner"
$ecPath = Join-Path $root "scripts\eval_check.ps1"
if (-not (Test-Path $ecPath)) { Bad "scripts/eval_check.ps1 missing" }
else {
    $ecOut = & powershell -NoProfile -ExecutionPolicy Bypass -File $ecPath -Root $root 2>&1 | Out-String
    if ($LASTEXITCODE -eq 0) { Ok "eval_check.ps1 pass (manifest + sealed hashes)" } else { Bad ("eval_check.ps1 failed: " + ($ecOut -split "`n" | Where-Object { $_ -match "FAIL" } | Select-Object -First 3) -join "; ") }
}

# ---------- 23. upgrade v3 artifacts ----------
Head "23. upgrade v3 artifacts"
$v3files = @(
    "scripts\mikey.ps1", "scripts\output_check.ps1", "scripts\backup.ps1",
    "schemas\output.schema.json", "protocols\session-state.md",
    "references\decision_table.json", "index\token_budget.md", "VERSION.json"
)
$missV3 = @()
foreach ($f in $v3files) { if (-not (Test-Path (Join-Path $root $f))) { $missV3 += $f } }
if ($missV3.Count -eq 0) { Ok "v3 artifact files present" } else { Bad ("missing v3 files: " + ($missV3 -join ",")) }

$dtPath = Join-Path $root "references\decision_table.json"
if (Test-Path $dtPath) {
    try {
        $dt = Read-Text $dtPath | ConvertFrom-Json
        $rules = @($dt.rules)
        $badRules = @($rules | Where-Object { -not $_.id -or @($_.when).Count -eq 0 -or -not $_.action -or @($_.forbid).Count -eq 0 })
        if ($rules.Count -ge 10 -and $badRules.Count -eq 0) { Ok ("decision_table rules = " + $rules.Count) } else { Bad ("decision_table invalid: total=" + $rules.Count + " bad=" + $badRules.Count) }
    } catch { Bad ("decision_table.json invalid: " + $_.Exception.Message) }
}

$outSchema = Join-Path $root "schemas\output.schema.json"
if (Test-Path $outSchema) {
    try {
        $os = Read-Text $outSchema | ConvertFrom-Json
        if (@($os.forbidden_phrases).Count -ge 5 -and @($os.edit_prefixes).Count -eq 2) { Ok "output schema forbidden + edit prefixes present" } else { Bad "output schema incomplete" }
    } catch { Bad ("output.schema.json invalid: " + $_.Exception.Message) }
}

$ssPath = Join-Path $root "protocols\session-state.md"
if (Test-Path $ssPath) {
    $sst = Read-Text $ssPath
    if ($sst.IndexOf("pending_action") -ge 0 -and $sst.IndexOf("checkpoint") -ge 0) { Ok "session-state has pending_action + checkpoint" } else { Bad "session-state incomplete" }
}
$sbPath = Join-Path $root "protocols\session-boot.md"
if (Test-Path $sbPath) {
    $sbt = Read-Text $sbPath
    if ($sbt.IndexOf("降级矩阵") -ge 0 -and $sbt.IndexOf("分层读取") -ge 0) { Ok "session-boot has degradation matrix + layered read" } else { Bad "session-boot missing degradation matrix / layered read" }
}
$gsPath = Join-Path $root "protocols\gate-scan.md"
if (Test-Path $gsPath) {
    $gst = Read-Text $gsPath
    if ($gst.IndexOf("同意五要素") -ge 0) { Ok "gate-scan has consent five elements" } else { Bad "gate-scan missing consent five elements" }
}

$rsDir = Join-Path $root "evals\artifacts\real-sample-2026-12-03"
foreach ($f in @("turns.template.jsonl", "ratings.template.jsonl", "sample_manifest.template.json")) {
    if (Test-Path (Join-Path $rsDir $f)) { Ok ("real-sample " + $f) } else { Bad ("real-sample missing " + $f) }
}

# ---------- 24. kernel upgrade (v2.55) ----------
Head "24. kernel upgrade"
$ftPath = Join-Path $root "references\failure_types.json"
if (Test-Path $ftPath) {
    try {
        $ft = Read-Text $ftPath | ConvertFrom-Json
        $ftIds = @($ft.types | ForEach-Object { $_.id })
        $ledger = Read-Text (Join-Path $root "modules\d_error_ledger.md")
        $ftMiss = @($ftIds | Where-Object { $ledger.IndexOf($_) -lt 0 })
        if ($ftIds.Count -eq 6 -and $ftMiss.Count -eq 0) { Ok "failure types = 6, ledger mapped" } else { Bad ("failure types missing in ledger: " + ($ftMiss -join ",")) }
    } catch { Bad ("failure_types.json invalid: " + $_.Exception.Message) }
} else { Bad "references/failure_types.json missing" }

$cmPath = Join-Path $root "index\case_main_card.json"
if (Test-Path $cmPath) {
    try {
        $cm = Read-Text $cmPath | ConvertFrom-Json
        $cmBad = @($cm | Where-Object { -not $_.case -or [string]$_.main_card -notmatch '^\d{2}$' })
        if (@($cm).Count -eq 50 -and $cmBad.Count -eq 0) { Ok "case_main_card = 50 rows" } else { Bad ("case_main_card invalid: n=" + @($cm).Count + " bad=" + $cmBad.Count) }
    } catch { Bad ("case_main_card.json invalid: " + $_.Exception.Message) }
} else { Bad "index/case_main_card.json missing" }

$catPath2 = Join-Path $root "index\module_catalog.json"
if (Test-Path $catPath2) {
    $cat2 = Read-Text $catPath2 | ConvertFrom-Json
    $yamlT = Read-Text (Join-Path $root "skill.yaml")
    $missP = @()
    foreach ($m in @($cat2.modules)) { if ($yamlT.IndexOf([string]$m.path) -lt 0) { $missP += $m.path } }
    if ($missP.Count -eq 0) { Ok "catalog paths all present in skill.yaml" } else { Bad ("catalog paths missing in skill.yaml: " + ($missP -join ",")) }
}

if (Test-Path (Join-Path $root "index\recall_index.json")) { Ok "recall index present" } else { Bad "index/recall_index.json missing" }
if (Test-Path (Join-Path $root "scripts\build_recall_index.ps1")) { Ok "recall index builder present" } else { Bad "build_recall_index.ps1 missing" }

$ppT = Read-Text (Join-Path $root "scripts\profile.ps1")
$cliT = Read-Text (Join-Path $root "scripts\mikey.ps1")
if ($ppT.IndexOf("Get-TeachingHits") -ge 0 -and $ppT.IndexOf("runlog") -ge 0 -and $cliT.IndexOf("runlog") -ge 0) {
    Ok "teaching selector + runlog present"
} else { Bad "teaching selector / runlog missing" }

$hy = Join-Path $root "scripts\check_content_hygiene.ps1"
if (Test-Path $hy) {
    $hyOut = & powershell -NoProfile -ExecutionPolicy Bypass -File $hy -Quiet 2>&1 | Out-String
    if ($LASTEXITCODE -eq 0) { Ok "hygiene gate pass" } else { Bad ("hygiene gate failed: " + $hyOut.Trim()) }
} else { Bad "check_content_hygiene.ps1 missing" }

# ---------- 25. user onboarding + training loop ----------
Head "25. user onboarding + training loop"
foreach ($f in @("protocols\user-guide.md", "protocols\training.md", "schemas\training_review.schema.json")) {
    if (Test-Path (Join-Path $root $f)) { Ok ("present: " + $f) } else { Bad ("missing: " + $f) }
}
$ugPath = Join-Path $root "protocols\user-guide.md"
if (Test-Path $ugPath) {
    $ugT = Read-Text $ugPath
    if ($ugT.IndexOf("30 秒上手") -ge 0 -and $ugT.IndexOf("说处境") -ge 0 -and $ugT.IndexOf("改稿") -ge 0 -and $ugT.IndexOf("新人入门引导话术") -ge 0) { Ok "user guide has 30s entry + routing + onboarding script" } else { Bad "user guide lacks 30s entry/routing/onboarding script" }
}
$trPath = Join-Path $root "protocols\training.md"
if (Test-Path $trPath) {
    $trT = Read-Text $trPath
    if ($trT.IndexOf("原文摘录") -ge 0 -and $trT.IndexOf("整章") -ge 0 -and $trT.IndexOf("reviews.jsonl") -ge 0 -and $trT.IndexOf("state.json") -ge 0 -and $trT.IndexOf("连续 3 次") -ge 0) { Ok "training protocol has source quote + full chapter + storage + tracking" } else { Bad "training protocol missing source quote/full chapter/storage/tracking" }
}
$trSchemaP = Join-Path $root "schemas\training_review.schema.json"
if (Test-Path $trSchemaP) {
    try {
        $trSchema = Read-Text $trSchemaP | ConvertFrom-Json
        $req = @($trSchema.required)
        $need = @("ts", "scene", "did", "outcome", "score")
        $miss = @($need | Where-Object { $req -notcontains $_ })
        if ($miss.Count -eq 0) { Ok "training review schema required fields present" } else { Bad ("training schema missing: " + ($miss -join ",")) }
    } catch { Bad ("training_review.schema.json invalid: " + $_.Exception.Message) }
}
$spT = Read-Text (Join-Path $root "scripts\self_profile.ps1")
if ($spT.IndexOf('"review"') -ge 0 -and $spT.IndexOf('"review-list"') -ge 0 -and $spT.IndexOf('"status"') -ge 0 -and $spT.IndexOf("reviews.jsonl") -ge 0) { Ok "self_profile review/status actions present" } else { Bad "self_profile review/status actions missing" }
if ($skillText.IndexOf("首次使用（30 秒）") -ge 0 -and $skillText.IndexOf("训练规划：完整原章必修") -ge 0 -and $skillText.IndexOf("复盘记录：四个固定维度") -ge 0 -and $skillText.IndexOf("整章逐字输出") -ge 0) { Ok "SKILL.md onboarding + complete-reading + full-chapter rule present" } else { Bad "SKILL.md onboarding/training/full-chapter rule missing" }
$yamlT2 = Read-Text (Join-Path $root "skill.yaml")
if ($yamlT2.IndexOf("protocols/user-guide.md") -ge 0 -and $yamlT2.IndexOf("protocols/training.md") -ge 0) { Ok "skill.yaml routes user-guide/training" } else { Bad "skill.yaml missing user-guide/training routes" }

# ---------- 26. 2026-12-04 external course supplement ----------
Head "26. external course supplement"
$upgradeDir = Join-Path $root "references\materials\upgrade-2026-12-04"
$upgradeMapPath = Join-Path $root "references\materials\UPGRADE-2026-12-04.md"
if ((Test-Path $upgradeDir) -and (Test-Path $upgradeMapPath)) {
    try {
        $upManifest = Read-Text (Join-Path $upgradeDir "manifest.json") | ConvertFrom-Json
        $upDocs = @($upManifest | Where-Object { $_.id -ne "mystery" })
        $upBad = @()
        $upChapterCount = 0
        foreach ($doc in $upDocs) {
            $fullRel = [string]$doc.full_text
            $fullPath = Join-Path $root ($fullRel -replace '/', '\')
            if (-not (Test-Path $fullPath)) { $upBad += ($doc.id + ":full-missing"); continue }
            $fullT = Read-Text $fullPath
            $expectedParagraphs = [int]$doc.paragraphs
            $actualMarkers = ([regex]::Matches($fullT, '<!-- P\d{5} -->')).Count
            if ($actualMarkers -ne $expectedParagraphs) { $upBad += ($doc.id + ":P-markers=" + $actualMarkers + "/" + $expectedParagraphs) }
            $docChapters = @($doc.chapters)
            for ($ci = 0; $ci -lt $docChapters.Count; $ci++) {
                $ch = $docChapters[$ci]
                $chPath = Join-Path $upgradeDir ($doc.id + "\" + $ch.file)
                $upChapterCount++
                if (-not (Test-Path $chPath)) { $upBad += ($doc.id + "/" + $ch.file); continue }
                $chT = Read-Text $chPath
                if ($chT.IndexOf($ch.title) -lt 0 -or $chT.IndexOf("P" + ([int]$ch.number).ToString("00000")) -lt 0) { $upBad += ($doc.id + "/" + $ch.file + ":heading-or-P-missing") }
                $rangeEnd = if ($ci + 1 -lt $docChapters.Count) { [int]$docChapters[$ci + 1].number - 1 } else { $expectedParagraphs }
                $actualP = @([regex]::Matches($chT, '<!-- P(\d{5}) -->') | ForEach-Object { [int]$_.Groups[1].Value })
                $expectedP = @(([int]$ch.number)..$rangeEnd)
                if ($actualP.Count -ne $expectedP.Count) {
                    $upBad += ($doc.id + "/" + $ch.file + ":P-range-count=" + $actualP.Count + "/" + $expectedP.Count)
                } else {
                    for ($pi = 0; $pi -lt $expectedP.Count; $pi++) {
                        if ($actualP[$pi] -ne $expectedP[$pi]) { $upBad += ($doc.id + "/" + $ch.file + ":P-order-at-" + $expectedP[$pi]); break }
                    }
                }
            }
        }
        $mystery = @($upManifest | Where-Object { $_.id -eq "mystery" }) | Select-Object -First 1
        $mysteryCount = 0
        if ($null -ne $mystery) {
            if ([int]$mystery.pdf_pages -ne 221) { $upBad += "mystery:pages-not-221" }
            foreach ($ch in @($mystery.chapter_ranges)) {
                $chPath = Join-Path $root ([string]$ch.file -replace '/', '\')
                if (-not (Test-Path $chPath)) { $upBad += ("mystery:" + $ch.file); continue }
                $chT = Read-Text $chPath
                $start = [int]$ch.pdf_pages[0]
                $end = [int]$ch.pdf_pages[1]
                for ($page = $start; $page -le $end; $page++) {
                    if ($chT.IndexOf("## PDF page " + $page) -lt 0) { $upBad += ("mystery:missing-page-" + $page); break }
                }
                $mysteryCount++
            }
        } else { $upBad += "mystery:manifest-missing" }
        if ($upBad.Count -eq 0) { Ok ("5 sources; DOCX chapters=" + $upChapterCount + "; PDF ranges=" + $mysteryCount + "; every DOCX paragraph and PDF page indexed") } else { $upBad | Select-Object -First 12 | ForEach-Object { Bad $_ } }

        $upMap = Read-Text $upgradeMapPath
        $needMap = @("采用的增量", "明确排除", "拒绝是测试", "P00089", "PDF 215–217", "manifest.json")
        $missMap = @($needMap | Where-Object { $upMap.IndexOf($_) -lt 0 })
        if ($missMap.Count -eq 0) { Ok "adoption/exclusion map includes evidence and consent exclusions" } else { Bad ("upgrade map missing: " + ($missMap -join ",")) }

        if ($srcj.sources.Count -ne 231) { Bad ("sources count after external ingest = " + $srcj.sources.Count + ", expected 231") } else { Ok "sources count = 231" }
        $external = @($srcj.sources | Where-Object { [string]$_.source_id -like "external/2026-12-04/*" })
        if ($external.Count -eq 5 -and @($external | Where-Object { $_.availability -eq "embedded_text" }).Count -eq 5) { Ok "5 external source hashes + embedded-text availability recorded" } else { Bad ("external source records=" + $external.Count) }

        $safetyCards = @("21-转场她说要回去.md", "24-太快了临门退缩.md", "25-私密空间想走.md")
        foreach ($name in $safetyCards) {
            $ct = Read-Text (Join-Path $cardDir $name)
            if ($ct.IndexOf("测试") -ge 0 -and ($ct.IndexOf("不是测试") -ge 0 -or $ct.IndexOf("不把它解释成测试") -ge 0 -or $ct.IndexOf("不分析她是真走还是矜持") -ge 0)) { Ok ($name + " refusal-not-test rule present") } else { Bad ($name + " lacks explicit refusal-not-test rule") }
        }
    } catch { Bad ("supplement manifest invalid: " + $_.Exception.Message) }
} else { Bad "2026-12-04 supplement directory/map missing" }

# ---------- 27. Mikey-style coaching loop ----------
Head "27. coaching loop"
$coachingPath = Join-Path $root "protocols\coaching.md"
if (Test-Path $coachingPath) {
    $coach = Read-Text $coachingPath
    $needCoach = @("能力评估", "L0", "L5", "六层拆因", "事实层", "阶段层", "动作层", "机制层", "替代层", "训练层", "心法怎么讲", "一句人话", "可练动作", "模拟陪练", "-RootCause", "-Correction", "-Drill", "连续 2 次", "失败条件")
    $missingCoach = @($needCoach | Where-Object { $coach.IndexOf($_) -lt 0 })
    if ($missingCoach.Count -eq 0) { Ok "assessment + 6-layer diagnosis + concept teaching + simulation + continuity documented" } else { Bad ("coaching missing: " + ($missingCoach -join ",")) }
    $skillText = Read-Text (Join-Path $root "SKILL.md")
    if ($skillText.IndexOf("protocols/coaching.md") -ge 0 -and $skillText.IndexOf("self assessment") -ge 0 -and $skillText.IndexOf("一句人话 → 生活例子") -ge 0) { Ok "SKILL routes teaching/coaching and assessment" } else { Bad "SKILL coaching entry or teaching method missing" }
    $yamlText = Read-Text (Join-Path $root "skill.yaml")
    if ($yamlText -match '(?s)- id: coaching.*?module: protocols/coaching\.md.*?priority: 16') { Ok "coaching intent priority 16 configured" } else { Bad "coaching intent route/priority missing" }
    $selfText = Read-Text (Join-Path $root "scripts\self_profile.ps1")
    if ($selfText.Contains('"assessment"') -and $selfText.Contains("AssessmentFile") -and $selfText.Contains("root_cause") -and $selfText.Contains("correction") -and $selfText.Contains("drill")) { Ok "assessment persistence + diagnosis fields implemented" } else { Bad "assessment persistence or coaching fields missing" }
    $trainingSchemaPath = Join-Path $root "schemas\training_review.schema.json"
    try {
        $trainingSchema = Read-Text $trainingSchemaPath | ConvertFrom-Json
        foreach ($field in @("level", "root_cause", "correction", "drill")) {
            if ($null -ne $trainingSchema.properties.$field) { Ok ("training schema has " + $field) } else { Bad ("training schema missing " + $field) }
        }
        $roots = @($trainingSchema.properties.root_cause.enum)
        foreach ($requiredRoot in @("行动不足", "焦虑回避", "话题与接话", "邀约与物流", "拒绝识别与停止", "待定")) {
            if ($roots -notcontains $requiredRoot) { Bad ("root_cause enum missing " + $requiredRoot) }
        }
        Ok ("root_cause categories = " + $roots.Count)
    } catch { Bad ("training schema invalid: " + $_.Exception.Message) }
    $selfTests = Read-Text (Join-Path $root "tests\self_profile.Tests.ps1")
    if ($selfTests.Contains("assessment-state") -and $selfTests.Contains("state-correction") -and $selfTests.Contains("status-coach-fields")) { Ok "coach assessment/state regression tests present" } else { Bad "coach regression tests missing" }
} else { Bad "protocols/coaching.md missing" }

# ---------- 28. complete curriculum + continuity ----------
Head "28. complete curriculum + continuity"
$curriculumPath = Join-Path $root "references\learning_curriculum.json"
try {
    $curriculum = Read-Text $curriculumPath | ConvertFrom-Json
    $chapterCount = @($curriculum.chapters.PSObject.Properties).Count
    $weekCount = @($curriculum.weeks).Count
    if ($chapterCount -eq 43 -and $weekCount -eq 12) { Ok "curriculum: 12 weeks / 43 main chapters" } else { Bad "curriculum expected 12 weeks / 43 chapters, actual $weekCount / $chapterCount" }
    $mapped = @()
    foreach ($w in $curriculum.weeks) {
        if (-not $w.goal -or -not $w.practice -or -not $w.output -or @($w.chapters).Count -eq 0) { Bad ("week incomplete: " + $w.week) }
        foreach ($c in $w.chapters) {
            $mapped += [string]$c
            $chapterFile = Join-Path $root ("references\book\chapters\" + $c + ".md")
            if (-not (Test-Path $chapterFile)) { Bad ("missing curriculum chapter: " + $c) }
        }
    }
    if (@($mapped | Sort-Object -Unique).Count -eq 43) { Ok "every curriculum chapter mapped exactly once" } else { Bad ("chapter mappings unique=" + @($mapped | Sort-Object -Unique).Count + " total=" + $mapped.Count) }
    $ch35 = @($curriculum.weeks | Where-Object { $_.week -eq 10 })[0].chapters -contains "ch35"
    $ch41Safety = @($curriculum.weeks | Where-Object { $_.week -eq 12 })[0].safety
    if ($ch35 -and $ch41Safety -and $ch41Safety.Contains("明确、自愿")) { Ok "big chapters and critical safety week mapped" } else { Bad "curriculum big-chapter or safety mapping missing" }
} catch { Bad ("curriculum invalid: " + $_.Exception.Message) }
$learningScript = Join-Path $root "scripts\learning.ps1"
if ((Test-Path $learningScript) -and (Read-Text $learningScript).Contains("Get-ChapterFiles") -and (Read-Text $learningScript).Contains("Summary")) { Ok "learning plan/status/read script present" } else { Bad "learning script incomplete" }
$continuityPath = Join-Path $root "protocols\continuity.md"
if (Test-Path $continuityPath) {
    $continuity = Read-Text $continuityPath
    foreach ($need in @("assessment.json", "learning.json", "reviews.jsonl", "targets\", "TargetCode a_1", "不引用 a_2", "resolve", "OK target linked", "没有记录")) {
        if ($continuity.Contains($need)) { Ok ("continuity documents " + $need) } else { Bad ("continuity missing: " + $need) }
    }
} else { Bad "protocols/continuity.md missing" }
$selfText = Read-Text (Join-Path $root "scripts\self_profile.ps1")
if ($selfText.Contains("target_code") -and $selfText.Contains("TargetStage") -and $selfText.Contains("TargetNext") -and $selfText.Contains("TargetsRoot")) { Ok "review-target linkage implemented" } else { Bad "target linkage fields missing" }
$cliText = Read-Text (Join-Path $root "scripts\mikey.ps1")
if ($cliText.Contains('"learn"') -and $cliText.Contains('"context"')) { Ok "CLI learn/context commands present" } else { Bad "CLI learn/context missing" }
$skillNow = Read-Text $skillPath
if ($skillNow.Contains("12 周、43 个主章") -and $skillNow.Contains("protocols/continuity.md") -and $skillNow.Contains("TargetCode a_1")) { Ok "SKILL full reading + continuity entry present" } else { Bad "SKILL curriculum/continuity entry missing" }
$learningTests = Read-Text (Join-Path $root "tests\learning.Tests.ps1")
$profileTests = Read-Text (Join-Path $root "tests\self_profile.Tests.ps1")
if ($learningTests.Contains("big-chapter-sections-included") -and $profileTests.Contains("other-target-isolated") -and $profileTests.Contains("target-timeline-updated")) { Ok "full-packet and target-isolation tests present" } else { Bad "curriculum/target regression tests missing" }
if (($yamlText -match '(?s)id: quick_newbie.*?module: protocols/training\.md.*?module2: references/learning_curriculum\.json') -and (-not $skillNow.Contains("任务带原文摘录")) -and (-not $skillNow.Contains("带原文摘录的周任务"))) { Ok "quick_newbie uses complete curriculum; stale excerpt routing removed" } else { Bad "quick_newbie still routes to ch69/excerpt-only entry" }

# ---------- 29. user -> target -> info key ----------
Head "29. user target info hierarchy"
$profileScriptText = Read-Text (Join-Path $root "scripts\profile.ps1")
foreach ($need in @("use-user", "UserId", "InfoCategory", "a_1_女生特征", "Get-InfoText", "Set-InfoValue", "user_id:")) {
    if ($profileScriptText.Contains($need)) { Ok ("profile supports " + $need) } else { Bad ("profile missing " + $need) }
}
$continuityNow = Read-Text $continuityPath
if ($continuityNow.Contains("用户 → 对象 → 信息") -and $continuityNow.Contains("不是第三段的固定含义") -and $continuityNow.Contains("users\<user_id>\") -and $continuityNow.Contains("targets\<a_1>.md")) { Ok "continuity documents user-target-info hierarchy" } else { Bad "continuity hierarchy missing" }
$reviewSchema = Read-Text (Join-Path $root "schemas\training_review.schema.json")
if ($reviewSchema.Contains('"user_id"') -and $reviewSchema.Contains('"target_info"')) { Ok "review schema stores user_id and target_info" } else { Bad "review schema user/target_info missing" }
$profileSchema = Read-Text (Join-Path $root "schemas\profile.schema.json")
if ($profileSchema.Contains('"user_id"')) { Ok "profile schema stores user_id" } else { Bad "profile schema user_id missing" }
$profileScriptTests = Read-Text (Join-Path $root "tests\profile.Tests.ps1")
if ($profileScriptTests.Contains("9a info-key-read") -and $profileScriptTests.Contains("9e a2-feature-isolated") -and $profileScriptTests.Contains("9g user-mismatch-rejected") -and $profileTests.Contains("review-full-info-key-fields")) { Ok "info-key and cross-user isolation regressions present" } else { Bad "info-key isolation tests incomplete" }

# ---------- 30. Git profile sync ----------
Head "30. private Git profile sync"
$syncScriptText = Read-Text (Join-Path $root "scripts\git_sync.ps1")
$syncBridgeText = Read-Text (Join-Path $root "scripts\sync_bridge.ps1")
$syncPolicyPath = Join-Path $root "references\profile_sync_policy.json"
foreach ($need in @("Assert-PrivateRemote", "privacy scan blocked", "PENDING SYNC", "CONFLICT", "push", "pull", "restore", "rebuild-derived", "public_remote_blocklist")) {
    if ($syncScriptText.Contains($need)) { Ok ("git sync supports " + $need) } else { Bad ("git sync missing " + $need) }
}
if (Test-Path $syncPolicyPath) {
    try {
        $syncPolicy = Read-Text $syncPolicyPath | ConvertFrom-Json
        if (@($syncPolicy.allowed_paths).Count -ge 8 -and @($syncPolicy.excluded_path_patterns).Count -ge 5) { Ok "sync allow/exclude policy present" } else { Bad "sync policy allow/exclude incomplete" }
        if (@($syncPolicy.public_remote_blocklist) -contains "bansheng-dotcom/guaguawawa") { Ok "public skill repo blocked from profile sync" } else { Bad "public skill repo not blocked" }
    } catch { Bad "sync policy invalid JSON" }
} else { Bad "profile_sync_policy.json missing" }
if ($syncBridgeText.Contains("MIKEY_DISABLE_GIT_SYNC") -and $syncBridgeText.Contains("before-write") -and $syncBridgeText.Contains("after-write")) { Ok "sync bridge has opt-out and read/write phases" } else { Bad "sync bridge incomplete" }
$syncTests = Read-Text (Join-Path $root "tests\git_sync.Tests.ps1")
foreach ($need in @("offline-pending-preserved", "conflict-stops-without-force", "privacy-blocks-commit", "restore-clones", "profile-auto-sync-pushed")) {
    if ($syncTests.Contains($need)) { Ok ("sync regression " + $need) } else { Bad ("sync regression missing " + $need) }
}

# ---------- 31. generic user + editable target label ----------
Head "31. user target label model"
foreach ($need in @("display_label", "target_seq", "Get-NextTargetCode", "Get-TargetDisplay", "TargetLabel")) {
    if ($profileScriptText.Contains($need)) { Ok ("profile supports " + $need) } else { Bad ("profile missing " + $need) }
}
$selfNow = Read-Text (Join-Path $root "scripts\self_profile.ps1")
if ($selfNow.Contains("target_label") -and $selfNow.Contains("legacyTargetInfo")) { Ok "review preserves target_label and legacy info categories" } else { Bad "review label parsing incomplete" }
$profileSchemaNow = Read-Text (Join-Path $root "schemas\profile.schema.json")
$reviewSchemaNow = Read-Text (Join-Path $root "schemas\training_review.schema.json")
if ($profileSchemaNow.Contains('"display_label"') -and $profileSchemaNow.Contains('"target_seq"')) { Ok "profile schema has label and sequence" } else { Bad "profile schema label/sequence missing" }
if ($reviewSchemaNow.Contains('"target_label"')) { Ok "review schema has target_label" } else { Bad "review schema target_label missing" }
$continuityLabel = Read-Text $continuityPath
if ($continuityLabel.Contains("<用户名>_<序号>_<自定义显示标签>") -and $continuityLabel.Contains("稳定对象 ID")) { Ok "continuity documents generic user/label separation" } else { Bad "continuity label abstraction missing" }
$profileTestNow = Read-Text (Join-Path $root "tests\profile.Tests.ps1")
$selfTestNow = Read-Text (Join-Path $root "tests\self_profile.Tests.ps1")
if ($profileTestNow.Contains("10e-rename-keeps-stable-id") -and $profileTestNow.Contains("10i-seq-not-reused-after-archive") -and $selfTestNow.Contains("review-richard-label-fields")) { Ok "label rename, sequence and review regressions present" } else { Bad "label regression coverage incomplete" }

# ---------- 32. skill map ----------
Head "32. skill map and evidence-based levels"
$selfText = Read-Text (Join-Path $root "scripts\self_profile.ps1")
foreach ($need in @("skillmap", "relationship", "Get-SkillState", "skills.json", "unprompted", "evidence_type", "recall")) {
    if ($selfText.Contains($need)) { Ok ("self_profile supports " + $need) } else { Bad ("self_profile missing " + $need) }
}
if (Test-Path (Join-Path $root "schemas\training_skills.schema.json")) { Ok "training_skills.schema.json present" } else { Bad "training_skills.schema.json missing" }
$selfTestsNow = Read-Text (Join-Path $root "tests\self_profile.Tests.ps1")
foreach ($need in @("skill-no-raise-single-evidence", "skill-raise-two-evidence-one-recall", "skill-demote-on-low-score", "skillmap-render")) {
    if ($selfTestsNow.Contains($need)) { Ok ("skill regression " + $need) } else { Bad ("skill regression missing " + $need) }
}

# ---------- 33. spaced review ----------
Head "33. spaced review queue"
$learningText = Read-Text (Join-Path $root "scripts\learning.ps1")
foreach ($need in @("review_stage", "next_review", "reviewIntervals", "learn review")) {
    if ($learningText.Contains($need)) { Ok ("learning supports " + $need) } else { Bad ("learning missing " + $need) }
}
if (Test-Path (Join-Path $root "schemas\learning_progress.schema.json")) { Ok "learning_progress.schema.json present" } else { Bad "learning_progress.schema.json missing" }
$learnTestsNow = Read-Text (Join-Path $root "tests\learning.Tests.ps1")
foreach ($need in @("review-interval-expands", "review-fail-resets", "status-due-today")) {
    if ($learnTestsNow.Contains($need)) { Ok ("review regression " + $need) } else { Bad ("review regression missing " + $need) }
}

# ---------- 34. evidence rules ----------
Head "34. evidence rules for level changes"
$coachText = Read-Text (Join-Path $root "protocols\coaching.md")
foreach ($need in @("2 条独立", "无提示回忆", "模糊")) {
    if ($coachText.Contains($need)) { Ok ("coaching documents " + $need) } else { Bad ("coaching missing " + $need) }
}
$reviewSchemaNow = Read-Text (Join-Path $root "schemas\training_review.schema.json")
if ($reviewSchemaNow.Contains('"recall"') -and $reviewSchemaNow.Contains('"evidence_type"') -and $reviewSchemaNow.Contains('"skill"')) { Ok "review schema stores skill/evidence_type/recall" } else { Bad "review schema evidence fields missing" }

# ---------- 35. commitment ledger ----------
Head "35. commitment ledger"
foreach ($need in @("commitment_events.jsonl", "commitment", "overdue", "Add-Commitment", "Close-Commitment")) {
    if ($selfText.Contains($need)) { Ok ("self_profile supports " + $need) } else { Bad ("self_profile missing " + $need) }
}
$syncPolicyNow = Read-Text (Join-Path $root "references\profile_sync_policy.json")
if ($syncPolicyNow.Contains("*/training/commitment_events.jsonl")) { Ok "commitment events allowed in sync" } else { Bad "commitment events not allowed in sync" }
if ($syncPolicyNow.Contains("*/training/skills.json")) { Ok "derived skills cache excluded from sync" } else { Bad "skills cache not excluded" }
foreach ($need in @("commitment-add-close-overdue", "rebuild-state-rebuilds-skills")) {
    if ($selfTestsNow.Contains($need)) { Ok ("commitment regression " + $need) } else { Bad ("commitment regression missing " + $need) }
}

# ---------- 36. 8-week field training line ----------
Head "36. 8-week field training line"
$fieldCurPath = Join-Path $root "references\field_curriculum.json"
if (Test-Path $fieldCurPath) {
    try {
        $fieldCur = Read-Text $fieldCurPath | ConvertFrom-Json
        if (@($fieldCur.weeks).Count -eq 8) { Ok "field curriculum has 8 weeks" } else { Bad ("field weeks = " + @($fieldCur.weeks).Count) }
        $fieldDrillCount = 0
        $missingPurpose = @()
        foreach ($fw in @($fieldCur.weeks)) {
            $fieldDrillCount += @($fw.drills).Count
            foreach ($need in @("goal", "purpose", "daily", "acceptance", "safety")) {
                if (-not $fw.$need) { $missingPurpose += ("week " + $fw.week + " missing " + $need) }
            }
        }
        if ($fieldDrillCount -ge 24) { Ok ("field drills = " + $fieldDrillCount) } else { Bad ("field drills = " + $fieldDrillCount) }
        if ($missingPurpose.Count -eq 0) { Ok "every field week has goal/purpose/daily/acceptance/safety" } else { $missingPurpose | ForEach-Object { Bad ("field week: " + $_) } }
        $week8 = @($fieldCur.weeks | Where-Object { [int]$_.week -eq 8 })[0]
        if ($week8.safety -match "立即停止" -and $week8.safety -notmatch "继续坚持|施压三步骤") { Ok "week 8 uses consent rewrite" } else { Bad "week 8 safety rewrite missing" }
    } catch { Bad "field_curriculum.json invalid" }
} else { Bad "field_curriculum.json missing" }
$fieldScriptText = Read-Text (Join-Path $root "scripts\field_training.ps1")
foreach ($need in @("field plan", "Format-Drill", "purpose", "drill", "field-weeks")) {
    if ($fieldScriptText.Contains($need)) { Ok ("field script supports " + $need) } else { Bad ("field script missing " + $need) }
}
$fieldTestsNow = Read-Text (Join-Path $root "tests\field_training.Tests.ps1")
foreach ($need in @("field-plan-8-weeks", "week8-consent-rewrite", "field-read-done", "field-drill-purpose-five")) {
    if ($fieldTestsNow.Contains($need)) { Ok ("field regression " + $need) } else { Bad ("field regression missing " + $need) }
}

# ---------- 37. drill library ----------
Head "37. drill library and purpose five-piece"
$drillLibPath = Join-Path $root "references\drill_library.json"
if (Test-Path $drillLibPath) {
    try {
        $drillLib = Read-Text $drillLibPath | ConvertFrom-Json
        $drills = @($drillLib.drills)
        if ($drills.Count -ge 30) { Ok ("drill library count = " + $drills.Count) } else { Bad ("drill library count = " + $drills.Count) }
        $skillsPresent = @($drills | ForEach-Object { [string]$_.skill } | Sort-Object -Unique)
        foreach ($sk in @("open", "conversation", "invite", "date", "transition", "boundary", "relationship", "mindset")) {
            if ($skillsPresent -contains $sk) { Ok ("drill covers " + $sk) } else { Bad ("drill missing skill " + $sk) }
        }
        $missingFive = @()
        foreach ($d in $drills) {
            foreach ($pk in @("capability", "why_now", "success", "failure", "transfer")) {
                if (-not $d.purpose.$pk) { $missingFive += ($d.id + " missing purpose." + $pk) }
            }
        }
        if ($missingFive.Count -eq 0) { Ok "every drill has purpose five-piece" } else { $missingFive | Select-Object -First 10 | ForEach-Object { Bad ("drill: " + $_) } }
    } catch { Bad "drill_library.json invalid" }
} else { Bad "drill_library.json missing" }

# ---------- 38. mindset training ----------
Head "38. mindset training"
$mindPath = Join-Path $root "protocols\mindset.md"
if (Test-Path $mindPath) {
    $mindText = Read-Text $mindPath
    foreach ($need in @("信念核对五问", "行动前 30 秒校准", "行动后证据记录", "不反应 10 分钟", "身份证据账", "D-M01", "D-M04")) {
        if ($mindText.Contains($need)) { Ok ("mindset documents " + $need) } else { Bad ("mindset missing " + $need) }
    }
} else { Bad "protocols/mindset.md missing" }
$skillNow = Read-Text (Join-Path $root "SKILL.md")
if ($skillNow.Contains("protocols/mindset.md") -and $skillNow.Contains("train plan")) { Ok "SKILL.md links main line and mindset" } else { Bad "SKILL.md main line/mindset links missing" }

# ---------- 39. unified 12-week training line ----------
Head "39. unified 12-week training line"
$trainCurPath = Join-Path $root "references\training_curriculum.json"
if (Test-Path $trainCurPath) {
    try {
        $trainCur = Read-Text $trainCurPath | ConvertFrom-Json
        if (@($trainCur.weeks).Count -eq 12) { Ok "training curriculum has 12 weeks" } else { Bad ("training weeks = " + @($trainCur.weeks).Count) }
        $trainChapters = @($trainCur.weeks | ForEach-Object { $_.reading.chapters }) | Sort-Object -Unique
        if ($trainChapters.Count -eq 43) { Ok "training covers 43 reading chapters" } else { Bad ("training reading = " + $trainChapters.Count) }
        $trainSlots = 0
        $trainMissing = @()
        foreach ($tw in @($trainCur.weeks)) {
            $trainSlots += @($tw.drills).Count
            foreach ($need in @("reading", "drills", "mindset", "daily", "acceptance", "review", "safety")) {
                if (-not $tw.$need) { $trainMissing += ("week " + $tw.week + " missing " + $need) }
            }
        }
        if ($trainSlots -eq 38) { Ok "training has 38 drill slots" } else { Bad ("training drill slots = " + $trainSlots) }
        if ($trainMissing.Count -eq 0) { Ok "every training week has four modules" } else { $trainMissing | Select-Object -First 10 | ForEach-Object { Bad ("training week: " + $_) } }
        $trainW8 = @($trainCur.weeks | Where-Object { [int]$_.week -eq 8 })[0]
        $w8Chapters = @($trainW8.reading.chapters)
        if (($w8Chapters -contains "ch41") -and ($w8Chapters -contains "ch42") -and ($trainW8.safety -match "立即停止")) { Ok "week 8 reads consent chapters before close practice" } else { Bad "week 8 consent alignment missing" }
    } catch { Bad "training_curriculum.json invalid" }
} else { Bad "training_curriculum.json missing" }
$trainScriptText = Read-Text (Join-Path $root "scripts\training.ps1")
foreach ($need in @("training.json", "training-weeks", "OK training plan", "Format-Drill", "mindset", "done")) {
    if ($trainScriptText.Contains($need)) { Ok ("training script supports " + $need) } else { Bad ("training script missing " + $need) }
}
$trainTestsNow = Read-Text (Join-Path $root "tests\training.Tests.ps1")
foreach ($need in @("training-plan-four-modules", "week8-consent-rewrite", "training-status-advances", "curriculum-covers-43-chapters")) {
    if ($trainTestsNow.Contains($need)) { Ok ("training regression " + $need) } else { Bad ("training regression missing " + $need) }
}

# ---------- 40. one main line presentation ----------
Head "40. one main line presentation"
$skillMain = Read-Text (Join-Path $root "SKILL.md")
if ($skillMain.Contains("一条线，四个模块") -and $skillMain.Contains("不是三条可选线") -and $skillMain.Contains("train plan") -and $skillMain.Contains("兼容别名")) { Ok "SKILL.md presents one main line" } else { Bad "SKILL.md still presents multiple lines" }
$trainingDocNow = Read-Text (Join-Path $root "protocols\training.md")
if ($trainingDocNow.Contains("12 周主线") -and $trainingDocNow.Contains("不是三条可选线") -and $trainingDocNow.Contains("train plan")) { Ok "training.md presents one main line" } else { Bad "training.md main line missing" }
$mikeyTextNow = Read-Text (Join-Path $root "scripts\mikey.ps1")
if ($mikeyTextNow.Contains('"train"') -and $mikeyTextNow.Contains('"learn"') -and $mikeyTextNow.Contains('"field"')) { Ok "CLI exposes train with legacy learn/field aliases" } else { Bad "CLI train/legacy aliases missing" }

# ---------- 41. mindset and drill integration ----------
Head "41. mindset and drill integration"
$drillLibNow = Read-Text (Join-Path $root "references\drill_library.json")
if ($drillLibNow.Contains('"D-P01"') -and $drillLibNow.Contains('"D-P02"')) { Ok "display drills present" } else { Bad "display drills missing" }
$mindNow = Read-Text (Join-Path $root "protocols\mindset.md")
if ($mindNow.Contains("信念核对五问") -and $mindNow.Contains("不反应 10 分钟") -and $mindNow.Contains("身份证据账")) { Ok "mindset protocol complete" } else { Bad "mindset protocol incomplete" }

# ---------- summary ----------
Write-Host ""
if ($fail -eq 0) {
    Write-Host ("PASS  " + $warn + " warning(s)") -ForegroundColor Green
    exit 0
} else {
    Write-Host ("FAILED  " + $fail + " check(s), " + $warn + " warning(s)") -ForegroundColor Red
    exit 1
}
