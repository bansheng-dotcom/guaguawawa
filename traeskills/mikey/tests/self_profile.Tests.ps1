$ErrorActionPreference = "Stop"
$script = Join-Path $PSScriptRoot "..\scripts\self_profile.ps1"
$root = Join-Path $env:TEMP ("mikey-self-test-" + [guid]::NewGuid().ToString("N"))
New-Item -ItemType Directory -Path $root -Force | Out-Null

$pass = 0
$fail = 0
function Check([string]$name, [bool]$cond, [string]$detail) {
    if ($cond) { $script:pass++; Write-Output ("PASS " + $name) }
    else { $script:fail++; Write-Output ("FAIL " + $name + " :: " + $detail) }
}
function RunS([string[]]$a) {
    $oldEap = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $out = & powershell -NoProfile -ExecutionPolicy Bypass -File $script @a 2>&1 | Out-String
    } finally {
        $ErrorActionPreference = $oldEap
    }
    return $out
}
function ReadF([string]$path) {
    if (-not (Test-Path $path)) { return "" }
    return [System.IO.File]::ReadAllText($path, [System.Text.Encoding]::UTF8)
}

RunS @("add", "-Root", $root, "-Stuck", "开场不敢开", "-Quote", "在吗") | Out-Null
RunS @("add", "-Root", $root, "-Stuck", "开场不敢开", "-Quote", "你今天有空吗") | Out-Null
RunS @("add", "-Root", $root, "-Stuck", "开场不敢开", "-Quote", "算了") | Out-Null
$p = (RunS @("pattern", "-Root", $root)).Trim()
Check "pattern-3" ($p.Contains("pattern=开场不敢开") -and $p.Contains("count=3")) $p

$l = (RunS @("list", "-Root", $root)).Trim()
Check "list-count" ($l.Contains("self=3")) $l

$r = (RunS @("read", "-Root", $root))
Check "read-quote" ($r.Contains("在吗")) "quote missing"

$priv = (RunS @("add", "-Root", $root, "-Stuck", "其他", "-Quote", "13800138000")).Trim()
Check "privacy-phone" ($priv.StartsWith("FAIL privacy")) $priv

$root2 = Join-Path $env:TEMP ("mikey-self-none-" + [guid]::NewGuid().ToString("N"))
RunS @("add", "-Root", $root2, "-Stuck", "开场不敢开", "-Quote", "a") | Out-Null
RunS @("add", "-Root", $root2, "-Stuck", "开场不敢开", "-Quote", "b") | Out-Null
RunS @("add", "-Root", $root2, "-Stuck", "临门退缩", "-Quote", "c") | Out-Null
$p2 = (RunS @("pattern", "-Root", $root2)).Trim()
Check "pattern-none-under-3" ($p2.Contains("pattern=none")) $p2

$tr = Join-Path $root "training"
$rv = (RunS @("review", "-Root", $root, "-TrainingRoot", $tr, "-Scene", "搭讪", "-Task", "T01", "-Did", "开口说你好", "-Reaction", "她看了我一眼", "-Outcome", "说完没停", "-Score", "4", "-Mood", "3", "-Evidence", "原话", "-Next", "明天再试3次")).Trim()
Check "review-ok" ($rv.StartsWith("OK review")) $rv
Check "review-file" (Test-Path (Join-Path $tr "reviews.jsonl")) "reviews.jsonl missing"

$st = (RunS @("status", "-Root", $root, "-TrainingRoot", $tr)).Trim()
Check "status-count" ($st.Contains("training=1")) $st
Check "status-next" ($st.Contains("明天再试3次")) $st

$rl = (RunS @("review-list", "-Root", $root, "-TrainingRoot", $tr, "-Top", "5")).Trim()
Check "review-list" ($rl.Contains("reviews=1") -and $rl.Contains("搭讪")) $rl

$privReview = (RunS @("review", "-Root", $root, "-TrainingRoot", $tr, "-Scene", "网聊", "-Did", "加微信 wxid_abc", "-Outcome", "没回", "-Score", "2")).Trim()
Check "review-privacy" ($privReview.StartsWith("FAIL privacy")) $privReview

