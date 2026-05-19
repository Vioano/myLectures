# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project overview

This is a B站 (Bilibili) educational video production repo for a "Mathematical Methods for Physics" (数学物理方法) course. Videos use animation (Manim/Remotion) for explanation and Jupyter Notebooks for exercises. Voiceovers are converted to an anime character voice (Bocchi the Rock! inspired). Full spec and course design Q&A live in [init.md](init.md).

## Repository structure

```
videos/          每个视频是一个独立项目目录，命名：编号-英文slug/
  NNNN-slug/
    NNNN-slug.md      主文件（含 YAML frontmatter: id, title, status, collection, episode, tags 等）
    script.md          配音稿
    storyboard.md      分镜与动画设计
    notebook.ipynb     配套 Jupyter Notebook 练习
    src/               本集专属动画源代码
    assets/            本集专属素材（图片、音效等）
    exports/           导出产物（不进入 Git）
lib/              跨视频复用的代码库（Manim helper、Remotion 组件、Notebook 工具函数）
shared/           跨视频复用的素材（角色 sprite、字体、音效、封面模板）
scripts/          仓库级脚本（新建视频、批量渲染、发布检查、音频处理等）
templates/        可复用模板（新建视频、脚本、分镜、Notebook、封面）
skills/           本仓库专用的 agent 工作流封装
.agents/skills/   Agent 协作相关的工作流说明和技能定义
catalog.md        视频目录索引
```

## Video workflow

- Each video is tracked via its main `.md` file with YAML frontmatter. Status field: `planning` → content files filled → production.
- `script.md` and `storyboard.md` are written before animation code.
- Animation source code goes in the video's `src/` directory. Reusable components go in `lib/`.
- `exports/` is gitignored except for its `README.md`.
- Add new videos to [catalog.md](catalog.md) when created.

## Git conventions

- Commit after each meaningful set of changes.
- Run `git status --short` before committing; only stage files relevant to the current task.
- Short, clear commit messages explaining purpose.
- Never commit `._*`, `.DS_Store`, `.ipynb_checkpoints/`, `exports/*` (gitignored).
- Don't revert or mix unrelated changes from other ongoing work.

## Shared assets and code

- Episode-specific code → `videos/NNNN-slug/src/`
- Reusable across episodes → `lib/`
- Episode-specific assets → `videos/NNNN-slug/assets/`
- Reusable across episodes → `shared/`
