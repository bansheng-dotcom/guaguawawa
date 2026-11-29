# -*- coding: utf-8 -*-
"""R04 盲审评测：对 tests/judge_cases 下 20 份正文真实跑 blind_audit。

- faulty/*.md：每份正文首行用 `<!-- fault-code: CODE -->` 标注埋入的错误码；
- clean/*.md：无标注，期望零命中（clean 误报数 = 全部 finding 数）。
- 召回率 = 命中所埋错误码的 faulty 份数 / faulty 总份数。
- 召回 < 70% 或 clean 误报 > 2 → 退出码 1。

用例路径与答案均从目录和文件标注读取，不在脚本里硬编码。
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R04 = ROOT / "r04-watiaoci-reviewer"
CASES = ROOT / "tests" / "judge_cases"
RESULT_MARK = "__AGENT_RESULT__ "
FAULT_RE = re.compile(r"fault-code\s*:\s*([A-Z_]+)")
RECALL_MIN = 0.70
CLEAN_FP_MAX = 2


def run_case(path: Path) -> dict:
    """调用角色真实 CLI，解析单行 __AGENT_RESULT__。"""
    env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
    proc = subprocess.run(
        [sys.executable, "agent.py", "blind_audit", "run", "--input", str(path)],
        cwd=str(R04), capture_output=True, text=True, encoding="utf-8",
        errors="replace", env=env, timeout=120)
    for line in proc.stdout.splitlines():
        if line.startswith(RESULT_MARK):
            return json.loads(line[len(RESULT_MARK):])
    raise RuntimeError(f"{path.name} 未产出结果：{proc.stderr[-500:]}")


def expected_code(path: Path) -> str | None:
    m = FAULT_RE.search(path.read_text(encoding="utf-8"))
    return m.group(1) if m else None


def main() -> int:
    faulty = sorted((CASES / "faulty").glob("*.md"))
    clean = sorted((CASES / "clean").glob("*.md"))
    if not faulty or not clean:
        print(f"[eval] 用例缺失：faulty={len(faulty)} clean={len(clean)}", file=sys.stderr)
        return 1

    print(f"[eval] 用例：faulty={len(faulty)}  clean={len(clean)}")
    hits = 0
    missing_labels = 0
    for path in faulty:
        exp = expected_code(path)
        res = run_case(path)
        codes = sorted(res.get("by_code", {}))
        hit = bool(exp) and res.get("by_code", {}).get(exp, 0) > 0
        if not exp:
            missing_labels += 1
        hits += 1 if hit else 0
        print(f"  [faulty] {path.name}  期望={exp or '?'}  命中={','.join(codes) or '-'}  "
              f"{'HIT' if hit else 'MISS'}")

    clean_fp = 0
    for path in clean:
        res = run_case(path)
        codes = sorted(res.get("by_code", {}))
        clean_fp += len(res.get("findings", []))
        print(f"  [clean ] {path.name}  命中={','.join(codes) or '-'}  "
              f"findings={len(res.get('findings', []))}")

    total = len(faulty)
    recall = hits / total if total else 0.0
    print(f"\n[eval] 召回率：{hits}/{total} = {recall:.0%}（阈值 ≥{RECALL_MIN:.0%}）")
    print(f"[eval] clean 误报数：{clean_fp}（阈值 ≤{CLEAN_FP_MAX}）")
    if missing_labels:
        print(f"[eval] 警告：{missing_labels} 份 faulty 缺少 fault-code 标注")

    ok = recall >= RECALL_MIN and clean_fp <= CLEAN_FP_MAX and missing_labels == 0
    print(f"[eval] 结论：{'PASS' if ok else 'FAIL'}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