$root3 = Join-Path $env:TEMP ("mikey-self-blocked-" + [guid]::NewGuid().ToString("N"))
$tr3 = Join-Path $root3 "training"
1..3 | ForEach-Object { RunS @("review", "-Root", $root3, "-TrainingRoot", $tr3, "-Scene", "网聊", "-Did", "发了一句", "-Outcome", "没回", "-Score", "2", "-Next", "停一天") | Out-Null }
$st3 = (RunS @("status", "-Root", $root3, "-TrainingRoot", $tr3)).Trim()
Check "status-blocked" ($st3.Contains("blocked=True") -and $st3.Contains("top=网聊")) $st3

$emptyRoot = Join-Path $env:TEMP ("mikey-self-empty-" + [guid]::NewGuid().ToString("N"))
$e = (RunS @("list", "-Root", $emptyRoot)).Trim()
Check "empty-list" ($e -eq "self=0") $e

# Coach assessment + root-cause continuity
$coachRoot = Join-Path $env:TEMP ("mikey-self-coach-" + [guid]::NewGuid().ToString("N"))
$coachTr = Join-Path $coachRoot "training"
$selfRoot = Join-Path $coachRoot "self"
$a = (RunS @("assessment", "-Root", $selfRoot, "-TrainingRoot", $coachTr, "-Level", "L1", "-Evidence", "自述：最近7天开场2次，均未超过30秒", "-WeeklyHours", "4", "-FieldConditions", "可独自出门，无录像", "-Goal", "能自然认识成年女生并独立推进", "-Strengths", "愿意复盘并记录", "-Constraints", "工作日晚上较忙", "-Preference", "完整原章加逐层讲明白", "-RootCause", "开场与浅沟通", "-Track", "搭讪突击", "-Week", "1", "-Phase", "心理建设", "-Next", "本周完成3次30秒开场")).Trim()
Check "assessment-ok" ($a.StartsWith("OK assessment level=L1")) $a
$assessmentPath = Join-Path $coachTr "assessment.json"
Check "assessment-file" (Test-Path $assessmentPath) "assessment.json missing"
$assessment = [System.IO.File]::ReadAllText($assessmentPath, [System.Text.Encoding]::UTF8) | ConvertFrom-Json
Check "assessment-hours" ($assessment.weekly_hours -eq 4 -and $assessment.field_conditions -eq "可独自出门，无录像") ($assessment | ConvertTo-Json -Compress)
Check "assessment-profile-fields" ($assessment.goal -eq "能自然认识成年女生并独立推进" -and $assessment.strengths -eq "愿意复盘并记录" -and $assessment.constraints -eq "工作日晚上较忙" -and $assessment.preference -eq "完整原章加逐层讲明白") ($assessment | ConvertTo-Json -Compress)
$initialState = [System.IO.File]::ReadAllText((Join-Path $coachTr "state.json"), [System.Text.Encoding]::UTF8) | ConvertFrom-Json
Check "assessment-state" ($initialState.level -eq "L1" -and $initialState.root_cause -eq "开场与浅沟通" -and $initialState.track -eq "搭讪突击" -and $initialState.week -eq 1 -and $initialState.phase -eq "心理建设" -and $initialState.review_count -eq 0) ($initialState | ConvertTo-Json -Compress)

$rv2 = RunS @("review", "-Root", $selfRoot, "-TrainingRoot", $coachTr, "-Scene", "搭讪", "-Level", "L1", "-Did", "开场后连续查户口，30秒内结束", "-Reaction", "对方礼貌回应后离开", "-Outcome", "未加联系方式", "-Score", "2", "-Mood", "2", "-RootCause", "话题与接话", "-Correction", "把连续提问改成先给一个真实信息再抛一个轻松问题", "-Drill", "模拟3次陈述加提问", "-Next", "明天先做3轮模拟，再实战1次")
Check "coach-review-ok" ($rv2.StartsWith("OK review")) $rv2
$lastLine = @(Get-Content (Join-Path $coachTr "reviews.jsonl") -Encoding UTF8 | Where-Object { $_.Trim() } | Select-Object -Last 1)[0]
$lastReview = $lastLine | ConvertFrom-Json
Check "review-root-drill" ($lastReview.root_cause -eq "话题与接话" -and $lastReview.drill -eq "模拟3次陈述加提问") $lastLine
$coachState = [System.IO.File]::ReadAllText((Join-Path $coachTr "state.json"), [System.Text.Encoding]::UTF8) | ConvertFrom-Json
Check "state-correction" ($coachState.root_cause -eq "话题与接话" -and $coachState.correction -eq "把连续提问改成先给一个真实信息再抛一个轻松问题") ($coachState | ConvertTo-Json -Compress)
$stCoach = (RunS @("status", "-Root", $selfRoot, "-TrainingRoot", $coachTr)).Trim()
Check "status-coach-fields" ($stCoach.Contains("level=L1 root=话题与接话 drill=模拟3次陈述加提问") -and $stCoach.Contains("correction=把连续提问")) $stCoach
Check "status-shows-user-context" ($stCoach.Contains("weekly_hours=4") -and $stCoach.Contains("goal=能自然认识成年女生并独立推进") -and $stCoach.Contains("constraints=工作日晚上较忙") -and $stCoach.Contains("preference=完整原章加逐层讲明白")) $stCoach

