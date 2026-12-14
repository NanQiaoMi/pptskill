## 背景与目标

- 说明本次 PR 要解决的问题、所属里程碑及预期目标。

## 核心变更摘要

- 按模块列出关键改动（脚本 / 规范 / 测试 / 文档）。

## 验证与测试证据

- [ ] `python3 scripts/fetch_vendor.py --check`
- [ ] `.venv/bin/python vendor/ppt-master/scripts/attribution_guard.py`
- [ ] `.venv/bin/python skill/deck-designer/scripts/engine.py check-env`
- [ ] `.venv/bin/pytest -v`

## 风险评估与回滚方式

- 影响范围与潜在风险（如是否涉及 `schemas/`、`motion_compile.py` 或外部引擎版本）。
- 回滚方式（如直接回退本次 PR 提交）。
