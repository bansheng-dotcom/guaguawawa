# -*- coding: utf-8 -*-
"""L08 共享局部差量内核（DiffPatchCore）。

收敛来源：15 个角色的 `engines/diff_patch_engine.py`（合计约 2674 行、最高
相似度 0.926）。公共语义全部收在这里：

* RFC 6901 JSON Pointer：`~0` / `~1` 转义、指针切分、数组下标与 `-` 末尾追加；
* RFC 6902 差量生成：递归 diff、浅层 diff、排序键 diff、数组按下标/末尾增删；
* 补丁应用：嵌套字典 / 单层键 / 两级路径 / 完整指针四种原子热修模式；
* 回滚与治理：逆补丁、冲突检测、补丁压缩、规范化 JSON 校验和与原子落盘。

角色差异通过类属性表达（`ROLE` / `ENGINE` / `LAYER` / `STRATEGY` /
`DIFF_STYLE` / `APPLY_STYLE` / `DEEPCOPY_VALUES` / `PREV_VALUE` /
`SUPPORT_TEST` / `TOKEN_MODE` / `ERROR_CLASS` / `TEST_ERROR_CLASS` 等），
默认值与原实现一致。角色文件只保留原类名、原方法名、原构造签名与领域方法
（指标重算 / 门禁映射 / 不变量复核 / 工件落盘），不再复制整份实现。
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
from typing import Any, Dict, List, Optional, Sequence, Tuple


# --------------------------------------------------------------------------- #
# 公共工具：指针转义 / 校验和 / 落盘
# --------------------------------------------------------------------------- #
def escape_token(token: Any, coerce: bool = True) -> str:
    """按 RFC 6901 转义：先 ~ → ~0，再 / → ~1。"""
    text = str(token) if coerce else token
    return text.replace("~", "~0").replace("/", "~1")


def unescape_token(token: str) -> str:
    """按 RFC 6901 反转义：先 ~1 → /，再 ~0 → ~（顺序不可颠倒）。"""
    return token.replace("~1", "/").replace("~0", "~")


def canonical_sha256(doc: Any) -> str:
    """规范化 JSON（ensure_ascii=False, sort_keys=True）后取 SHA256。"""
    canonical = json.dumps(doc, ensure_ascii=False, sort_keys=True)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def write_json_atomic(path: str, payload: Any, indent: int = 2) -> None:
    """写 JSON 工件：自动建父目录、UTF-8、LF 结尾、末尾换行。"""
    os.makedirs(os.path.dirname(os.path.abspath(path)) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(json.dumps(payload, ensure_ascii=False, indent=indent) + "\n")


# --------------------------------------------------------------------------- #
# r05 族指针工具（完整六算子 + 严格下标）
# --------------------------------------------------------------------------- #
def split_pointer_r05(path: Any, error_cls: type = ValueError) -> List[str]:
    if not isinstance(path, str):
        raise error_cls(f"path 必须是字符串，收到 {type(path).__name__}")
    if path == "":
        return []
    if not path.startswith("/"):
        raise error_cls(f"非法 JSON Pointer（必须以 '/' 开头）：{path!r}")
    return [unescape_token(token) for token in path.split("/")[1:]]


def list_index_r05(token: str, length: int, allow_end: bool = False,
                   error_cls: type = ValueError) -> int:
    if token != "-" and not token.lstrip("-").isdigit():
        raise error_cls(f"非法数组下标：{token!r}")
    if token == "-":
        if not allow_end:
            raise error_cls("'-' 仅允许用于 add 的末尾追加")
        return length
    index = int(token)
    upper = length if allow_end else length - 1
    if index < 0 or index > upper:
        raise error_cls(f"数组下标越界：{index}（长度 {length}）")
    return index


def resolve_r05(doc: Any, tokens: Sequence[str], error_cls: type = ValueError) -> Any:
    current = doc
    walked: List[str] = []
    for token in tokens:
        if isinstance(current, dict):
            if token not in current:
                raise error_cls(
                    f"路径不存在：/{'/'.join(escape_token(t, coerce=False) for t in walked + [token])}")
            current = current[token]
        elif isinstance(current, list):
            current = current[list_index_r05(token, len(current), False, error_cls)]
        else:
            raise error_cls(f"路径穿越到标量节点：/{'/'.join(walked)}")
        walked.append(token)
    return current


def add_r05(doc: Any, tokens: Sequence[str], value: Any,
            error_cls: type = ValueError) -> Any:
    if not tokens:
        return value
    parent = resolve_r05(doc, tokens[:-1], error_cls)
    last = tokens[-1]
    if isinstance(parent, dict):
        parent[last] = value
        return doc
    if isinstance(parent, list):
        if last == "-":
            parent.append(value)
        else:
            parent.insert(list_index_r05(last, len(parent), True, error_cls), value)
        return doc
    raise error_cls("add 的父节点既不是对象也不是数组")


def remove_r05(doc: Any, tokens: Sequence[str],
               error_cls: type = ValueError) -> Tuple[Any, Any]:
    if not tokens:
        raise error_cls("不允许 remove 文档根节点")
    parent = resolve_r05(doc, tokens[:-1], error_cls)
    last = tokens[-1]
    if isinstance(parent, dict):
        if last not in parent:
            raise error_cls(f"remove 目标不存在：{last!r}")
        return doc, parent.pop(last)
    if isinstance(parent, list):
        index = list_index_r05(last, len(parent), False, error_cls)
        return doc, parent.pop(index)
    raise error_cls("remove 的父节点既不是对象也不是数组")


def replace_r05(doc: Any, tokens: Sequence[str], value: Any,
                error_cls: type = ValueError) -> Any:
    if not tokens:
        return value
    parent = resolve_r05(doc, tokens[:-1], error_cls)
    last = tokens[-1]
    if isinstance(parent, dict):
        if last not in parent:
            raise error_cls(f"replace 目标不存在：{last!r}")
        parent[last] = value
        return doc
    if isinstance(parent, list):
        parent[list_index_r05(last, len(parent), False, error_cls)] = value
        return doc
    raise error_cls("replace 的父节点既不是对象也不是数组")


# --------------------------------------------------------------------------- #
# r06 族指针工具（宽松下标）
# --------------------------------------------------------------------------- #
def parse_pointer_r06(pointer: Any, error_cls: type = ValueError) -> List[str]:
    if pointer in ("", None):
        return []
    if not pointer.startswith("/"):
        raise error_cls(f"Invalid JSON Pointer: {pointer}")
    return [unescape_token(t) for t in pointer.split("/")[1:]]


def build_pointer_r06(tokens: Sequence[str]) -> str:
    return "".join(f"/{escape_token(t)}" for t in tokens)


def get_r06(root: Any, tokens: Sequence[str], error_cls: type = ValueError) -> Any:
    node = root
    for token in tokens:
        if isinstance(node, list):
            if token == "-":
                raise error_cls("'-' is only valid in add operation")
            node = node[int(token)]
        elif isinstance(node, dict):
            node = node[token]
        else:
            raise error_cls(f"Cannot traverse token '{token}'")
    return node


def add_r06(root: Any, tokens: Sequence[str], value: Any,
            error_cls: type = ValueError) -> Any:
    if not tokens:
        return copy.deepcopy(value)
    parent = get_r06(root, tokens[:-1], error_cls)
    last = tokens[-1]
    if isinstance(parent, list):
        if last == "-":
            parent.append(copy.deepcopy(value))
        else:
            idx = int(last)
            if idx > len(parent):
                raise error_cls(f"Array index out of range: {idx}")
            parent.insert(idx, copy.deepcopy(value))
    elif isinstance(parent, dict):
        parent[last] = copy.deepcopy(value)
    else:
        raise error_cls("add target parent is not container")
    return root


def remove_r06(root: Any, tokens: Sequence[str], error_cls: type = ValueError) -> Any:
    if not tokens:
        raise error_cls("Cannot remove root")
    parent = get_r06(root, tokens[:-1], error_cls)
    last = tokens[-1]
    if isinstance(parent, list):
        del parent[int(last)]
    elif isinstance(parent, dict):
        if last not in parent:
            raise error_cls(f"Path not found: {build_pointer_r06(tokens)}")
        del parent[last]
    else:
        raise error_cls("remove target parent is not container")
    return root


def apply_op_r06(root: Any, patch: Dict[str, Any], error_cls: type = ValueError,
                 test_error_cls: type = None) -> Any:
    op = patch.get("op")
    tokens = parse_pointer_r06(patch.get("path", ""), error_cls)
    if op == "add":
        return add_r06(root, tokens, patch.get("value"), error_cls)
    if op == "remove":
        return remove_r06(root, tokens, error_cls)
    if op == "replace":
        get_r06(root, tokens, error_cls)
        if not tokens:
            return copy.deepcopy(patch.get("value"))
        return add_r06(root, tokens, patch.get("value"), error_cls)
    if op == "move":
        src = parse_pointer_r06(patch["from"], error_cls)
        value = copy.deepcopy(get_r06(root, src, error_cls))
        root = remove_r06(root, src, error_cls)
        return add_r06(root, tokens, value, error_cls)
    if op == "copy":
        src = parse_pointer_r06(patch["from"], error_cls)
        value = get_r06(root, src, error_cls)
        return add_r06(root, tokens, value, error_cls)
    if op == "test":
        actual = get_r06(root, tokens, error_cls)
        if actual != patch.get("value"):
            raise test_error_cls(
                f"test op failed at {patch.get('path')}: "
                f"{actual!r} != {patch.get('value')!r}")
        return root
    raise error_cls(f"Unsupported op: {op}")


# --------------------------------------------------------------------------- #
# r18 族指针工具（KeyError / IndexError 语义）
# --------------------------------------------------------------------------- #
def tokens_r18(pointer: str) -> List[str]:
    if pointer in ("", "/"):
        return []
    if not pointer.startswith("/"):
        raise ValueError(f"非法 JSON Pointer：{pointer!r}（必须以 / 开头）")
    return [unescape_token(t) for t in pointer.split("/")[1:]]


def resolve_r18(doc: Any, pointer: str) -> Tuple[Any, str]:
    tokens = tokens_r18(pointer)
    if not tokens:
        return None, ""
    node = doc
    for tok in tokens[:-1]:
        if isinstance(node, dict):
            if tok not in node:
                raise KeyError(f"路径不存在：{pointer}")
            node = node[tok]
        elif isinstance(node, list):
            node = node[index_r18(tok, node, pointer)]
        else:
            raise KeyError(f"路径不可达：{pointer}")
    return node, tokens[-1]


def index_r18(token: str, seq: List[Any], pointer: str) -> int:
    if token == "-":
        return len(seq)
    try:
        idx = int(token)
    except ValueError as exc:
        raise ValueError(f"数组下标非法：{pointer}") from exc
    if idx < 0 or idx > len(seq):
        raise IndexError(f"数组下标越界：{pointer}（len={len(seq)}）")
    return idx


def get_r18(doc: Any, pointer: str) -> Any:
    if not tokens_r18(pointer):
        return doc
    node, last = resolve_r18(doc, pointer)
    if isinstance(node, dict):
        if last not in node:
            raise KeyError(f"路径不存在：{pointer}")
        return node[last]
    return node[index_r18(last, node, pointer)]


def add_r18(doc: Any, pointer: str, value: Any) -> Any:
    tokens = tokens_r18(pointer)
    if not tokens:
        return value
    node, last = resolve_r18(doc, pointer)
    if isinstance(node, dict):
        node[last] = value
    elif isinstance(node, list):
        if last == "-":
            node.append(value)
        else:
            node.insert(index_r18(last, node, pointer), value)
    else:
        raise TypeError(f"无法在标量上 add：{pointer}")
    return doc


def replace_r18(doc: Any, pointer: str, value: Any) -> Any:
    tokens = tokens_r18(pointer)
    if not tokens:
        return value
    node, last = resolve_r18(doc, pointer)
    if isinstance(node, dict):
        node[last] = value
    else:
        node[index_r18(last, node, pointer)] = value
    return doc


def remove_r18(doc: Any, pointer: str) -> Any:
    tokens = tokens_r18(pointer)
    if not tokens:
        raise ValueError("不能删除根节点")
    node, last = resolve_r18(doc, pointer)
    if isinstance(node, dict):
        del node[last]
    else:
        node.pop(index_r18(last, node, pointer))
    return doc


# --------------------------------------------------------------------------- #
# r19 族指针工具
# --------------------------------------------------------------------------- #
def split_pointer_r19(pointer: str, error_cls: type = ValueError) -> List[str]:
    if pointer in ("", "/"):
        return []
    if not pointer.startswith("/"):
        raise error_cls(f"非法 JSON Pointer: {pointer!r}")
    return [unescape_token(t) for t in pointer[1:].split("/")]


def list_index_r19(token: str, length: int, allow_end: bool = False,
                   error_cls: type = ValueError) -> int:
    if token == "-":
        if allow_end:
            return length
        raise error_cls("'-' 仅用于 add 末尾追加")
    try:
        idx = int(token)
    except ValueError as exc:
        raise error_cls(f"列表索引非法: {token!r}") from exc
    if idx < 0 or idx > (length if allow_end else length - 1):
        raise error_cls(f"列表索引越界: {idx} (len={length})")
    return idx


def resolve_r19(doc: Any, pointer: str, error_cls: type = ValueError) -> Any:
    cur = doc
    for token in split_pointer_r19(pointer, error_cls):
        if isinstance(cur, list):
            cur = cur[list_index_r19(token, len(cur), False, error_cls)]
        elif isinstance(cur, dict):
            if token not in cur:
                raise error_cls(f"路径不存在: {pointer!r}（缺 {token!r}）")
            cur = cur[token]
        else:
            raise error_cls(f"路径不可达: {pointer!r}")
    return cur


def set_r19(doc: Any, pointer: str, value: Any, error_cls: type = ValueError) -> None:
    tokens = split_pointer_r19(pointer, error_cls)
    if not tokens:
        raise error_cls("不支持根替换")
    parent = (resolve_r19(doc, "/" + "/".join(escape_token(t) for t in tokens[:-1]), error_cls)
              if len(tokens) > 1 else doc)
    last = tokens[-1]
    if isinstance(parent, list):
        parent[list_index_r19(last, len(parent), False, error_cls)] = value
    elif isinstance(parent, dict):
        parent[last] = value
    else:
        raise error_cls(f"父路径不可写: {pointer!r}")


def add_r19(doc: Any, pointer: str, value: Any, error_cls: type = ValueError) -> None:
    tokens = split_pointer_r19(pointer, error_cls)
    if not tokens:
        raise error_cls("不支持根新增")
    parent = (resolve_r19(doc, "/" + "/".join(escape_token(t) for t in tokens[:-1]), error_cls)
              if len(tokens) > 1 else doc)
    last = tokens[-1]
    if isinstance(parent, list):
        if last == "-":
            parent.append(value)
        else:
            parent.insert(list_index_r19(last, len(parent), True, error_cls), value)
    elif isinstance(parent, dict):
        parent[last] = value
    else:
        raise error_cls(f"父路径不可写: {pointer!r}")


def remove_r19(doc: Any, pointer: str, error_cls: type = ValueError) -> None:
    tokens = split_pointer_r19(pointer, error_cls)
    if not tokens:
        raise error_cls("不支持根删除")
    parent = (resolve_r19(doc, "/" + "/".join(escape_token(t) for t in tokens[:-1]), error_cls)
              if len(tokens) > 1 else doc)
    last = tokens[-1]
    if isinstance(parent, list):
        del parent[list_index_r19(last, len(parent), False, error_cls)]
    elif isinstance(parent, dict):
        if last not in parent:
            raise error_cls(f"删除不存在的键: {pointer!r}")
        del parent[last]
    else:
        raise error_cls(f"父路径不可写: {pointer!r}")


# --------------------------------------------------------------------------- #
# r20 族指针工具
# --------------------------------------------------------------------------- #
def pointer_r20(path: str, error_cls: type = ValueError) -> List[str]:
    if not path:
        return []
    if not path.startswith("/"):
        raise error_cls(f"JSON Pointer 必须以 / 开头: {path}")
    return [unescape_token(t) for t in path.split("/")[1:]]


# --------------------------------------------------------------------------- #
# 差量生成：各族策略
# --------------------------------------------------------------------------- #
def diff_r07(original: Any, modified: Any, pointer: str = "") -> List[Dict[str, Any]]:
    """PRD：类型不符整树替换；对象按键；数组按下标 + 末尾 "-" 追加。"""
    if type(original) is not type(modified):
        return [{"op": "replace", "path": pointer or "", "value": modified}]
    if isinstance(original, dict):
        ops: List[Dict[str, Any]] = []
        for key in original:
            child = f"{pointer}/{escape_token(key)}"
            if key not in modified:
                ops.append({"op": "remove", "path": child})
            else:
                ops.extend(diff_r07(original[key], modified[key], child))
        for key in modified:
            if key not in original:
                ops.append({"op": "add", "path": f"{pointer}/{escape_token(key)}",
                            "value": modified[key]})
        return ops
    if isinstance(original, list):
        ops = []
        for idx in range(min(len(original), len(modified))):
            ops.extend(diff_r07(original[idx], modified[idx], f"{pointer}/{idx}"))
        for idx in range(len(original), len(modified)):
            ops.append({"op": "add", "path": f"{pointer}/-", "value": modified[idx]})
        for idx in range(len(original) - 1, len(modified) - 1, -1):
            ops.append({"op": "remove", "path": f"{pointer}/{idx}"})
        return ops
    if original != modified:
        return [{"op": "replace", "path": pointer or "", "value": modified}]
    return []


def diff_r19(old: Any, new: Any, path: str = "") -> List[Dict[str, Any]]:
    """评估：对象先 remove 后 add、数组按下标 add、标量 replace（根用 "/"）。"""
    if isinstance(old, dict) and isinstance(new, dict):
        ops: List[Dict[str, Any]] = []
        for k in old:
            if k not in new:
                ops.append({"op": "remove", "path": f"{path}/{escape_token(k)}"})
            else:
                ops.extend(diff_r19(old[k], new[k], f"{path}/{escape_token(k)}"))
        for k in new:
            if k not in old:
                ops.append({"op": "add", "path": f"{path}/{escape_token(k)}",
                            "value": copy.deepcopy(new[k])})
        return ops
    if isinstance(old, list) and isinstance(new, list):
        ops = []
        common = min(len(old), len(new))
        for i in range(common):
            ops.extend(diff_r19(old[i], new[i], f"{path}/{i}"))
        for i in range(common, len(new)):
            ops.append({"op": "add", "path": f"{path}/{i}", "value": copy.deepcopy(new[i])})
        for i in range(len(old) - 1, common - 1, -1):
            ops.append({"op": "remove", "path": f"{path}/{i}"})
        return ops
    if old != new:
        return [{"op": "replace", "path": path or "/", "value": copy.deepcopy(new)}]
    return []


class DiffPatchCore:
    """参数化局部差量内核：指针工具 / diff / apply / 回滚 / 冲突 / 落盘。"""

    # ------------------------------------------------------------------ #
    # 角色参数（子类覆盖；等价于旧文件里的模块级常量与策略）
    # ------------------------------------------------------------------ #
    ROLE: str = "shared"
    ENGINE: str = "DiffPatchCore"
    LAYER: str = "L08"
    VERSION: str = "1.0.0"
    STRATEGY: str = "rfc6902"

    # diff 生成策略
    DIFF_STYLE: str = "sorted_union"
    DEEPCOPY_VALUES: bool = True
    PREV_VALUE: bool = False

    # 补丁应用策略
    APPLY_STYLE: str = "nested"
    SUPPORT_TEST: bool = False
    TOKEN_MODE: str = "drop_empty"

    # 异常类型（角色侧定义，内核只负责抛出）
    ERROR_CLASS: type = ValueError
    TEST_ERROR_CLASS: Optional[type] = None

    # ------------------------------------------------------------------ #
    # 校验和 / 落盘
    # ------------------------------------------------------------------ #
    @staticmethod
    def canonical_sha256(doc: Any) -> str:
        return canonical_sha256(doc)

    @staticmethod
    def write_json_atomic(path: str, payload: Any, indent: int = 2) -> None:
        write_json_atomic(path, payload, indent)

    # ------------------------------------------------------------------ #
    # diff 生成
    # ------------------------------------------------------------------ #
    def _diff_sorted_union(self, original: Dict[str, Any], target: Dict[str, Any],
                           prefix: str = "") -> List[Dict[str, Any]]:
        """按键排序取并集：仅两侧同为 dict 时递归。"""
        patch: List[Dict[str, Any]] = []
        all_keys = set(original.keys()).union(set(target.keys()))
        for k in sorted(all_keys):
            path = f"{prefix}/{k}"
            if k not in original:
                patch.append({"op": "add", "path": path, "value": target[k]})
            elif k not in target:
                patch.append({"op": "remove", "path": path})
            else:
                orig_v = original[k]
                targ_v = target[k]
                if isinstance(orig_v, dict) and isinstance(targ_v, dict):
                    patch.extend(self._diff_sorted_union(orig_v, targ_v, prefix=path))
                elif orig_v != targ_v:
                    patch.append({"op": "replace", "path": path, "value": targ_v})
        return patch

    def _diff_shallow(self, old_doc: Dict[str, Any], new_doc: Dict[str, Any],
                      prev_value: Optional[bool] = None) -> List[Dict[str, Any]]:
        """浅层（单层键）diff：先 add/replace，再 remove。"""
        with_prev = self.PREV_VALUE if prev_value is None else prev_value
        patches: List[Dict[str, Any]] = []
        for k, v in new_doc.items():
            if k not in old_doc:
                patches.append({"op": "add", "path": f"/{k}", "value": v})
            elif old_doc[k] != v:
                item = {"op": "replace", "path": f"/{k}", "value": v}
                if with_prev:
                    item["prev_value"] = old_doc[k]
                patches.append(item)
        for k in old_doc:
            if k not in new_doc:
                patches.append({"op": "remove", "path": f"/{k}"})
        return patches

    def _diff_src_then_dst(self, old_obj: Dict[str, Any], new_obj: Dict[str, Any],
                           path: str = "",
                           deepcopy_values: Optional[bool] = None) -> List[Dict[str, Any]]:
        """先遍历旧对象（remove/replace/递归），再补新增；可递归同名 dict。"""
        deep = self.DEEPCOPY_VALUES if deepcopy_values is None else deepcopy_values
        patch: List[Dict[str, Any]] = []
        for k, old_val in old_obj.items():
            current_path = f"{path}/{k}"
            if k not in new_obj:
                patch.append({"op": "remove", "path": current_path})
            else:
                new_val = new_obj[k]
                if isinstance(old_val, dict) and isinstance(new_val, dict):
                    patch.extend(self._diff_src_then_dst(old_val, new_val, current_path, deep))
                elif old_val != new_val:
                    patch.append({"op": "replace", "path": current_path,
                                  "value": copy.deepcopy(new_val) if deep else new_val})
        for k, new_val in new_obj.items():
            current_path = f"{path}/{k}"
            if k not in old_obj:
                patch.append({"op": "add", "path": current_path,
                              "value": copy.deepcopy(new_val) if deep else new_val})
        return patch

    def _diff_r05(self, source: Any, target: Any, path: str,
                  ops: List[Dict[str, Any]]) -> None:
        """研究：remove → add → 递归；数组末尾用 "-" 追加。"""
        if isinstance(source, dict) and isinstance(target, dict):
            for key in source:
                if key not in target:
                    ops.append({"op": "remove",
                                "path": f"{path}/{escape_token(key)}"})
            for key in target:
                if key not in source:
                    ops.append({"op": "add",
                                "path": f"{path}/{escape_token(key)}",
                                "value": copy.deepcopy(target[key])})
            for key in source:
                if key in target:
                    self._diff_r05(source[key], target[key],
                                   f"{path}/{escape_token(key)}", ops)
            return
        if isinstance(source, list) and isinstance(target, list):
            common = min(len(source), len(target))
            for index in range(common):
                self._diff_r05(source[index], target[index], f"{path}/{index}", ops)
            if len(target) > len(source):
                for index in range(len(source), len(target)):
                    ops.append({"op": "add", "path": f"{path}/-",
                                "value": copy.deepcopy(target[index])})
            elif len(source) > len(target):
                for index in range(len(source) - 1, len(target) - 1, -1):
                    ops.append({"op": "remove", "path": f"{path}/{index}"})
            return
        if type(source) is not type(target) or source != target:
            ops.append({"op": "replace", "path": path,
                        "value": copy.deepcopy(target)})

    def _diff_r06(self, old_state: Any, new_state: Any,
                  path: str = "") -> List[Dict[str, Any]]:
        """分析：先按新键 add/递归，再按旧键 remove；数组末尾 "-" 追加。"""
        patches: List[Dict[str, Any]] = []
        if isinstance(old_state, dict) and isinstance(new_state, dict):
            for key, new_val in new_state.items():
                child_path = f"{path}/{escape_token(key)}"
                if key not in old_state:
                    patches.append({"op": "add", "path": child_path,
                                    "value": copy.deepcopy(new_val)})
                else:
                    patches.extend(self._diff_r06(old_state[key], new_val, child_path))
            for key in old_state:
                if key not in new_state:
                    patches.append({"op": "remove", "path": f"{path}/{escape_token(key)}"})
            return patches
        if isinstance(old_state, list) and isinstance(new_state, list):
            for i in range(min(len(old_state), len(new_state))):
                patches.extend(self._diff_r06(old_state[i], new_state[i], f"{path}/{i}"))
            for i in range(len(old_state) - 1, len(new_state) - 1, -1):
                patches.append({"op": "remove", "path": f"{path}/{i}"})
            for item in new_state[len(old_state):]:
                patches.append({"op": "add", "path": f"{path}/-",
                                "value": copy.deepcopy(item)})
            return patches
        if old_state != new_state:
            patches.append({"op": "replace", "path": path,
                            "value": copy.deepcopy(new_state)})
        return patches

    def _diff_r07(self, original: Any, modified: Any,
                  pointer: str = "") -> List[Dict[str, Any]]:
        return diff_r07(original, modified, pointer)

    def _diff_r18(self, old: Any, new: Any,
                  pointer: str = "") -> List[Dict[str, Any]]:
        """数据工程：对象先 remove 再 add/递归；数组按下标增删。"""
        ops: List[Dict[str, Any]] = []
        if isinstance(old, dict) and isinstance(new, dict):
            for key in old:
                if key not in new:
                    ops.append({"op": "remove", "path": f"{pointer}/{escape_token(key)}"})
            for key in new:
                child = f"{pointer}/{escape_token(key)}"
                if key not in old:
                    ops.append({"op": "add", "path": child, "value": new[key]})
                else:
                    ops.extend(self._diff_r18(old[key], new[key], child))
            return ops
        if isinstance(old, list) and isinstance(new, list):
            common = min(len(old), len(new))
            for i in range(common):
                ops.extend(self._diff_r18(old[i], new[i], f"{pointer}/{i}"))
            for i in range(common, len(new)):
                ops.append({"op": "add", "path": f"{pointer}/{i}", "value": new[i]})
            for i in range(len(old) - 1, len(new) - 1, -1):
                ops.append({"op": "remove", "path": f"{pointer}/{i}"})
            return ops
        if old != new:
            ops.append({"op": "replace",
                        "path": pointer or "", "value": new})
        return ops

    def _diff_r19(self, old: Any, new: Any, path: str = "") -> List[Dict[str, Any]]:
        return diff_r19(old, new, path)

    def _diff_r20(self, old: Any, new: Any, path: str = "") -> List[Dict[str, Any]]:
        """SRE：数值型 int/float 视为同型；根标量路径用 "/"。"""
        ops: List[Dict[str, Any]] = []
        if type(old) is not type(new) and not (isinstance(old, (int, float))
                                               and isinstance(new, (int, float))):
            ops.append({"op": "replace", "path": path or "/", "value": new})
            return ops
        if isinstance(old, dict) and isinstance(new, dict):
            for k in old:
                if k not in new:
                    ops.append({"op": "remove", "path": f"{path}/{escape_token(k)}"})
            for k in new:
                sub = f"{path}/{escape_token(k)}"
                if k not in old:
                    ops.append({"op": "add", "path": sub, "value": new[k]})
                else:
                    ops.extend(self._diff_r20(old[k], new[k], sub))
            return ops
        if isinstance(old, list) and isinstance(new, list):
            for i in range(min(len(old), len(new))):
                ops.extend(self._diff_r20(old[i], new[i], f"{path}/{i}"))
            if len(new) > len(old):
                for i in range(len(old), len(new)):
                    ops.append({"op": "add", "path": f"{path}/{i}", "value": new[i]})
            elif len(old) > len(new):
                for i in range(len(old) - 1, len(new) - 1, -1):
                    ops.append({"op": "remove", "path": f"{path}/{i}"})
            return ops
        if old != new:
            ops.append({"op": "replace", "path": path or "/", "value": new})
        return ops

    # ------------------------------------------------------------------ #
    # 补丁应用：嵌套 / 单层 / 两级 / 指针
    # ------------------------------------------------------------------ #
    def _apply_nested(self, doc: Any, patch_ops: Sequence[Dict[str, Any]],
                      deepcopy_values: Optional[bool] = None,
                      support_test: Optional[bool] = None,
                      token_mode: Optional[str] = None,
                      test_message: Optional[str] = None) -> Any:
        """按 "/" 切路径、自动补中间 dict 的嵌套热修。"""
        deep = self.DEEPCOPY_VALUES if deepcopy_values is None else deepcopy_values
        test_on = self.SUPPORT_TEST if support_test is None else support_test
        mode = self.TOKEN_MODE if token_mode is None else token_mode
        message = test_message or ("RFC 6902 Test Op Failed at {path}: {actual} != {expected}")
        new_doc = copy.deepcopy(doc)
        for op in patch_ops:
            action = op.get("op")
            path = op.get("path", "")
            if mode == "drop_empty":
                tokens = [p for p in path.split("/") if p]
            else:
                trimmed = path.strip("/")
                tokens = trimmed.split("/") if trimmed else []
            if not tokens:
                continue
            curr = new_doc
            for t in tokens[:-1]:
                if t not in curr or not isinstance(curr[t], dict):
                    curr[t] = {}
                curr = curr[t]
            last = tokens[-1]
            if action == "add" or action == "replace":
                value = op.get("value")
                curr[last] = copy.deepcopy(value) if deep else value
            elif action == "remove":
                if last in curr:
                    del curr[last]
            elif action == "test" and test_on:
                actual = curr.get(last)
                if actual != op.get("value"):
                    raise AssertionError(message.format(
                        path=op.get("path"), actual=actual, expected=op.get("value")))
        return new_doc

    def _apply_flat(self, target: Any, patches: Sequence[Dict[str, Any]],
                    direct_key: bool = False) -> Any:
        """单层键热修（路径内部 "/" 不作分级）。"""
        res = copy.deepcopy(target)
        for p in patches:
            if direct_key:
                op = p["op"]
                path = p["path"].lstrip("/")
                if op in ("add", "replace"):
                    res[path] = p["value"]
                elif op == "remove" and path in res:
                    del res[path]
            else:
                op = p.get("op")
                path = p.get("path", "").lstrip("/")
                if op in ("add", "replace"):
                    res[path] = p.get("value")
                elif op == "remove" and path in res:
                    del res[path]
        return res

    def _apply_depth2(self, target: Any, patches: Sequence[Dict[str, Any]]) -> Any:
        """支持浅层与单级嵌套路径（如 /budget/daily）。"""
        res = copy.deepcopy(target)
        for p in patches:
            op = p.get("op")
            path = p.get("path", "").lstrip("/")
            if not path:
                continue
            parts = path.split("/")
            if len(parts) == 1:
                key = parts[0]
                if op in ("add", "replace"):
                    res[key] = p.get("value")
                elif op == "remove" and key in res:
                    del res[key]
            elif len(parts) == 2:
                parent, child = parts[0], parts[1]
                if op in ("add", "replace"):
                    if parent not in res or not isinstance(res[parent], dict):
                        res[parent] = {}
                    res[parent][child] = p.get("value")
                elif (op == "remove" and parent in res
                      and isinstance(res[parent], dict) and child in res[parent]):
                    del res[parent][child]
        return res

    def _apply_r05(self, doc: Any, ops: Sequence[Dict[str, Any]]) -> Any:
        error_cls = self.ERROR_CLASS
        if not isinstance(ops, (list, tuple)):
            raise error_cls(f"补丁必须是算子数组，收到 {type(ops).__name__}")
        working = copy.deepcopy(doc)
        for index, op in enumerate(ops):
            try:
                working = self._r05_apply_op(working, op)
            except self.TEST_ERROR_CLASS:
                raise
            except error_cls as exc:
                raise error_cls(f"第 {index} 个算子失败（{op!r}）：{exc}") from exc
        return working

    def _r05_apply_op(self, doc: Any, op: Any) -> Any:
        error_cls = self.ERROR_CLASS
        if not isinstance(op, dict):
            raise error_cls(f"算子必须是对象，收到 {type(op).__name__}")
        action = op.get("op")
        if not isinstance(action, str) or action not in (
                "add", "remove", "replace", "move", "copy", "test"):
            raise error_cls(f"未知算子：{action!r}")
        if "path" not in op:
            raise error_cls(f"算子 {action} 缺少 path")
        tokens = split_pointer_r05(op["path"], error_cls)
        if action == "add":
            return add_r05(doc, tokens, copy.deepcopy(op.get("value")), error_cls)
        if action == "remove":
            doc, _ = remove_r05(doc, tokens, error_cls)
            return doc
        if action == "replace":
            return replace_r05(doc, tokens, copy.deepcopy(op.get("value")), error_cls)
        if action in ("move", "copy"):
            if "from" not in op:
                raise error_cls(f"算子 {action} 缺少 from")
            from_tokens = split_pointer_r05(op["from"], error_cls)
            source = copy.deepcopy(resolve_r05(doc, from_tokens, error_cls))
            if action == "move":
                if list(tokens) == list(from_tokens):
                    return doc
                if len(tokens) > len(from_tokens) and \
                        list(tokens[:len(from_tokens)]) == list(from_tokens):
                    raise error_cls("move 的目标不得位于源路径内部")
                doc, _ = remove_r05(doc, from_tokens, error_cls)
            return add_r05(doc, tokens, source, error_cls)
        current = resolve_r05(doc, tokens, error_cls)
        expected = op.get("value")
        if current != expected:
            raise self.TEST_ERROR_CLASS(
                f"test 失败：path={op.get('path')!r} expected={expected!r} "
                f"actual={current!r}")
        return doc

    def _apply_r06(self, target: Any, patches: Sequence[Dict[str, Any]]) -> Any:
        res = copy.deepcopy(target)
        for patch in patches:
            res = apply_op_r06(res, patch, self.ERROR_CLASS, self.TEST_ERROR_CLASS)
        return res

    def _apply_r18(self, document: Any, patch: Any) -> Any:
        if not isinstance(patch, list):
            raise ValueError("patch 必须是操作数组")
        doc = copy.deepcopy(document)
        for i, op in enumerate(patch):
            if not isinstance(op, dict) or "op" not in op:
                raise ValueError(f"第 {i} 个操作缺少 op")
            kind = op["op"]
            path = op.get("path", "")
            if kind == "test":
                node, last = resolve_r18(doc, path)
                actual = doc if not tokens_r18(path) else (
                    node[last] if isinstance(node, dict)
                    else node[index_r18(last, node, path)])
                if actual != op.get("value"):
                    raise ValueError(
                        f"test 失败：{path} 实际 {actual!r} != {op.get('value')!r}")
            elif kind == "add":
                doc = add_r18(doc, path, copy.deepcopy(op.get("value")))
            elif kind == "replace":
                get_r18(doc, path)
                doc = replace_r18(doc, path, copy.deepcopy(op.get("value")))
            elif kind == "remove":
                get_r18(doc, path)
                doc = remove_r18(doc, path)
            elif kind == "copy":
                value = copy.deepcopy(get_r18(doc, op.get("from", "")))
                doc = add_r18(doc, path, value)
            elif kind == "move":
                value = copy.deepcopy(get_r18(doc, op.get("from", "")))
                doc = remove_r18(doc, op.get("from", ""))
                doc = add_r18(doc, path, value)
            else:
                raise ValueError(f"不支持的 op：{kind}")
        return doc

    def _apply_r19(self, base: Any, patches: Optional[Sequence[Dict[str, Any]]]) -> Any:
        error_cls = self.ERROR_CLASS
        doc = copy.deepcopy(base)
        for p in patches or []:
            op = str(p.get("op", "")).lower()
            path = p.get("path", "")
            if op == "test":
                cur = resolve_r19(doc, path, error_cls)
                if cur != p.get("value"):
                    raise error_cls(
                        f"test 失败: {path} 期望 {p.get('value')!r} 实际 {cur!r}")
            elif op == "add":
                add_r19(doc, path, copy.deepcopy(p.get("value")), error_cls)
            elif op == "remove":
                remove_r19(doc, path, error_cls)
            elif op == "replace":
                if path in ("", "/"):
                    doc = copy.deepcopy(p.get("value"))
                else:
                    resolve_r19(doc, path, error_cls)
                    set_r19(doc, path, copy.deepcopy(p.get("value")), error_cls)
            elif op in ("move", "copy"):
                src = p.get("from", "")
                val = copy.deepcopy(resolve_r19(doc, src, error_cls))
                if op == "move":
                    remove_r19(doc, src, error_cls)
                add_r19(doc, path, val, error_cls)
            else:
                raise error_cls(f"不支持的 op: {op!r}")
        return doc

    def _apply_r20(self, doc: Any, ops: Optional[Sequence[Dict[str, Any]]]) -> Any:
        error_cls = self.ERROR_CLASS
        cur = copy.deepcopy(doc)
        for op in ops or []:
            kind = op.get("op")
            parts = pointer_r20(op.get("path", ""), error_cls)
            if not parts:
                if kind in ("replace", "add"):
                    cur = copy.deepcopy(op.get("value"))
                    continue
                if kind == "remove":
                    cur = None
                    continue
            parent = cur
            for token in parts[:-1]:
                if isinstance(parent, list):
                    try:
                        parent = parent[int(token)]
                    except (IndexError, ValueError):
                        raise error_cls(f"数组下标越界: {op.get('path')}")
                elif isinstance(parent, dict):
                    if token not in parent:
                        raise error_cls(f"路径不存在: {op.get('path')}")
                    parent = parent[token]
                else:
                    raise error_cls(f"路径父节点不可达: {op.get('path')}")
            last = parts[-1]
            if isinstance(parent, list):
                idx = len(parent) if kind == "add" and last == "-" else int(last)
                if kind == "add":
                    parent.insert(idx, copy.deepcopy(op.get("value")))
                elif kind == "replace":
                    parent[idx] = copy.deepcopy(op.get("value"))
                elif kind == "remove":
                    parent.pop(idx)
                elif kind == "test":
                    if parent[idx] != op.get("value"):
                        raise error_cls(f"test 失败: {op.get('path')}")
                else:
                    raise error_cls(f"未知 op: {kind}")
            elif isinstance(parent, dict):
                if kind == "add" or kind == "replace":
                    parent[last] = copy.deepcopy(op.get("value"))
                elif kind == "remove":
                    if last not in parent:
                        raise error_cls(f"删除不存在的键: {last}")
                    del parent[last]
                elif kind == "test":
                    if parent.get(last) != op.get("value"):
                        raise error_cls(f"test 失败: {op.get('path')}")
                else:
                    raise error_cls(f"未知 op: {kind}")
            else:
                raise error_cls(f"父节点不是容器: {op.get('path')}")
        return cur

    # ------------------------------------------------------------------ #
    # 回滚 / 冲突 / 压缩
    # ------------------------------------------------------------------ #
    def _resolved_add_path_r06(self, state: Any, tokens: List[str]) -> str:
        if tokens and tokens[-1] == "-":
            parent = get_r06(state, tokens[:-1], self.ERROR_CLASS)
            if isinstance(parent, list):
                return build_pointer_r06(tokens[:-1] + [str(len(parent))])
        return build_pointer_r06(tokens)

    def _invert_r06(self, old_state: Any,
                    patches: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
        state = copy.deepcopy(old_state)
        inverses: List[Dict[str, Any]] = []
        for patch in patches:
            op = patch.get("op")
            tokens = parse_pointer_r06(patch.get("path", ""), self.ERROR_CLASS)
            if op == "add":
                inverses.append({"op": "remove",
                                 "path": self._resolved_add_path_r06(state, tokens)})
            elif op == "remove":
                prev = copy.deepcopy(get_r06(state, tokens, self.ERROR_CLASS))
                inverses.append({"op": "add", "path": patch["path"], "value": prev})
            elif op == "replace":
                prev = copy.deepcopy(get_r06(state, tokens, self.ERROR_CLASS))
                inverses.append({"op": "replace", "path": patch["path"], "value": prev})
            elif op == "move":
                inverses.append({"op": "move", "from": patch["path"], "path": patch["from"]})
            elif op == "copy":
                inverses.append({"op": "remove",
                                 "path": self._resolved_add_path_r06(state, tokens)})
            state = apply_op_r06(state, patch, self.ERROR_CLASS, self.TEST_ERROR_CLASS)
        inverses.reverse()
        return inverses

    def _invert_r19(self, base: Any,
                    patches: Sequence[Dict[str, Any]]) -> List[Dict[str, Any]]:
        error_cls = self.ERROR_CLASS
        doc = copy.deepcopy(base)
        inverse: List[Dict[str, Any]] = []
        for p in patches or []:
            op = str(p.get("op", "")).lower()
            path = p.get("path", "")
            if op == "test":
                continue
            if op == "add":
                try:
                    old = copy.deepcopy(resolve_r19(doc, path, error_cls))
                    existed = True
                except error_cls:
                    old, existed = None, False
                inverse.append({"op": "replace" if existed else "remove",
                                "path": path, **({"value": old} if existed else {})})
                add_r19(doc, path, copy.deepcopy(p.get("value")), error_cls)
            elif op == "remove":
                old = copy.deepcopy(resolve_r19(doc, path, error_cls))
                inverse.append({"op": "add", "path": path, "value": old})
                remove_r19(doc, path, error_cls)
            elif op == "replace":
                old = (copy.deepcopy(doc) if path in ("", "/")
                       else copy.deepcopy(resolve_r19(doc, path, error_cls)))
                inverse.append({"op": "replace", "path": path, "value": old})
                if path in ("", "/"):
                    doc = copy.deepcopy(p.get("value"))
                else:
                    set_r19(doc, path, copy.deepcopy(p.get("value")), error_cls)
            elif op in ("move", "copy"):
                src = p.get("from", "")
                old = copy.deepcopy(resolve_r19(doc, src, error_cls))
                val = copy.deepcopy(old)
                if op == "move":
                    remove_r19(doc, src, error_cls)
                    inverse.append({"op": "move", "from": path, "path": src})
                else:
                    inverse.append({"op": "remove", "path": path})
                add_r19(doc, path, val, error_cls)
            else:
                raise error_cls(f"不支持的 op: {op!r}")
        return list(reversed(inverse))

    def _detect_conflicts_r19(self, base: Any,
                              patches: Optional[Sequence[Dict[str, Any]]]) -> Dict[str, Any]:
        error_cls = self.ERROR_CLASS
        doc = copy.deepcopy(base)
        conflicts: List[Dict[str, Any]] = []
        applied = 0
        for idx, p in enumerate(patches or []):
            try:
                op = str(p.get("op", "")).lower()
                path = p.get("path", "")
                if op == "test":
                    cur = resolve_r19(doc, path, error_cls)
                    if cur != p.get("value"):
                        raise error_cls(
                            f"test 失败: 期望 {p.get('value')!r} 实际 {cur!r}")
                elif op == "add":
                    add_r19(doc, path, copy.deepcopy(p.get("value")), error_cls)
                elif op == "remove":
                    remove_r19(doc, path, error_cls)
                elif op == "replace":
                    if path in ("", "/"):
                        doc = copy.deepcopy(p.get("value"))
                    else:
                        resolve_r19(doc, path, error_cls)
                        set_r19(doc, path, copy.deepcopy(p.get("value")), error_cls)
                elif op in ("move", "copy"):
                    src = p.get("from", "")
                    val = copy.deepcopy(resolve_r19(doc, src, error_cls))
                    if op == "move":
                        remove_r19(doc, src, error_cls)
                    add_r19(doc, path, val, error_cls)
                else:
                    raise error_cls(f"不支持的 op: {op!r}")
                applied += 1
            except (error_cls, KeyError, IndexError, TypeError) as exc:
                conflicts.append({"index": idx, "op": p.get("op"), "path": p.get("path"),
                                  "reason": str(exc)})
        return {"ok": not conflicts, "conflicts": conflicts,
                "conflict_count": len(conflicts), "applied": applied,
                "total": len(patches or [])}

    def _compact_r19(self, patches: Optional[Sequence[Dict[str, Any]]]) -> Dict[str, Any]:
        compacted: List[Dict[str, Any]] = []
        index_by_path: Dict[str, int] = {}
        for p in patches or []:
            op = str(p.get("op", "")).lower()
            path = p.get("path", "")
            if op == "test":
                continue
            if path in index_by_path:
                prev_idx = index_by_path[path]
                prev = compacted[prev_idx]
                if op == "replace" and prev.get("op") == "replace":
                    compacted[prev_idx] = {"op": "replace", "path": path,
                                           "value": p.get("value")}
                    continue
                if op == "remove" and prev.get("op") == "replace":
                    compacted[prev_idx] = {"op": "remove", "path": path}
                    continue
            index_by_path[path] = len(compacted)
            compacted.append(dict(p))
        before = len(patches or [])
        after = len(compacted)
        return {"ok": True, "patches": compacted, "before": before, "after": after,
                "removed": before - after,
                "reduction_ratio": round((before - after) / before, 4) if before else 0.0}


class JSONPointerCore:
    """RFC 6901 JSON Pointer 参数化实现（r07 适配器继承并使用自身 PatchError）。"""

    ERROR_CLASS: type = ValueError

    def __init__(self, pointer: str = "") -> None:
        if pointer == "":
            self.tokens: List[str] = []
            return
        if not isinstance(pointer, str) or not pointer.startswith("/"):
            raise self.ERROR_CLASS(f"非法 JSON Pointer（必须以 / 开头）：{pointer!r}")
        self.tokens = [unescape_token(t) for t in pointer.split("/")[1:]]

    def __str__(self) -> str:
        return "/" + "/".join(escape_token(t) for t in self.tokens)

    @classmethod
    def _index(cls, token: str, length: int, allow_end: bool = False) -> int:
        if token == "-":
            if allow_end:
                return length
            raise cls.ERROR_CLASS("`-` 只能用于 add 的数组末尾")
        try:
            idx = int(token)
        except ValueError as exc:
            raise cls.ERROR_CLASS(f"数组下标非法：{token!r}") from exc
        if idx < 0 or idx > (length if allow_end else length - 1):
            raise cls.ERROR_CLASS(f"数组下标越界：{idx} (长度 {length})")
        return idx

    def resolve(self, document: Any) -> Any:
        node = document
        for token in self.tokens:
            if isinstance(node, dict):
                if token not in node:
                    raise self.ERROR_CLASS(f"路径不存在：{self}（缺键 {token!r}）")
                node = node[token]
            elif isinstance(node, list):
                node = node[self._index(token, len(node))]
            else:
                raise self.ERROR_CLASS(f"路径穿透到标量：{self}（在 {token!r} 处）")
        return node

    def parent_and_token(self, document: Any) -> Tuple[Any, str]:
        if not self.tokens:
            return None, ""
        token = self.tokens[-1]
        if len(self.tokens) == 1:
            return document, token
        parent_pointer = "".join("/" + escape_token(t) for t in self.tokens[:-1])
        return type(self)(parent_pointer).resolve(document), token

    def add(self, document: Any, value: Any) -> None:
        if not self.tokens:
            raise self.ERROR_CLASS("add 不支持根路径替换，请用 replace")
        parent, token = self.parent_and_token(document)
        if isinstance(parent, dict):
            parent[token] = value
        elif isinstance(parent, list):
            if token == "-":
                parent.append(value)
            else:
                parent.insert(self._index(token, len(parent), allow_end=True), value)
        else:
            raise self.ERROR_CLASS(f"无法在标量上 add：{self}")

    def remove(self, document: Any) -> Any:
        parent, token = self.parent_and_token(document)
        if isinstance(parent, dict):
            if token not in parent:
                raise self.ERROR_CLASS(f"remove 路径不存在：{self}")
            return parent.pop(token)
        if isinstance(parent, list):
            return parent.pop(self._index(token, len(parent)))
        raise self.ERROR_CLASS(f"无法在标量上 remove：{self}")

    def replace(self, document: Any, value: Any) -> None:
        parent, token = self.parent_and_token(document)
        if isinstance(parent, dict):
            if token not in parent:
                raise self.ERROR_CLASS(f"replace 目标不存在：{self}")
            parent[token] = value
        elif isinstance(parent, list):
            parent[self._index(token, len(parent))] = value
        else:
            raise self.ERROR_CLASS(f"无法在标量上 replace：{self}")


def apply_json_pointer_ops(document: Any, operations: Optional[Sequence[Dict[str, Any]]],
                           pointer_cls: type, error_cls: type,
                           strict: bool = True,
                           test_error_cls: Optional[type] = None) -> Tuple[Any, List[Dict[str, Any]]]:
    """r07 族：按 JSONPointer 类执行六算子并返回 (文档, 执行日志)。"""
    test_error_cls = test_error_cls or error_cls
    doc = copy.deepcopy(document)
    log: List[Dict[str, Any]] = []
    for idx, op in enumerate(operations or []):
        if not isinstance(op, dict):
            raise error_cls(f"第 {idx} 个算子不是对象：{op!r}")
        name = op.get("op")
        path = op.get("path", "")
        if name not in ("add", "remove", "replace", "move", "copy", "test"):
            raise error_cls(f"第 {idx} 个算子不支持：{name!r}")
        pointer = pointer_cls(path)
        try:
            if name == "add":
                pointer.add(doc, copy.deepcopy(op.get("value")))
            elif name == "remove":
                pointer.remove(doc)
            elif name == "replace":
                pointer.replace(doc, copy.deepcopy(op.get("value")))
            elif name == "test":
                actual = pointer.resolve(doc)
                if actual != op.get("value"):
                    raise test_error_cls(
                        f"test 失败：{path} 期望 {op.get('value')!r} 实际 {actual!r}")
            elif name == "move":
                src = pointer_cls(op.get("from", ""))
                value = src.remove(doc)
                pointer.add(doc, value)
            elif name == "copy":
                src = pointer_cls(op.get("from", ""))
                pointer.add(doc, copy.deepcopy(src.resolve(doc)))
            log.append({"index": idx, "op": name, "path": str(pointer), "ok": True})
        except error_cls as exc:
            log.append({"index": idx, "op": name, "path": str(pointer),
                        "ok": False, "error": str(exc)})
            if strict:
                raise
    return doc, log
