# -*- coding: utf-8 -*-
"""L07 伴生消费层共享内核（Asset Bundle Core）。

收敛来源：18 个角色 `engines/asset_bundle.py`（约 3145 行，最高相似度 0.942）。
公共语义：JSON 工件落盘、sha256 指纹、工件清单/manifest 生成、文件枚举、
SARIF 2.1.0 与 Vega-Lite v5 文档骨架、工件字段命名。

角色差异（ROLE / BUNDLE_DIR_NAME / MANIFEST_NAME / REQUIRED_FIELDS / HASH_ALGO 等）
全部下沉为类属性或构造参数；角色文件只保留原类名、原方法名、原构造签名与薄委托，
对外行为保持不变。

设计约定：公共方法一律以下划线开头，避免污染角色类对外暴露的 API。
"""
from __future__ import annotations

import datetime
import hashlib
import json
import os
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

DEFAULT_SARIF_SCHEMA = "https://json.schemastore.org/sarif-2.1.0.json"
DEFAULT_VEGA_SCHEMA = "https://vega.github.io/schema/vega-lite/v5.json"
DEFAULT_SARIF_VERSION = "2.1.0"


class AssetBundleCore:
    """参数化资产包内核：落盘 / 清单 / 指纹 / 枚举 / 字段命名的公共实现。"""

    # ------------------------------------------------------------------ #
    # 角色参数（子类覆盖；等价于旧文件里的模块级常量）
    # ------------------------------------------------------------------ #
    ROLE: str = "shared"
    BUNDLE_DIR_NAME: str = "bundles"
    MANIFEST_NAME: Optional[str] = None
    REQUIRED_FIELDS: Tuple[str, ...] = ()
    HASH_ALGO: str = "sha256"
    HASH_CHUNK_SIZE: int = 65536
    JSON_INDENT: int = 2
    ENCODING: str = "utf-8"
    SARIF_SCHEMA: str = DEFAULT_SARIF_SCHEMA
    VEGA_SCHEMA: str = DEFAULT_VEGA_SCHEMA
    SARIF_VERSION: str = DEFAULT_SARIF_VERSION

    # ------------------------------------------------------------------ #
    # 路径 / 目录
    # ------------------------------------------------------------------ #
    @staticmethod
    def _ensure_dir(path: str) -> str:
        if path:
            os.makedirs(path, exist_ok=True)
        return path

    @classmethod
    def _bundle_dir(cls, *parts: str) -> str:
        return cls._ensure_dir(os.path.join(*parts))

    # ------------------------------------------------------------------ #
    # 指纹
    # ------------------------------------------------------------------ #
    @classmethod
    def _sha256_bytes(cls, data: bytes) -> str:
        return hashlib.new(cls.HASH_ALGO, data).hexdigest()

    @classmethod
    def _sha256_text(cls, text: str) -> str:
        return cls._sha256_bytes(text.encode(cls.ENCODING))

    @classmethod
    def _sha256_file(cls, path: str) -> str:
        digest = hashlib.new(cls.HASH_ALGO)
        with open(path, "rb") as fh:
            for chunk in iter(lambda: fh.read(cls.HASH_CHUNK_SIZE), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @staticmethod
    def _canonical_json(value: Any, *, sort_keys: bool = True,
                        separators: Tuple[str, str] = (",", ":"),
                        ensure_ascii: bool = False) -> str:
        return json.dumps(value, ensure_ascii=ensure_ascii,
                          sort_keys=sort_keys, separators=separators)

    # ------------------------------------------------------------------ #
    # 落盘 / 工件
    # ------------------------------------------------------------------ #
    @classmethod
    def _dump_json(cls, path: str, payload: Any, *, indent: Optional[int] = None,
                   raw_newline: bool = False, ensure_dir: bool = False,
                   sort_keys: bool = False) -> Dict[str, Any]:
        """写入 JSON 工件，返回 {path, sha256, bytes}（sha256 基于写入的文本）。"""
        if ensure_dir:
            cls._ensure_dir(os.path.dirname(os.path.abspath(path)) or ".")
        indent = cls.JSON_INDENT if indent is None else indent
        text = json.dumps(payload, ensure_ascii=False, indent=indent,
                          sort_keys=sort_keys)
        if raw_newline:
            text += "\n"
        with open(path, "w", encoding=cls.ENCODING,
                  newline="" if raw_newline else None) as fh:
            fh.write(text)
        data = text.encode(cls.ENCODING)
        return {"path": path, "sha256": cls._sha256_bytes(data),
                "bytes": len(data)}

    @classmethod
    def _write_artifacts(cls, directory: str,
                         artifacts: Sequence[Tuple[str, Any]]) -> Dict[str, str]:
        """在目录内批量落盘，返回 {文件名: 路径}。"""
        cls._ensure_dir(directory)
        paths: Dict[str, str] = {}
        for filename, payload in artifacts:
            target = os.path.join(directory, filename)
            cls._dump_json(target, payload, indent=cls.JSON_INDENT)
            paths[filename] = target
        return paths

    @classmethod
    def _file_record(cls, path: str, *, name: Optional[str] = None,
                     name_key: Optional[str] = "name",
                     path_key: Optional[str] = "path",
                     extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """构造工件记录（字段命名可配置：name / path / bytes / sha256）。"""
        record: Dict[str, Any] = {}
        if name_key:
            record[name_key] = name if name is not None else os.path.basename(path)
        if path_key:
            record[path_key] = path
        record["bytes"] = os.path.getsize(path)
        record[cls.HASH_ALGO] = cls._sha256_file(path)
        if extra:
            record.update(extra)
        return record

    @staticmethod
    def _enumerate_files(directory: str, *, suffix: Optional[str] = None,
                         recursive: bool = False) -> List[str]:
        """枚举目录下的文件（默认非递归、按名排序）。"""
        if not directory or not os.path.isdir(directory):
            return []
        found: List[str] = []
        if recursive:
            for root, _dirs, names in os.walk(directory):
                for name in names:
                    if suffix is None or name.endswith(suffix):
                        found.append(os.path.join(root, name))
        else:
            for name in sorted(os.listdir(directory)):
                target = os.path.join(directory, name)
                if os.path.isfile(target) and (suffix is None or name.endswith(suffix)):
                    found.append(target)
        return sorted(found)

    @classmethod
    def _build_manifest(cls, fields: Optional[Dict[str, Any]] = None,
                        artifacts: Optional[Iterable[Dict[str, Any]]] = None,
                        tail: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """生成工件清单：fields → artifacts → tail，顺序与字段名由调用方决定。"""
        manifest: Dict[str, Any] = dict(fields or {})
        manifest["artifacts"] = list(artifacts or [])
        if tail:
            manifest.update(tail)
        return manifest

    # ------------------------------------------------------------------ #
    # 校验
    # ------------------------------------------------------------------ #
    @classmethod
    def _verify_artifacts(cls, base_dir: str,
                          artifacts: Optional[Iterable[Dict[str, Any]]]
                          ) -> Tuple[int, List[Dict[str, Any]]]:
        """逐件复核存在性/字节数/摘要，返回 (checked, mismatches)。"""
        mismatches: List[Dict[str, Any]] = []
        checked = 0
        for item in artifacts or []:
            if not isinstance(item, dict):
                continue
            checked += 1
            rel_path = str(item.get("path", ""))
            target = os.path.join(base_dir, rel_path.replace("/", os.sep))
            expected_sha = item.get("sha256")
            expected_bytes = item.get("bytes")

            if not rel_path or not os.path.exists(target):
                mismatches.append({"path": rel_path, "reason": "missing",
                                   "expected": "文件存在", "actual": "缺失"})
                continue

            actual_bytes = os.path.getsize(target)
            if expected_bytes is not None and actual_bytes != expected_bytes:
                mismatches.append({"path": rel_path, "reason": "size_mismatch",
                                   "expected": expected_bytes,
                                   "actual": actual_bytes})
            actual_sha = cls._sha256_file(target)
            if expected_sha is not None and actual_sha != expected_sha:
                mismatches.append({"path": rel_path, "reason": "sha256_mismatch",
                                   "expected": expected_sha, "actual": actual_sha})
        return checked, mismatches

    # ------------------------------------------------------------------ #
    # 文档骨架（SARIF 2.1.0 / Vega-Lite v5）
    # ------------------------------------------------------------------ #
    @classmethod
    def _sarif_document(cls, driver: Dict[str, Any],
                        results: Optional[List[Dict[str, Any]]],
                        *, schema: Optional[str] = None,
                        version: Optional[str] = None,
                        invocations: Optional[List[Dict[str, Any]]] = None,
                        artifacts: Optional[List[Dict[str, Any]]] = None,
                        properties: Optional[Dict[str, Any]] = None,
                        run_extra: Optional[Dict[str, Any]] = None,
                        extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """构造 SARIF 2.1.0 文档骨架（driver / results 由角色提供）。"""
        run: Dict[str, Any] = {"tool": {"driver": driver}}
        if invocations is not None:
            run["invocations"] = invocations
        if artifacts is not None:
            run["artifacts"] = artifacts
        run["results"] = list(results or [])
        if properties is not None:
            run["properties"] = properties
        if run_extra:
            run.update(run_extra)
        document: Dict[str, Any] = {"$schema": schema or cls.SARIF_SCHEMA,
                                    "version": version or cls.SARIF_VERSION,
                                    "runs": [run]}
        if extra:
            document.update(extra)
        return document

    @classmethod
    def _vega_document(cls, *, schema: Optional[str] = None,
                       description: Optional[str] = None,
                       data: Optional[Dict[str, Any]] = None,
                       mark: Any = None,
                       encoding: Optional[Dict[str, Any]] = None,
                       title: Any = None,
                       extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """构造 Vega-Lite v5 文档骨架（mark / encoding 由角色提供）。"""
        document: Dict[str, Any] = {"$schema": schema or cls.VEGA_SCHEMA}
        if description is not None:
            document["description"] = description
        if title is not None:
            document["title"] = title
        if data is not None:
            document["data"] = data
        if mark is not None:
            document["mark"] = mark
        if encoding is not None:
            document["encoding"] = encoding
        if extra:
            document.update(extra)
        return document

    @staticmethod
    def _now_iso() -> str:
        return datetime.datetime.now().isoformat()
