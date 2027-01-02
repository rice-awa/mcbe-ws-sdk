"""Share the API reference across languages and export articles for Markdown readers."""

import shutil
from pathlib import Path
from urllib.parse import urljoin

from bs4 import BeautifulSoup
from markdownify import markdownify
from mkdocs.structure.nav import Link, Navigation
from mkdocs.structure.pages import Page

ROOT = Path(__file__).resolve().parents[1]
# Committed by tools/gen_llms.py; documentation MCP servers read them from the site root.
LLMS_FILES = ("llms.txt", "llms-full.txt")


def on_post_build(config, **kwargs) -> None:
    for name in LLMS_FILES:
        source = ROOT / name
        if source.is_file():
            shutil.copyfile(source, Path(config["site_dir"]) / name)


def on_nav(nav: Navigation, **kwargs) -> None:
    # Keep the old localized URL for bookmarks, but skip the redirect in the sidebar.
    for index, item in enumerate(nav.items):
        if item.url == "zh/reference/":
            nav.items[index] = Link(item.title, "reference/")


def on_page_context(context: dict, *, page: Page, **kwargs) -> None:
    article = BeautifulSoup(page.content, "html.parser")
    # Source drawers repeat entire implementations, sometimes once per re-export.
    for element in article.select(".headerlink, .mkdocstrings-source, .doc-symbol"):
        element.decompose()
    for link in article.select("a[href]"):
        link["href"] = urljoin(page.canonical_url, link["href"])
    for pre in article.find_all("pre"):
        for name in pre.parent.get("class", []):
            if name.startswith("language-"):
                pre["lang"] = name.removeprefix("language-")
        pre.string = pre.get_text()
    markdown = markdownify(
        str(article),
        heading_style="ATX",
        bullets="-",
        code_language_callback=lambda el: el.get("lang"),
    )
    output = Path(page.file.abs_dest_path).with_suffix(".md")
    output.parent.mkdir(parents=True, exist_ok=True)
    # Static hosts may serve text/markdown without a charset. A BOM prevents
    # browsers from guessing a legacy encoding when the raw file opens in a tab.
    output.write_text(markdown.strip() + "\n", encoding="utf-8-sig")
