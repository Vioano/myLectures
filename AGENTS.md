# 项目协作约定

- 在本目录工作时，完成一组有意义的改动后要及时提交 Git，方便随时回滚。
- 提交前先运行 `git status --short`，确认只提交本次任务相关文件。
- 提交信息要简短明确，说明本次改动的目的。
- 不要提交临时文件、系统元数据文件、缓存、密钥或大体积生成物，除非用户明确要求。
- 如果工作树里有用户或其他工具造成的无关改动，不要回退它们，也不要混入当前提交。
- Python 环境统一使用 `uv` 管理；依赖写入 `pyproject.toml` 和 `uv.lock`，运行命令优先使用 `uv run ...`。
- 本项目 Manim 使用 Manim Community Edition，命令入口是 `uv run manim ...`，不要混用 ManimGL / `manimgl`。
- `.venv` 是本地环境入口，不提交。当前仓库位于 `/Volumes` 外接盘时，`.venv` 可以是指向 macOS 原生路径的符号链接，以避免 AppleDouble 元数据干扰安装。
