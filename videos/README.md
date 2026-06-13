# 视频项目

本目录放视频生产工程文件。课程文案、分镜、主笔记和配套 Notebook 已移到 Obsidian vault 子仓库：`vault/videos/`。

## 命名

每个视频项目使用：

```text
编号-短英文slug/
```

对应的课程主 Markdown 文件在 vault 中与文件夹同名：

```text
vault/videos/0001-mpm-overview/
└── 0001-mpm-overview.md
```

中文标题、别名、标签、系列、集数和状态写在主 Markdown 文件的 frontmatter 里。

## 常用文件

- `src/`: 本集专属源代码。
- `assets/`: 本集专属素材。
- `exports/`: 本集导出产物，默认不进入 Git。
