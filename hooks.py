"""在正文末尾注入上一章 / 下一章导航，独立于已隐藏的 md-footer。"""

from html import escape
from urllib.parse import urlsplit

from mkdocs.structure.nav import Section
from mkdocs.utils import get_relative_url

_chapter_pages = []


def _walk(items):
    """按导航顺序展开章节页面，跳过分区标题与外部链接。"""
    for item in items:
        if isinstance(item, Section):
            yield from _walk(item.children)
        elif getattr(item, "is_page", False):
            yield item


def on_nav(nav, config, files):
    global _chapter_pages
    _chapter_pages = list(_walk(nav.items))
    return nav


def _local_url(target, current, config):
    """去掉 site_url 的项目路径前缀，再换算成相对当前页的链接。"""
    url = target.abs_url or ""
    prefix = urlsplit(config.get("site_url", "")).path.rstrip("/")
    if prefix and url.startswith(prefix + "/"):
        url = url[len(prefix):]
    # dest_uri 带 index.html，保证以页面所在目录为相对基准
    return get_relative_url(url, current.file.dest_uri)


def _link(entry, kind, label, config, current):
    page, title = entry
    url = _local_url(page, current, config)
    name = f"上一章：{title}" if kind == "prev" else f"下一章：{title}"
    return (
        f'<a class="chapter-nav__link chapter-nav__link--{kind}" '
        f'href="{escape(url, quote=True)}" aria-label="{escape(name, quote=True)}">'
        f'<span class="chapter-nav__label">{label}</span>'
        f'<span class="chapter-nav__title">{escape(title)}</span>'
        "</a>"
    )


def on_page_content(html, page, config, files):
    index = next((i for i, p in enumerate(_chapter_pages) if p is page), None)
    if index is None:
        return html

    links = []
    if index > 0:
        prev = _chapter_pages[index - 1]
        links.append(_link((prev, prev.title), "prev", "上一章", config, page))
    if index + 1 < len(_chapter_pages):
        nxt = _chapter_pages[index + 1]
        links.append(_link((nxt, nxt.title), "next", "下一章", config, page))
    if not links:
        return html

    single = " chapter-nav--single" if len(links) == 1 else ""
    return (
        html
        + f'<nav class="chapter-nav{single}" aria-label="章节导航">'
        + "".join(links)
        + "</nav>"
    )
