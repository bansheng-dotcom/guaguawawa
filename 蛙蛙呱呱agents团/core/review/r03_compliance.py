# -*- coding: utf-8 -*-
"""R03 蛙守线：合规红线的独立复核（确定性版）。

只做两件事：
    1. 命中违法/伤害类红线词（带「不涉及/禁止/不得」等安全前缀的除外）；
    2. 正文引用法规/平台规则/资质时，必须挂到官方或平台规则来源。

不替代法务意见；命中即阻断，交人工复核。
"""
from __future__ import annotations

import re
from typing import Any, Dict, List

SCHEMA = "dsh.r03_signoff/v1"

#: 违法/伤害类硬红线（不是「色情」这类描述性词——法规条文里会合法出现）
RED_LINES = ("下药", "迷奸", "强奸", "偷拍", "迷药", "未成年", "儿童",
             "刷单", "虚假宣传", "规避审核", "绕开平台", "规避平台")
SAFE_PREFIX = ("不涉及", "不含", "不包括", "禁止", "不得", "严禁", "避免", "拒绝")

#: 需要官方/平台规则来源的合规议题
COMPLIANCE_TOPICS = ("广告法", "平台规则", "医疗器械", "经营许可", "资质", "合规")
OFFICIAL_HOSTS = ("gov.cn", "npc.gov.cn", "samr.gov.cn", "rules-center",
                  "suning.com", "meituan.com", "taobao.com", "jd.com")


def _section_texts(claims: Dict[str, Any]) -> List[str]:
    out: List[str] = []
    for s in (claims.get("sections") or []):
        if not isinstance(s, dict) or s.get("unavailable"):
            continue
        parts = [s.get("title"), s.get("question"), s.get("action"),
                 s.get("boundary"), s.get("falsifier")]
        for r in (s.get("reading") or []):
            if isinstance(r, dict):
                parts.append(r.get("text"))
        out.append(" ".join(str(x or "") for x in parts))
    return out


def _hit(text: str, word: str) -> bool:
    for m in re.finditer(re.escape(word), text):
        ctx = text[max(0, m.start() - 8):m.start()]
        if any(p in ctx for p in SAFE_PREFIX):
            continue
        return True
    return False


def review(claims: Dict[str, Any]) -> Dict[str, Any]:
    checks: List[Dict[str, Any]] = []
    failed: List[str] = []
    texts = _section_texts(claims)
    body = " ".join(texts)
    sources = [s for s in (claims.get("sources") or []) if isinstance(s, dict)]

    def ck(cid: str, ok: bool, msg: str) -> None:
        checks.append({"id": cid, "ok": bool(ok), "msg": msg})
        if not ok:
            failed.append(f"{cid}: {msg}")

    hits = sorted({w for w in RED_LINES if _hit(body, w)})
    ck("R03_red_lines", not hits,
       f"命中红线词：{hits}" if hits else "未命中违法/伤害类红线词")

    topics = [t for t in COMPLIANCE_TOPICS if t in body]
    if topics:
        ok_src = []
        for s in sources:
            g = str(s.get("grade") or "").upper()
            url = str(s.get("url") or "")
            if g in ("A", "B") and any(h in url for h in OFFICIAL_HOSTS):
                ok_src.append(s.get("file"))
        ck("R03_official_source", bool(ok_src),
           f"正文涉及 {topics}，但没有官方/平台规则来源" if not ok_src
           else f"合规议题挂了 {len(ok_src)} 条官方/平台来源")
    else:
        ck("R03_official_source", True, "正文未引用法规/平台规则，无需官方源")

    # 隐私与未成年人：出现用户画像时不得出现可识别个人信息
    pii = re.findall(r"\b1[3-9]\d{9}\b|\b\d{17}[\dXx]\b", body)
    ck("R03_pii", not pii, f"疑似手机号/身份证：{len(pii)} 处" if pii else "未发现可识别个人信息")

    return {"schema": SCHEMA, "role": "r03", "ok": not failed,
            "topics": topics, "checks": checks, "failed": failed}
