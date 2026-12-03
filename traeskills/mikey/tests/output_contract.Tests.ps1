$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$pass = 0
$fail = 0
function Check([string]$name, [bool]$cond, [string]$detail) {
    if ($cond) { $script:pass++; Write-Output ("PASS " + $name) }
    else { $script:fail++; Write-Output ("FAIL " + $name + " :: " + $detail) }
}

$cp = Join-Path $root "references\output_contract.json"
Check "contract-exists" (Test-Path $cp) "missing"
$c = [System.IO.File]::ReadAllText($cp, [System.Text.Encoding]::UTF8) | ConvertFrom-Json
Check "three-modes" (@($c.modes.PSObject.Properties).Count -eq 3) "modes != 3"
Check "one-mode-limit" ($c.modes.one.paragraphs_max -eq 3 -and $c.modes.one.chars_max -eq 200) "one mode limit"
Check "edit-mode-two-lines" ($c.modes.edit.lines -eq 2 -and @($c.modes.edit.prefixes).Count -eq 2) "edit mode"
Check "full-mode-sections" (@($c.modes.full.sections).Count -eq 4) "full mode sections"
Check "impolite-evidence" ($c.impolite.require_quote_evidence -eq $true) "impolite evidence"
Check "forbidden>=7" (@($c.forbidden_phrases).Count -ge 7) "forbidden < 7"

$skill = [System.IO.File]::ReadAllText((Join-Path $root "SKILL.md"), [System.Text.Encoding]::UTF8)
Check "skill-documents-modes" ($skill.Contains("只两行") -and $skill.Contains("最多 3 段、200 字") -and $skill.Contains("全面分析档") -and $skill.Contains("不客气档")) "mode text missing"

$om = [System.IO.File]::ReadAllText((Join-Path $root "protocols\output-modes.md"), [System.Text.Encoding]::UTF8)
Check "protocol-modes-present" ($om.Contains("改稿档") -and $om.Contains("只说一条档") -and $om.Contains("全面分析档")) "protocol mode text missing"

Write-Output ""
Write-Output ("RESULT pass=" + $pass + " fail=" + $fail)
if ($fail -gt 0) { exit 1 } else { exit 0 }