$badLevel = (RunS @("assessment", "-Root", $selfRoot, "-TrainingRoot", $coachTr, "-Level", "L9", "-Evidence", "x")).Trim()
Check "assessment-invalid-level" ($badLevel.Contains("Cannot validate argument") -or $badLevel.StartsWith("FAIL missing")) $badLevel
$badRoot = (RunS @("review", "-Root", $selfRoot, "-TrainingRoot", $coachTr, "-Scene", "搭讪", "-Did", "x", "-Outcome", "y", "-Score", "3", "-RootCause", "瞎猜的心态")).Trim()
Check "review-invalid-root" ($badRoot.Contains("Cannot validate argument")) $badRoot

# A later reassessment must refresh the current state, not only assessment.json.
$reassess = RunS @("assessment", "-Root", $selfRoot, "-TrainingRoot", $coachTr, "-Level", "L2", "-Evidence", "新增证据：能聊10分钟并约出一次", "-WeeklyHours", "6", "-FieldConditions", "可周末实战", "-RootCause", "邀约与物流", "-Next", "本周完成一次明确时间地点邀约")
Check "reassessment-ok" ($reassess.StartsWith("OK assessment level=L2")) $reassess
$reState = [System.IO.File]::ReadAllText((Join-Path $coachTr "state.json"), [System.Text.Encoding]::UTF8) | ConvertFrom-Json
Check "reassessment-state-refresh" ($reState.level -eq "L2" -and $reState.root_cause -eq "邀约与物流" -and $reState.next_action -eq "本周完成一次明确时间地点邀约" -and $reState.review_count -eq 1) ($reState | ConvertTo-Json -Compress)
$reAssessment = [System.IO.File]::ReadAllText($assessmentPath, [System.Text.Encoding]::UTF8) | ConvertFrom-Json
Check "reassessment-hours-update" ($reAssessment.weekly_hours -eq 6 -and $reAssessment.field_conditions -eq "可周末实战") ($reAssessment | ConvertTo-Json -Compress)
Check "reassessment-optional-profile-preserved" ($reAssessment.goal -eq "能自然认识成年女生并独立推进" -and $reAssessment.strengths -eq "愿意复盘并记录" -and $reAssessment.constraints -eq "工作日晚上较忙" -and $reAssessment.preference -eq "完整原章加逐层讲明白") ($reAssessment | ConvertTo-Json -Compress)

# Unknown weekly capacity must not be fabricated as zero; omitted next must survive reassessment.
$unknownRoot = Join-Path $env:TEMP ("mikey-self-unknown-" + [guid]::NewGuid().ToString("N"))
$unknownTr = Join-Path $unknownRoot "training"
$unknownSelf = Join-Path $unknownRoot "self"
$u1 = RunS @("assessment", "-Root", $unknownSelf, "-TrainingRoot", $unknownTr, "-Level", "L0", "-Evidence", "自述：新手", "-Next", "先读ch01")
Check "assessment-unknown-hours" ($u1.StartsWith("OK assessment") -and $null -eq ([System.IO.File]::ReadAllText((Join-Path $unknownTr "assessment.json"), [System.Text.Encoding]::UTF8) | ConvertFrom-Json).weekly_hours) $u1
$u2 = RunS @("assessment", "-Root", $unknownSelf, "-TrainingRoot", $unknownTr, "-Level", "L0", "-Evidence", "补充自述：还没实测", "-WeeklyHours", "0")
$uAssessment = [System.IO.File]::ReadAllText((Join-Path $unknownTr "assessment.json"), [System.Text.Encoding]::UTF8) | ConvertFrom-Json
Check "assessment-zero-known-and-next-preserved" ($uAssessment.weekly_hours -eq 0 -and $uAssessment.weekly_hours_known -eq $true -and $uAssessment.next -eq "先读ch01") ($uAssessment | ConvertTo-Json -Compress)
$uState = [System.IO.File]::ReadAllText((Join-Path $unknownTr "state.json"), [System.Text.Encoding]::UTF8) | ConvertFrom-Json
Check "assessment-next-state-preserved" ($uState.next_action -eq "先读ch01") ($uState | ConvertTo-Json -Compress)

