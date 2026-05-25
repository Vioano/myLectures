# 多 Agent Git 工作流

这个仓库支持多个 agent 或 subagent 同时工作。并行的前提是每个任务使用独立分支和独立工作目录，避免互相覆盖。

## 开始任务

1. 从最新 `main` 开始。
2. 为每个任务创建独立分支，例如 `codex/<short-task>` 或 `agent/<name>-<short-task>`。
3. 并行任务优先使用 `git worktree`：

```bash
git worktree add ../myLectures-<task> -b codex/<task> main
```

## 开发中

- 每个分支只做自己的任务。
- 共享文件要谨慎修改，例如 `catalog.md`、`pyproject.toml`、`uv.lock`、`lib/`。
- 完成一组有意义的修改后及时提交。
- 提交前运行：

```bash
dot_clean .
git status --short
```

## 合并前

1. 在任务分支运行 `dot_clean .`。
2. 运行 `git status --short`，确认只包含当前任务相关文件。
3. 运行必要的测试、Notebook 检查或 Manim 渲染检查。
4. 将任务分支更新到最新 `main` 后解决冲突。
5. 合并回 `main`，再次运行 `git status --short` 确认干净。

## 禁止事项

- 不同 agent 不要共用同一个任务分支。
- 不要提交 `._*`、`.DS_Store`、`.ipynb_checkpoints/`、`.venv/` 或 `exports/` 里的生成物。
- 不要回退其他 agent 或用户的无关改动。
