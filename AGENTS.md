# 项目协作约定

本文件给 Codex、Claude Code 和其他 agent 使用。`CLAUDE.md` 可以视为同一套规则的 Claude 版本；两边涉及项目结构、Git、清理和多 agent 协作的规则应保持同步。

## 项目定位

这是一个 B 站教学视频生产仓库，用来制作《数学物理方法》等系列课程。

- 视频重点使用 Manim、Remotion 或其他动画工具做可视化讲解。
- 每节课配套 Jupyter Notebook，用于练习、数值实验、补充推导和部分证明。
- 声音生产链路包含后期声音转换，目标是形成系列化、角色化的课程风格。
- 详细课程设定和问答见 `vault/init.md`。

## 与 learning vault 的边界和同步

`/Volumes/bocchi/myLectures` 是视频课的 Git 生产仓库，负责动画代码、素材、渲染流程、项目分支和整体版本控制。`/Volumes/bocchi/myLectures/vault` 是独立的 Obsidian vault 子仓库，负责正式视频提纲、文案、分镜、Notebook 和 Obsidian 插件配置。`~/Documents/learning` 是用户的日常学习 vault，负责个人学习、读书笔记、灵感、推导、Zotero 上下文和长期能力追踪。

两边的默认关系是：**learning 做大脑，myLectures 做片场**。不要把整个 `~/Documents/learning` 同步、复制或嵌入进本仓库；不要用 symlink/硬链接共享同一批真实文件；不要把 learning 的 `.obsidian/`、`.agents/` 学习状态、复习队列或个人 MOC 当作本仓库的一部分提交。

制作知识内容时可以互相交流：如果用户提到 learning 中的文案、Clippings、概念笔记或课程笔记，agent 可以按需读取并提炼素材，然后在本仓库的 vault 子仓库中改写成正式生产文件，例如 `vault/videos/NNNN-slug/script.md`、`vault/videos/NNNN-slug/storyboard.md`、`vault/videos/NNNN-slug/NNNN-slug.md` 或配套 `notebook.ipynb`。正式视频版本以 vault 文件为准，必要时在稿件中记录素材来源。

视频制作中产生的长期知识沉淀，可以按用户要求回写到 learning 的概念笔记、课程笔记或复习记录；但不要把渲染产物、临时素材、项目脚本、Git 分支状态、Obsidian workspace 配置或视频生产流水线状态回写到 learning。

除非用户明确要求，myLectures 的 agent 不要主动修改 learning 的 `.agents/LEARNING_STATE.md`、学习队列、能力快照或日常学习计划。跨 vault 操作应只围绕知识内容、文案素材和可复用理解，其他方面保持隔离，少互相打扰。

## 仓库结构

```text
vault/           Obsidian vault 子仓库；Obsidian 只打开这个目录
  .obsidian/     Obsidian 插件、主题和 vault 配置
  catalog.md     视频目录索引
  init.md        课程设定和问答
  templates/     笔记、脚本、分镜、Notebook 等模板
  videos/        每个视频的课程笔记目录，命名：编号-英文slug/
    NNNN-slug/
      NNNN-slug.md    主文件，包含 YAML frontmatter
      script.md        配音稿
      storyboard.md    分镜与动画设计
      notebook.ipynb   配套 Notebook 练习
videos/          每个视频的工程目录，命名：编号-英文slug/
  NNNN-slug/
    src/               本集专属动画源代码
    assets/            本集专属素材
    exports/           导出产物，不进入 Git，README 除外
lib/              跨视频复用的代码库，例如 Manim helper、Notebook 工具函数
shared/           跨视频复用的素材，例如角色 sprite、字体、音效、封面模板
scripts/          仓库级脚本，例如新建视频、批量渲染、发布检查、音频处理
.agents/          agent 协作、自动化流程和项目专用技能说明
```

## 视频生产流程