# Target-linked reviews: a_1 gets its own timeline; a_2 remains untouched.
$targetsRoot = Join-Path $coachRoot "targets"
$targetScript = Join-Path $PSScriptRoot "..\scripts\profile.ps1"
& powershell -NoProfile -ExecutionPolicy Bypass -File $targetScript create -Root $targetsRoot -Code "a_1" -Aliases "A1" -Stage "开场破冰" -Interest 3 -Next "下次先说明来意" | Out-Null
& powershell -NoProfile -ExecutionPolicy Bypass -File $targetScript create -Root $targetsRoot -Code "a_2" -Stage "建立好感" -Interest 4 | Out-Null
$linked = RunS @("review", "-Root", $selfRoot, "-TrainingRoot", $coachTr, "-Scene", "搭讪", "-TargetCode", "a_1", "-TargetStage", "建立好感", "-TargetInterest", "3", "-TargetNext", "本周内聊一次并约咖啡", "-Did", "说明来意后聊了三分钟", "-Reaction", "她主动问了一句做什么", "-Outcome", "收到联系方式", "-Score", "4", "-RootCause", "开场与浅沟通", "-Correction", "保持来意清楚，减少连续提问", "-Next", "下次只练话题信息交换")
Check "review-target-linked" ($linked.Contains("OK target linked a_1") -and $linked.Contains("OK review")) $linked
$a1Text = ReadF (Join-Path $targetsRoot "a_1.md")
$a2Text = ReadF (Join-Path $targetsRoot "a_2.md")
Check "target-timeline-updated" ($a1Text.Contains("训练复盘") -and $a1Text.Contains("她主动问了一句做什么") -and $a1Text.Contains("stage: 建立好感") -and $a1Text.Contains("next_action: 本周内聊一次并约咖啡")) $a1Text
Check "other-target-isolated" (-not $a2Text.Contains("训练复盘") -and $a2Text.Contains("stage: 建立好感") -and -not $a2Text.Contains("本周内聊一次并约咖啡")) $a2Text
$linkedReview = @(Get-Content (Join-Path $coachTr "reviews.jsonl") -Encoding UTF8 | Where-Object { $_.Trim() } | Select-Object -Last 1)[0] | ConvertFrom-Json
Check "review-json-target-code" ($linkedReview.target_code -eq "a_1") $linkedReview
$missingTarget = RunS @("review", "-Root", $selfRoot, "-TrainingRoot", $coachTr, "-Scene", "搭讪", "-TargetCode", "a_9", "-Did", "x", "-Outcome", "y", "-Score", "3")
Check "missing-target-without-stage-rejected" ($missingTarget.Contains("target not found: a_9")) $missingTarget

