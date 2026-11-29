# 代码整洁之道 · Go 适配精读

《代码整洁之道》的读书笔记，全部落到 Go 工程实践：结构体、interface、包、goroutine、channel、error、testing。

在线阅读：<https://arbeitsblatt.github.io/cleancode/>

## 本地写作

```bash
pip install -r requirements.txt
mkdocs serve
```

浏览器打开 <http://127.0.0.1:8000> ，修改 `docs/` 下的 Markdown 文件会实时刷新。

发布前检查：

```bash
mkdocs build --strict
```

## 目录结构

```
cleancode/
├── mkdocs.yml                      # 站点配置：标题、主题、导航菜单
├── docs/                           # 书稿正文
│   ├── index.md                    # 首页：总纲、四阶段脉络、读法
│   ├── part1/                      # 基础表达：第1–5章
│   ├── part2/                      # 数据与设计：第6–8章
│   ├── part3/                      # 测试与重构：第9–12章
│   ├── part4/                      # 并发与持续匠艺：第13–18章
│   ├── review.md                   # 全书复盘：黄金准则、清单、自测
│   └── appendix/team-conventions.md# 团队 Go 规范汇总
└── .github/workflows/deploy.yml    # 推送到 main 自动部署到 GitHub Pages
```

## 怎么加一章

1. 在对应的 `docs/partN/` 下新建一个 `.md` 文件
2. 在 `mkdocs.yml` 的 `nav:` 段落里加上这一章的标题和路径
3. 提交推送，Actions 会自动重新发布
