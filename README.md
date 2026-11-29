# 代码整洁之道

一本用 MkDocs Material 写作的开放书籍，发布在 [https://arbeitsblatt.github.io/cleancode/](https://arbeitsblatt.github.io/cleancode/)。

## 本地写作

```bash
pip install -r requirements.txt
mkdocs serve
```

浏览器打开 http://127.0.0.1:8000 ，修改 `docs/` 下的 Markdown 文件会实时刷新。

## 目录结构

```
cleancode/
├── mkdocs.yml              # 站点配置：标题、主题、导航菜单
├── docs/                   # 书稿正文
│   ├── index.md            # 首页
│   └── chapters/           # 各章节
└── .github/workflows/
    └── deploy.yml          # 推送到 main 自动部署到 GitHub Pages
```

## 怎么加一章

1. 在 `docs/chapters/` 新建一个 `.md` 文件，例如 `05-new-chapter.md`
2. 在 `mkdocs.yml` 的 `nav:` 段落里加上这一章的标题和路径
3. 提交推送，Actions 会自动重新发布

## 写作语法

支持标准 Markdown，以及：

- **提示框**：`!!! note "标题"` + 缩进内容
- **代码高亮**：三个反引号加语言名
- **标签页**：`=== "标题"` 切换
- **图表**：Mermaid 代码块
- **任务列表**：`- [ ]` 复选框

详见 [MkDocs Material 文档](https://squidfunk.github.io/mkdocs-material/)。