# Full info key a_1_聊天记录 maps to user a + target a_1, without creating a pseudo-target.
$fullKeyReview = RunS @("review", "-Root", $selfRoot, "-TrainingRoot", $coachTr, "-UserId", "a", "-Scene", "网聊", "-TargetCode", "a_1_聊天记录", "-Did", "先分享自己的周末再问展览", "-Reaction", "她回了照片并主动提问", "-Outcome", "聊了二十分钟", "-Score", "4", "-Next", "明天提一个具体咖啡邀约")
Check "review-full-info-key-linked" ($fullKeyReview.Contains("OK target linked a_1") -and $fullKeyReview.Contains("OK review")) $fullKeyReview
$fullKeyLine = @(Get-Content (Join-Path $coachTr "reviews.jsonl") -Encoding UTF8 | Where-Object { $_.Trim() } | Select-Object -Last 1)[0] | ConvertFrom-Json
Check "review-full-info-key-fields" ($fullKeyLine.user_id -eq "a" -and $fullKeyLine.target_code -eq "a_1" -and $fullKeyLine.target_info -eq "聊天记录") $fullKeyLine
Check "full-key-does-not-create-target" (-not (Test-Path (Join-Path $targetsRoot "a_1_聊天记录.md"))) "pseudo target file exists"
$wrongReviewUser = RunS @("review", "-Root", $selfRoot, "-TrainingRoot", $coachTr, "-UserId", "b", "-Scene", "网聊", "-TargetCode", "a_1_聊天记录", "-Did", "x", "-Outcome", "y", "-Score", "3")
Check "review-user-mismatch-rejected" ($wrongReviewUser.Contains("user mismatch")) $wrongReviewUser

# Rebuild derived state from append-only reviews after deleting state files.
Remove-Item -LiteralPath (Join-Path $coachTr "state.json") -Force
Remove-Item -LiteralPath (Join-Path $coachTr "state.md") -Force
$rebuilt = RunS @("rebuild-state", "-Root", $selfRoot, "-TrainingRoot", $coachTr, "-UserId", "a")
$rebuiltState = [System.IO.File]::ReadAllText((Join-Path $coachTr "state.json"), [System.Text.Encoding]::UTF8) | ConvertFrom-Json
Check "rebuild-state-from-reviews" ($rebuilt.Contains("OK rebuild-state") -and $rebuiltState.review_count -ge 2 -and (Test-Path (Join-Path $coachTr "state.md"))) $rebuilt

# Generic user + custom display label in review linkage.
$richardRoot = Join-Path $coachRoot "users\Richard"
$richardTargets = Join-Path $richardRoot "targets"
& powershell -NoProfile -ExecutionPolicy Bypass -File $targetScript create -Root $richardTargets -UserId Richard -Code Richard_1 -Label "海城160/36d" -Stage "开场破冰" | Out-Null
$richardReview = RunS @("review", "-Root", (Join-Path $richardRoot "self"), "-TrainingRoot", (Join-Path $richardRoot "training"), "-UserId", "Richard", "-Scene", "网聊", "-TargetCode", "Richard_1_海城160/36d", "-Did", "分享展览并提问", "-Reaction", "她回复了照片", "-Outcome", "聊了十分钟", "-Score", "4")
Check "review-richard-label-linked" ($richardReview.Contains("OK target linked Richard_1") -and $richardReview.Contains("OK review")) $richardReview
$richardLine = @(Get-Content (Join-Path $richardRoot "training\reviews.jsonl") -Encoding UTF8 | Where-Object { $_.Trim() } | Select-Object -Last 1)[0] | ConvertFrom-Json
Check "review-richard-label-fields" ($richardLine.user_id -eq "Richard" -and $richardLine.target_code -eq "Richard_1" -and $richardLine.target_label -eq "海城160/36d" -and $richardLine.target_info -eq "") $richardLine
Check "review-richard-no-pseudo-file" (-not (Test-Path (Join-Path $richardTargets "Richard_1_海城160_36d.md"))) "label became file"

