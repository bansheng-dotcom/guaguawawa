# 模块 frontmatter + catalog 生成验收（2026-12-03）

> 目的：验证 C06 的 19 模块 frontmatter 与 `build_catalog.ps1`。

## 用例

1. `build_catalog.ps1 -Check` 退出码 0。
2. 19 个模块全部含 `module_id/title/triggers/priority/load_when/source_layer`。
3. `index/module_catalog.json` 与模块文件一一对应，`module_id` 唯一，路径全部可解析。
4. 负数用例：复制两份模块并把 `module_id` 改成重复值，`-Check` 必须报错并退出 1。

## 通过线

- 正向 `modules=19`、`one-to-one=19`；
- 负向 `FAIL duplicate module_id`、退出码 1；
- validate 第 11 节全绿。
