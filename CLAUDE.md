# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working in this repository. Keep project-structure, Git, cleanup, and multi-agent rules synchronized with `AGENTS.md`.

## Project overview

This is a B站 (Bilibili) educational video production repo for a "Mathematical Methods for Physics" (数学物理方法) course. Videos use animation (Manim/Remotion) for explanation and Jupyter Notebooks for exercises. Voiceovers are converted to an anime character voice (Bocchi the Rock! inspired). Full spec and course design Q&A live in [vault/init.md](vault/init.md).

## Boundary with learning vault

`/Volumes/bocchi/myLectures` is the Git production repo for animation code, assets, render workflow, project branches, and overall version control. `/Volumes/bocchi/myLectures/vault` is the independent Obsidian vault submodule for formal video outlines, scripts, storyboards, notebooks, and Obsidian plugin configuration. `~/Documents/learning` is the user's daily learning vault for personal study, reading notes, ideas, derivations, Zotero context, and capability tracking.

Default relationship: learning is the brain, myLectures is the production studio. Do not sync, copy, or embed the whole learning vault into this repo. Do not use symlinks or hard links to share the same real files. Do not commit learning's `.obsidian/`, `.agents/` learning state, review queues, or personal MOCs into this repo.

Knowledge content may cross the boundary when useful: if the user points to scripts, Clippings, concept notes, or course notes in learning, read them as source material and rewrite them into formal vault files such as `vault/videos/NNNN-slug/script.md`, `storyboard.md`, `NNNN-slug.md`, or `notebook.ipynb`. The authoritative production notes live in the vault submodule, with source notes recorded when helpful.

Long-term understanding created during video production may be written back to learning only when the user asks. Do not write render outputs, temporary assets, project scripts, Git state, Obsidian workspace config, or production pipeline state back to learning. Unless explicitly requested, do not modify learning's `.agents/LEARNING_STATE.md`, queues, capability snapshots, or daily plans.

## Repository structure

```
vault/           Obsidian vault submodule; open this directory in Obsidian
  .obsidian/     Obsidian plugins, themes, and vault configuration
  catalog.md     视频目录索引
  init.md        课程设定和问答
  templates/     笔记、脚本、分镜、Notebook 等模板
  videos/        每个视频的课程笔记目录，命名：编号-英文slug/
    NNNN-slug/
      NNNN-slug.md    主文件（含 YAML frontmatter: id, title, status, collection, episode, tags 等）
      script.md        配音稿
      storyboard.md    分镜与动画设计
      notebook.ipynb   配套 Jupyter Notebook 练习
videos/          每个视频的工程目录，命名：编号-英文slug/
  NNNN-slug/
    src/               本集专属动画源代码
    assets/            本集专属素材（图片、音效等）
    exports/           导出产物（不进入 Git）
lib/              跨视频复用的代码库（Manim helper、Remotion 组件、Notebook 工具函数）
shared/           跨视频复用的素材（角色 sprite、字体、音效、封面模板）
scripts/          仓库级脚本（新建视频、批量渲染、发布检查、音频处理等）
.agents/skills/   Agent 协作相关的工作流说明和技能定义
```

## Video workflow

- Each video is tracked via `vault/videos/NNNN-slug/NNNN-slug.md` with YAML frontmatter. Status field: `planning` → content files filled → production.
- `script.md` and `storyboard.md` are written in the vault before animation code.
- Animation source code goes in the video's `src/` directory. Reusable components go in `lib/`.
- `exports/` is gitignored except for its `README.md`.
- Add new videos to [vault/catalog.md](vault/catalog.md) when created.

## Git conventions

- Keep this directory as a Git repository. If an agent ever finds it is not Git-initialized, initialize Git before making project changes.
- Local Git identity for this repo should be `nikolastar <staryxyx@gmail.com>`.
- Commit after each meaningful set of changes.
- Run `git status --short` before committing; only stage files relevant to the current task.
- Short, clear commit messages explaining purpose.
- Never commit `._*`, `.DS_Store`, `.ipynb_checkpoints/`, `exports/*`, `.venv/` (gitignored where applicable).
- Don't revert or mix unrelated changes from other ongoing work.
- `vault/` is an independent Git repository/submodule. Obsidian Git commits and pushes only inside `vault/`; the outer project Git records only the submodule pointer. To pin "project code + script version", commit/push inside `vault/` first, then stage and commit the `vault` pointer in the outer repo.

## macOS external-drive cleanup

This repository may live under `/Volumes` on an external drive. macOS can create AppleDouble metadata files such as `._AGENTS.md` and `._videos`.

- Periodically run `dot_clean .` from the repository root, especially after copying files, rendering assets, generating files in bulk, before commits, and before or after branch switches.
- After `dot_clean .`, run `git status --short` and confirm that no `._*` or `.DS_Store` files are being committed.
- `.gitignore` ignores common macOS metadata files, but agents should still clean them so the external-drive workspace stays tidy.

## Multi-agent branch workflow

Multiple agents or subagents may work in parallel, but their changes must be isolated by branch.

- Each agent starts from the latest `main` and creates a dedicated branch, for example `codex/<short-task>` or `agent/<name>-<short-task>`.
- Do not share a task branch between multiple agents.
- Prefer `git worktree` for concurrent work, for example `git worktree add ../myLectures-<task> -b codex/<task> main`.
- Keep each branch scoped to its task. Be careful with shared files such as `vault/catalog.md`, `pyproject.toml`, `uv.lock`, reusable code under `lib/`, and the `vault` submodule pointer.
- Each agent commits meaningful completed chunks on its own branch.
- Before merging, run `dot_clean .`, `git status --short`, and any relevant tests or render checks.
- Update `main` before merging or rebasing task branches, resolve conflicts deliberately, merge back to `main`, then confirm the final worktree is clean.

## Shared assets and code

- Episode-specific code → `videos/NNNN-slug/src/`
- Reusable across episodes → `lib/`
- Episode-specific assets → `videos/NNNN-slug/assets/`
- Reusable across episodes → `shared/`
