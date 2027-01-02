#!/usr/bin/env python3
"""Generate the llms.txt index and llms-full.txt corpus from the docs site.

Both files are committed so documentation MCP servers (gitmcp.io, Mintlify and
other llms.txt readers) can index the project without crawling the HTML site.
The published site serves copies too, see overrides/docs_hooks.py.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
MKDOCS = ROOT / "mkdocs.yml"
INDEX_OUT = ROOT / "llms.txt"
FULL_OUT = ROOT / "llms-full.txt"

DESCRIPTION_LIMIT = 200
# Built by mkdocstrings at build time; the source has no body to export.
NO_BODY = {"reference.md"}


def _site_url() -> str:
    config = yaml.safe_load(MKDOCS.read_text(encoding="utf-8"))
    return config["site_url"].rstrip("/") + "/"


def _pages() -> list[tuple[str, str]]:
    """Return (nav title, doc path) in the order the English site shows them."""
    config = yaml.safe_load(MKDOCS.read_text(encoding="utf-8"))
    pages: list[tuple[str, str]] = []
    for item in config["nav"]:
        for title, path in item.items():
            pages.append((title, path))
    return pages


def _body(text: str) -> str:
    return re.sub(r"\A---\n.*?\n---\n", "", text, flags=re.DOTALL)


def _title(text: str, fallback: str) -> str:
    match = re.search(r"^#\s+(.+)$", _body(text), flags=re.MULTILINE)
    return _plain(match.group(1)) if match else fallback


def _plain(text: str) -> str:
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"\*\*?", "", text)
    return re.sub(r"\s+", " ", text).strip()


def _description(text: str) -> str:
    body = _body(text)
    for block in re.split(r"\n\s*\n", body):
        block = block.strip()
        if not block or block.startswith(("#", "```", "<!--", "-", "|", "<")):
            continue
        sentence = re.split(r"(?<=[.!?。])\s+(?=\S)", _plain(block), maxsplit=1)[0]
        if len(sentence) > DESCRIPTION_LIMIT:
            sentence = sentence[: DESCRIPTION_LIMIT - 1].rstrip() + "…"
        return sentence
    return ""


def _url(stem: str, *, zh: bool) -> str:
    page = "" if stem == "index" else f"{stem}/"
    return f"{_site_url()}zh/{page}" if zh else f"{_site_url()}{page}"


def _inline_snippets(text: str) -> str:
    """Replace pymdownx.snippets includes with the file's own text."""

    def include(path: str, *, wrapped: bool) -> str:
        file = ROOT / path
        if not file.is_file():
            return ""
        content = file.read_text(encoding="utf-8").strip()
        if not wrapped:
            return content
        return f"```{'python' if file.suffix == '.py' else 'text'}\n{content}\n```"

    out: list[str] = []
    in_fence = False
    for line in text.splitlines():
        if line.lstrip().startswith("```"):
            in_fence = not in_fence
            out.append(line)
            continue
        match = re.fullmatch(r'\s*--8<--\s+"([^"]+)"\s*', line)
        out.append(include(match.group(1), wrapped=not in_fence) if match else line)
    return "\n".join(out)


def _absolute_links(text: str) -> str:
    """Point relative doc links at the published pages instead of the repo."""

    def replace(match: re.Match[str]) -> str:
        target, anchor = match.group(1), match.group(2) or ""
        zh = target.endswith(".zh.md")
        stem = target.removesuffix(".zh.md").removesuffix(".md")
        return f"]({_url(stem, zh=zh)}{anchor})"

    return re.sub(r"\]\((?!#)([A-Za-z0-9_./-]+\.md)(#[^)]*)?\)", replace, text)


def render_index() -> str:
    config = yaml.safe_load(MKDOCS.read_text(encoding="utf-8"))
    lines = [
        f"# {config['site_name']}",
        "",
        f"> {config['site_description']}",
        "",
        "The Python SDK and companion TypeScript addon speak MCBEWS/2: a WebSocket",
        "gateway for Minecraft Bedrock Edition with two-way capability calls,",
        "notifications, streaming and byte-safe command chunking. A host built on",
        "`McbeServer` handles authentication, authorization and application state;",
        "the SDK handles transport, negotiation, request matching and fragmentation.",
        "",
        "## Documentation",
        "",
    ]
    for title, path in _pages():
        if path == "reference.md":
            continue
        text = (DOCS / path).read_text(encoding="utf-8")
        stem = Path(path).stem
        lines.append(f"- [{title}]({_url(stem, zh=False)}): {_description(text)}")

    lines += ["", "## 中文文档", ""]
    for title, path in _pages():
        if path == "reference.md":
            continue
        zh_path = DOCS / f"{Path(path).stem}.zh.md"
        if not zh_path.is_file():
            continue
        text = zh_path.read_text(encoding="utf-8")
        zh_title = _title(text, title)
        lines.append(f"- [{zh_title}]({_url(Path(path).stem, zh=True)}): {_description(text)}")

    base = _site_url()
    lines += [
        "",
        "## Optional",
        "",
        f"- [API reference]({base}reference/): Classes, methods and parameters",
        f"- [Full documentation]({base}llms-full.txt): every page above as one Markdown file",
        "- [Source](https://github.com/rice-awa/mcbe-ws-sdk): Python SDK, addon and examples",
        (
            "- [Releases](https://github.com/rice-awa/mcbe-ws-sdk/releases): "
            "matching wheel and addon downloads"
        ),
        "",
    ]
    return "\n".join(lines)


def render_full() -> str:
    config = yaml.safe_load(MKDOCS.read_text(encoding="utf-8"))
    parts = [
        f"# {config['site_name']}",
        "",
        f"> {config['site_description']}",
        "",
    ]
    for _title_label, path in _pages():
        if path in NO_BODY:
            continue
        text = (DOCS / path).read_text(encoding="utf-8")
        body = _inline_snippets(_absolute_links(_body(text))).strip()
        parts += [body, ""]
    for _title_label, path in _pages():
        zh_path = DOCS / f"{Path(path).stem}.zh.md"
        if path in NO_BODY or not zh_path.is_file():
            continue
        text = zh_path.read_text(encoding="utf-8")
        parts += [_inline_snippets(_absolute_links(_body(text))).strip(), ""]
    return "\n".join(parts).rstrip() + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="fail when the output is stale")
    args = parser.parse_args()

    outputs = {INDEX_OUT: render_index(), FULL_OUT: render_full()}
    if args.check:
        stale = [
            path.relative_to(ROOT)
            for path, expected in outputs.items()
            if not path.is_file() or path.read_text(encoding="utf-8") != expected
        ]
        if stale:
            print(
                "stale: " + ", ".join(map(str, stale)) + " — run python tools/gen_llms.py",
                file=sys.stderr,
            )
            return 1
        return 0

    for path, content in outputs.items():
        path.write_text(content, encoding="utf-8")
        print(f"wrote {path.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
