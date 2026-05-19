# 视频项目

所有视频都放在本目录下。系列视频和零散视频使用同一种项目结构，系列关系通过主 Markdown 文件的 frontmatter 维护。

## 命名

每个视频项目使用：

```text
编号-短英文slug/
```

主 Markdown 文件与文件夹同名：

```text
0001-mpm-overview/
└── 0001-mpm-overview.md
```

中文标题、别名、标签、系列、集数和状态写在主 Markdown 文件的 frontmatter 里。

## 常用文件

- `script.md`: 配音稿。
- `storyboard.md`: 分镜和动画设计。
- `notebook.ipynb`: 配套 Notebook。
- `src/`: 本集专属源代码。
- `assets/`: 本集专属素材。
- `exports/`: 本集导出产物，默认不进入 Git。
