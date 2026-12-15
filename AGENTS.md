# AGENTS.md — `pptskill` / `deck-designer` 仓库地图

## 1. 项目定位

`deck-designer` 是一个面向 Claude Code 的演示文稿设计师 Skill：将文档、笔记、网页或主题转化为设计感强、可编辑的原生 `.pptx`。

- **设计层（本项目维护）**：`skill/deck-designer/` — 负责访谈（`brief.json`）、叙事大纲（`outline.md` / G1）、风格预设与样稿对比（`style.json` / G2）、分镜（`storyboard.json`）、三套动态语言编译（`apple` / `material` / `claude` → `animations.json`）与浏览器动画预演（G3）、设计规则检查与无头 Chrome 截图自检（`deck_lint.py` + `snapshot.py` / G4）。
- **渲染与导出引擎（只读依赖）**：`vendor/ppt-master/`（固定版本 `hugohe3/ppt-master@v6.11.0`，commit `f2f03da8f81bea8eec6ab680809fcf106cb20041`）— 通过 `scripts/fetch_vendor.py` 拉取与校验，负责文档解析、SVG 技术质检、写入原生 `<p:timing>` 动画与 Morph、导出原生 `.pptx`。

## 2. 技术栈与目录结构

- **语言与环境**：Python 3.11+（`uv` 管理 `.venv`）、`pytest`、`jsonschema`、`python-pptx`、`Pillow`、`PyMuPDF`、`lxml`、无头 Google Chrome / Chromium。
- **目录地图**：
  - `skill/deck-designer/`：Skill 主体（`SKILL.md`、`schemas/`、`scripts/` 含 `image_pipeline.py`、`references/`）
  - `scripts/fetch_vendor.py`：固定版本拉取与完整性校验脚本
  - `vendor/ppt-master/`：只读引擎（被 `.gitignore` 忽略，不提交入 Git）
  - `samples/`：`product-launch/`（纯文本+apple）、`web-article/`（HTML+claude+配图）、`pdf-report/`（PDF+material+配图）
  - `tests/`：单元与全链路集成测试
  - `docs/`：`blueprint.md`、`implementation-design.md`、`m0-m6-execution-plan.md`、`DECISIONS.md`
  - `.github/workflows/ci.yml`：PR 与 `main` 分支 CI 门禁

## 3. 常用命令

```bash
# 拉取并校验只读引擎
python3 scripts/fetch_vendor.py
python3 scripts/fetch_vendor.py --check

# 环境与引擎完整性检查
.venv/bin/python vendor/ppt-master/scripts/attribution_guard.py
.venv/bin/python skill/deck-designer/scripts/engine.py check-env

# 运行全部测试
.venv/bin/pytest -v

# 仅跑全链路集成回归
.venv/bin/pytest -v tests/test_integration_pipeline.py
```

## 4. 禁止事项（Red Lines）

1. **严禁修改 `vendor/ppt-master/`**：不得修改、新增或删除其中任何文件；任何修改都会导致官方 `attribution_guard.py` 校验失败。
2. **严禁提交运行产物与密钥**：不得把 `.venv/`、`work/`、`vendor/ppt-master/`、`.env`、真实 API Key 或 `__pycache__/` 提交进 Git（环境变量只提供 `.env.example`）。
3. **严禁直推主分支或擅自合并 PR**：所有代码、配置和文档改动通过功能分支与 PR 交付，CI 全绿并经用户确认后再合并。
4. **保持两层文件边界**：所有对页面、样式、动画的修复都在 `outline.md` / `style.json` / `storyboard.json` / `svg_output/*.svg` 层完成，不要手改 `animations.json` 或绕过 `engine.py` 直接改动 `vendor/`。