# Skill map, evidence-gated level changes and commitment ledger.
$skillRoot = Join-Path $env:TEMP ("mikey-skill-" + [guid]::NewGuid().ToString("N"))
$skillTr = Join-Path $skillRoot "training"
$skillSelf = Join-Path $skillRoot "self"
$sa = RunS @("assessment", "-Root", $skillSelf, "-TrainingRoot", $skillTr, "-Level", "L2", "-Evidence", "自述：能聊十分钟", "-SkillLevels", "conversation=1")
Check "assessment-skill-seed" ($sa.Contains("OK assessment") -and $sa.Contains("conversation")) $sa
$r1 = RunS @("review", "-Root", $skillSelf, "-TrainingRoot", $skillTr, "-Scene", "网聊", "-Did", "先分享周末再提问", "-Outcome", "聊了十分钟", "-Score", "4", "-Evidence", "原话", "-EvidenceType", "原话", "-Recall", "unprompted", "-Next", "明天提咖啡邀约")
$sm1 = (RunS @("skillmap", "-Root", $skillSelf, "-TrainingRoot", $skillTr, "-Json")).Trim()
$j1 = $sm1 | ConvertFrom-Json
Check "skill-no-raise-single-evidence" ([int]$j1.skills.conversation.level -eq 1) $sm1
$reviewPath = Join-Path $skillTr "reviews.jsonl"
$reviewLines = @(Get-Content $reviewPath -Encoding UTF8 | Where-Object { $_.Trim() })
$firstReview = $reviewLines[0] | ConvertFrom-Json
$firstReview.ts = (Get-Date).AddDays(-1).ToString("yyyy-MM-dd") + " 10:00"
$reviewLines[0] = ($firstReview | ConvertTo-Json -Compress)
[System.IO.File]::WriteAllLines($reviewPath, $reviewLines, (New-Object System.Text.UTF8Encoding($false)))
$r2 = RunS @("review", "-Root", $skillSelf, "-TrainingRoot", $skillTr, "-Scene", "网聊", "-Did", "继续聊她的展览", "-Outcome", "聊了十五分钟", "-Score", "4", "-Evidence", "原话", "-EvidenceType", "原话", "-Recall", "prompted", "-Next", "明天提具体时间地点")
$sm2 = (RunS @("skillmap", "-Root", $skillSelf, "-TrainingRoot", $skillTr, "-Json")).Trim()
$j2 = $sm2 | ConvertFrom-Json
Check "skill-raise-two-evidence-one-recall" ([int]$j2.skills.conversation.level -eq 2) $sm2
$mapText = RunS @("skillmap", "-Root", $skillSelf, "-TrainingRoot", $skillTr)
Check "skillmap-render" ($mapText.Contains("技能地图") -and $mapText.Contains("relationship") -and $mapText.Contains("conversation")) $mapText
$r3 = RunS @("review", "-Root", $skillSelf, "-TrainingRoot", $skillTr, "-Scene", "网聊", "-Did", "连续提问", "-Outcome", "对方不回", "-Score", "2", "-Evidence", "转述", "-EvidenceType", "转述", "-Recall", "none", "-Next", "停一天")
$sm3 = (RunS @("skillmap", "-Root", $skillSelf, "-TrainingRoot", $skillTr, "-Json")).Trim()
$j3 = $sm3 | ConvertFrom-Json
Check "skill-demote-on-low-score" ([int]$j3.skills.conversation.level -eq 1) $sm3

$cl1 = RunS @("commitment", "list", "-Root", $skillSelf, "-TrainingRoot", $skillTr)
Check "commitment-auto-created" ($cl1.Contains("pending=") -and $cl1.Contains("明天提咖啡邀约")) $cl1
$commitEvents = @(Get-Content (Join-Path $skillTr "commitment_events.jsonl") -Encoding UTF8 | Where-Object { $_.Trim() })
$firstEvent = $commitEvents[0] | ConvertFrom-Json
$closed = RunS @("commitment", "close", "-Root", $skillSelf, "-TrainingRoot", $skillTr, "-CommitId", $firstEvent.id, "-CommitStatus", "done", "-Note", "完成")
Check "commitment-close" ($closed.Contains("OK commitment close")) $closed
$added = RunS @("commitment", "add", "-Root", $skillSelf, "-TrainingRoot", $skillTr, "-ActionText", "逾期测试", "-Due", "2020-01-01")
$cl2 = RunS @("commitment", "list", "-Root", $skillSelf, "-TrainingRoot", $skillTr)
Check "commitment-add-close-overdue" ($added.Contains("OK commitment add") -and $cl2.Contains("overdue=1") -and $cl2.Contains("逾期测试")) $cl2

Remove-Item -LiteralPath (Join-Path $skillTr "skills.json") -Force
$rb2 = RunS @("rebuild-state", "-Root", $skillSelf, "-TrainingRoot", $skillTr)
Check "rebuild-state-rebuilds-skills" ($rb2.Contains("OK rebuild-state") -and (Test-Path (Join-Path $skillTr "skills.json"))) $rb2

Write-Output ""
Write-Output ("RESULT pass=" + $pass + " fail=" + $fail)
if ($fail -gt 0) { exit 1 } else { exit 0 }