- 每个视频用 `vault/videos/NNNN-slug/NNNN-slug.md` 追踪状态，frontmatter 中维护 `id`、`title`、`status`、`collection`、`episode`、`tags` 等信息。
- 新建视频时同步更新 `vault/catalog.md`。
- 先在 vault 中写 `script.md` 和 `storyboard.md`，再进入动画代码。
- 本集一次性代码放在 `videos/NNNN-slug/src/`。
- 跨集复用代码放在 `lib/`，跨集复用素材放在 `shared/`。
- `exports/` 只放导出的视频、音频、封面和中间产物，默认不提交。

## Python 与 Manim

- Python 环境统一使用 `uv` 管理。
- 依赖写入 `pyproject.toml` 和 `uv.lock`。
- 运行命令优先使用 `uv run ...`。
- 本项目 Manim 使用 Manim Community Edition，命令入口是 `uv run manim ...`。
- 不要混用 ManimGL 或 `manimgl`。
- `.venv` 是本地环境入口，不提交。当前仓库位于 `/Volumes` 外接盘时，`.venv` 可以是指向 macOS 原生路径的符号链接，以避免 AppleDouble 元数据干扰安装。

## Git 约定

- 本仓库应保持 Git 化；如发现不是 Git 仓库，先初始化 Git，再继续修改。
- 本仓库本地 Git 用户建议配置为 `nikolastar <staryxyx@gmail.com>`。
- 每完成一组有意义的修改，都要及时 `git commit`，方便随时回滚。
- 提交前必须运行 `git status --short`，确认只提交本次任务相关文件。
- 只 stage 当前任务相关文件，不要混入用户或其他工具造成的无关改动。
- 提交信息要简短明确，说明本次改动的目的。
- 不要提交临时文件、系统元数据文件、缓存、密钥或大体积生成物，除非用户明确要求。
- 不要提交 `._*`、`.DS_Store`、`.ipynb_checkpoints/`、`exports/*`、`.venv/`。
- 如果工作树里有用户或其他工具造成的无关改动，不要回退它们，也不要混入当前提交。
- `vault/` 是独立 Git 仓库/submodule。Obsidian Git 只在 `vault/` 内提交和推送课程笔记；外层项目 Git 只记录 `vault` 指向的 commit。需要固定“项目代码 + 文案版本”时，先在 `vault/` 内 commit/push，再在外层仓库 stage 并 commit `vault` 的 submodule 指针。

## macOS 外置盘清理

本仓库位于 `/Volumes` 外接盘时，macOS 可能留下 AppleDouble 元数据文件，例如 `._AGENTS.md`、`._videos`。

- 定期在仓库根目录运行 `dot_clean .`，尤其是在复制文件、渲染素材、批量生成文件、提交前或切换分支前后。
- 运行 `dot_clean .` 后再执行 `git status --short`，确认没有 `._*`、`.DS_Store` 等垃圾文件进入待提交列表。
- `.gitignore` 已忽略常见 macOS 垃圾文件，但仍建议清理，避免外置盘目录里长期堆积无用元数据。

## 多 Agent / 多 Subagent 工作流

支持多个 agent 或 subagent 并行工作，但必须用不同分支隔离改动。

- 每个 agent 从最新 `main` 创建自己的任务分支，例如 `codex/<short-task>`、`agent/<name>-<short-task>`。
- 不同 agent 不要共用同一个任务分支。
- 并行开发时优先使用 `git worktree` 给每个任务分配独立工作目录，例如 `git worktree add ../myLectures-<task> -b codex/<task> main`。
- 每个分支只修改自己任务范围内的文件；共享文件如 `vault/catalog.md`、`pyproject.toml`、`uv.lock`、`lib/` 以及 `vault` submodule 指针需要格外小心，提交前检查冲突风险。
- 每个 agent 在自己的分支上完成一组有意义修改后及时 commit。
- 合并前在任务分支运行 `dot_clean .`、`git status --short` 和必要的测试或渲染检查。
- 合并时先更新 `main`，再将任务分支 merge 或 rebase 到最新 `main`，解决冲突后再合并回 `main`。
- 合并完成后再次运行 `git status --short`，确认工作树干净。
