#!/usr/bin/env python3
"""
Simple Static Article Generator for jsantossousa.github.io
Inspired by Luke Smith's minimalist website architecture.

Converts Markdown files in 'content/' into HTML articles in 'articles/'
and updates the 'Some writings:' list in 'index.html'.

Usage:
    python3 build.py              # Build all articles in 'content/' and update index.html
    python3 build.py path/file.md # Build a specific markdown file
"""

import os
import sys
import re
import html
import unicodedata
from pathlib import Path
from datetime import datetime

try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False

try:
    import markdown
    HAS_MARKDOWN = True
except ImportError:
    HAS_MARKDOWN = False

ROOT_DIR = Path(__file__).parent.resolve()
CONTENT_DIR = ROOT_DIR / "content"
ARTICLES_DIR = ROOT_DIR / "articles"
INDEX_FILE = ROOT_DIR / "index.html"

# Luke Smith Article HTML Template
ARTICLE_TEMPLATE = """<!DOCTYPE html>
<html lang="en">
<head>
	<meta charset="utf-8">
	<title>{title} | Jonas Sousa</title>
	<link rel="canonical" href="https://jsantossousa.github.io/articles/{slug}.html">
	<link rel="stylesheet" type="text/css" href="../style.css">
	<link rel="icon" href="/favicon.ico">
	<meta name="description" content="{description}">
	<meta name="viewport" content="width=device-width, initial-scale=1">
	<meta name="robots" content="index, follow">{math_head}
</head>
<body>
<main>
<a href="/"><header>
	<h1 id="tag_{slug}">{title}</h1>
	<p class="article-meta">{author} &middot; {date}</p>
</header></a>
<article>

{content}

{tags_html}
<br clear="both">
</article>
</main>
<footer>
	<a href="https://jsantossousa.github.io/">https://jsantossousa.github.io/</a>
</footer>
</body>
</html>
"""

def parse_frontmatter(raw_text):
    """Extract YAML frontmatter and body from markdown text."""
    metadata = {}
    body = raw_text

    pattern = r"^---\s*\n(.*?)\n---\s*\n(.*)$"
    match = re.match(pattern, raw_text, re.DOTALL)
    if match:
        fm_text = match.group(1)
        body = match.group(2)
        if HAS_YAML:
            try:
                metadata = yaml.safe_load(fm_text) or {}
            except Exception:
                metadata = {}
        else:
            for line in fm_text.splitlines():
                if ":" in line:
                    key, val = line.split(":", 1)
                    metadata[key.strip()] = val.strip().strip('"').strip("'")

    return metadata, body.strip()

def builtin_markdown_to_html(text):
    """Lightweight zero-dependency Markdown parser fallback."""
    lines = text.strip().splitlines()
    html_out = []
    in_code_block = False
    code_lines = []
    in_list = False
    list_type = None

    def inline_format(s):
        # Inline code: `code`
        s = re.sub(r'`([^`]+)`', r'<code>\1</code>', s)
        # Bold: **text** or __text__
        s = re.sub(r'\*\*([^*]+)\*\*', r'<strong>\1</strong>', s)
        s = re.sub(r'__([^_]+)__', r'<strong>\1</strong>', s)
        # Italic: *text* or _text_
        s = re.sub(r'\*([^*]+)\*', r'<em>\1</em>', s)
        s = re.sub(r'_([^_]+)_', r'<em>\1</em>', s)
        # Links: [text](url)
        s = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'<a href="\2">\1</a>', s)
        return s

    for line in lines:
        stripped = line.strip()

        # Fenced code blocks
        if stripped.startswith("```"):
            if in_code_block:
                html_out.append(f'<pre><code>{html.escape(chr(10).join(code_lines))}</code></pre>')
                code_lines = []
                in_code_block = False
            else:
                in_code_block = True
            continue

        if in_code_block:
            code_lines.append(line)
            continue

        # Close open list if current line is not a list item
        is_list_item = stripped.startswith(("- ", "* ")) or bool(re.match(r'^\d+\.\s', stripped))
        if in_list and not is_list_item:
            html_out.append(f'</{list_type}>')
            in_list = False
            list_type = None

        if not stripped:
            continue

        # Headers
        if stripped.startswith("### "):
            html_out.append(f'<h3>{inline_format(stripped[4:])}</h3>')
        elif stripped.startswith("## "):
            html_out.append(f'<h2>{inline_format(stripped[3:])}</h2>')
        elif stripped.startswith("# "):
            html_out.append(f'<h1>{inline_format(stripped[2:])}</h1>')
        # Blockquotes
        elif stripped.startswith("> "):
            html_out.append(f'<blockquote>{inline_format(stripped[2:])}</blockquote>')
        # Unordered list
        elif stripped.startswith(("- ", "* ")):
            if not in_list:
                in_list = True
                list_type = "ul"
                html_out.append('<ul>')
            html_out.append(f'<li>{inline_format(stripped[2:])}</li>')
        # Ordered list
        elif re.match(r'^\d+\.\s', stripped):
            if not in_list:
                in_list = True
                list_type = "ol"
                html_out.append('<ol>')
            content = re.sub(r'^\d+\.\s', '', stripped)
            html_out.append(f'<li>{inline_format(content)}</li>')
        # Horizontal rule
        elif stripped in ("---", "***", "___"):
            html_out.append('<hr>')
        # Paragraphs
        else:
            html_out.append(f'<p>{inline_format(line)}</p>')

    if in_code_block:
        html_out.append(f'<pre><code>{html.escape(chr(10).join(code_lines))}</code></pre>')
    if in_list:
        html_out.append(f'</{list_type}>')

    return "\n".join(html_out)

KATEX_HEAD = """
	<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css">
	<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"></script>
	<script defer src="https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/contrib/auto-render.min.js" onload="renderMathInElement(document.body, {delimiters: [{left: '$$', right: '$$', display: true}, {left: '$', right: '$', display: false}]});"></script>"""

def protect_math(text):
    """Replace $$...$$ and $...$ math blocks with placeholders before Markdown parsing."""
    math_blocks = []

    def _store(match):
        idx = len(math_blocks)
        expr = html.escape(match.group(0), quote=False)
        math_blocks.append(expr)
        return f"@@MATH_BLOCK_{idx}@@"

    # Protect display math first, then inline math
    text = re.sub(r'\$\$.*?\$\$', _store, text, flags=re.DOTALL)
    text = re.sub(r'(?<!\\)\$(?!\s)([^\n$]+?)(?<!\s)\$', _store, text)
    return text, math_blocks

def restore_math(html_text, math_blocks):
    """Restore protected math blocks after Markdown parsing."""
    for idx, expr in enumerate(math_blocks):
        html_text = html_text.replace(f"@@MATH_BLOCK_{idx}@@", expr)
    return html_text

def md_to_html(text):
    """Converts markdown to HTML using python-markdown if available, else builtin."""
    protected_text, math_blocks = protect_math(text)
    if HAS_MARKDOWN:
        rendered = markdown.markdown(protected_text, extensions=['fenced_code', 'tables', 'codehilite'])
    else:
        rendered = builtin_markdown_to_html(protected_text)
    return restore_math(rendered, math_blocks)

def generate_tags_html(tags):
    """Renders Luke Smith's classic tag footer."""
    if not tags:
        return ""
    if isinstance(tags, str):
        tags = [t.strip() for t in tags.split(",") if t.strip()]
    tag_links = [f'<a href="#">{html.escape(t.title())}</a>' for t in tags]
    return f'<div style="clear:both" class="taglist">Related<br>{" &middot; ".join(tag_links)}</div>'

def slugify(text):
    """Convert text to a URL-friendly ASCII slug."""
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_text.lower()).strip("-")
    return slug

def extract_title_and_desc(metadata, body, filename):
    """Extract or infer title and description from frontmatter or content."""
    fallback_slug = Path(filename).stem
    title = metadata.get("title")
    if not title:
        # Search for first # Header in body
        match = re.search(r'^#\s+(.+)$', body, re.MULTILINE)
        if match:
            title = match.group(1).strip()
        else:
            title = fallback_slug.replace("-", " ").title()

    slug = metadata.get("slug") or slugify(title) or fallback_slug

    description = metadata.get("description") or metadata.get("summary") or ""
    if not description:
        # Search for first paragraph
        for line in body.splitlines():
            line = line.strip()
            if line and not line.startswith(("#", "-", "*", ">", "```", "---")):
                description = re.sub(r'\[([^\]]+)\]\([^)]+\)', r'\1', line)
                description = re.sub(r'[*_`]', '', description)
                if len(description) > 180:
                    description = description[:177].rsplit(" ", 1)[0] + "..."
                break

    date_str = metadata.get("date")
    if not date_str:
        date_str = datetime.now().strftime("%Y-%m-%d")
    elif isinstance(date_str, datetime):
        date_str = date_str.strftime("%Y-%m-%d")
    else:
        date_str = str(date_str)

    tags = metadata.get("tags", [])
    author = metadata.get("author", "Jonas Sousa")

    return {
        "slug": slug,
        "title": title,
        "description": description,
        "date": date_str,
        "tags": tags,
        "author": author,
    }

def build_article(md_path):
    """Builds a single markdown file into articles/{slug}.html."""
    with open(md_path, "r", encoding="utf-8") as f:
        raw_text = f.read()

    metadata, body = parse_frontmatter(raw_text)
    info = extract_title_and_desc(metadata, body, md_path.name)

    # Convert body (remove top-level H1 if it repeats the title)
    body_clean = re.sub(r'^#\s+' + re.escape(info["title"]) + r'\s*$', '', body, flags=re.MULTILINE).strip()
    content_html = md_to_html(body_clean)
    tags_html = generate_tags_html(info["tags"])
    math_head = KATEX_HEAD if "$" in body_clean else ""

    article_html = ARTICLE_TEMPLATE.format(
        title=html.escape(info["title"]),
        slug=info["slug"],
        description=html.escape(info["description"]),
        author=html.escape(info["author"]),
        date=html.escape(info["date"]),
        content=content_html,
        tags_html=tags_html,
        math_head=math_head,
    )

    ARTICLES_DIR.mkdir(parents=True, exist_ok=True)
    out_file = ARTICLES_DIR / f"{info['slug']}.html"
    with open(out_file, "w", encoding="utf-8") as f:
        f.write(article_html)

    print(f" [✓] Converted: {md_path.name} -> articles/{info['slug']}.html")
    return info

def update_index_page(articles):
    """Updates the 'Some writings:' <dl> section in index.html."""
    if not INDEX_FILE.exists():
        return

    with open(INDEX_FILE, "r", encoding="utf-8") as f:
        content = f.read()

    # Sort articles by date descending
    articles.sort(key=lambda x: str(x.get("date", "")), reverse=True)

    items = []
    for art in articles:
        link = f"articles/{art['slug']}.html"
        title = html.escape(art["title"])
        date = html.escape(art["date"])
        desc = html.escape(art["description"]) if art["description"] else ""
        items.append(f'<dt><a href="{link}">{title}</a> <small class="article-meta">({date})</small></dt>')
        if desc:
            items.append(f'<dd>{desc}</dd>')
        items.append('')

    dl_inner = "\n".join(items)

    # Check for placeholder markers
    marker_pattern = r"(<!-- ARTICLES_START -->)(.*?)(<!-- ARTICLES_END -->)"
    if re.search(marker_pattern, content, re.DOTALL):
        new_content = re.sub(
            marker_pattern,
            lambda m: f"{m.group(1)}\n{dl_inner}\n{m.group(3)}",
            content,
            flags=re.DOTALL
        )
    else:
        # Replace existing <dl> inside writings section
        pattern = r'(<h2>Some writings:</h2>\s*<dl>)(.*?)(</dl>)'
        new_content = re.sub(
            pattern,
            lambda m: f"{m.group(1)}\n<!-- ARTICLES_START -->\n{dl_inner}\n<!-- ARTICLES_END -->\n{m.group(3)}",
            content,
            flags=re.DOTALL
        )

    with open(INDEX_FILE, "w", encoding="utf-8") as f:
        f.write(new_content)

    print(f" [✓] Updated index.html with {len(articles)} article(s)")

def create_sample_if_needed():
    """Creates a sample markdown file in content/ if none exist."""
    CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    sample_file = CONTENT_DIR / "welcome.md"
    if not any(CONTENT_DIR.glob("*.md")):
        sample_file.write_text("""---
title: Welcome to My Webpage
description: Why I chose static HTML, zero frameworks, and standard web conventions.
date: 2026-11-05
tags: [minimalism, web, software]
---

Hello, web-surfer!

This is an article generated directly from a plain **Markdown** file using Python.

## Why Plain HTML?
- **Speed**: Loads in under 10 milliseconds.
- **Simplicity**: No webpack, no hydration, no node_modules.
- **Longevity**: Will still render properly 30 years from now.

```bash
# How to write articles:
# 1. Drop a .md file in the content/ folder
# 2. Run: python3 build.py
# 3. Commit and push to GitHub Pages!
```
""", encoding="utf-8")
        print(f" [i] Created sample article at {sample_file.relative_to(ROOT_DIR)}")

def main():
    CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    ARTICLES_DIR.mkdir(parents=True, exist_ok=True)

    create_sample_if_needed()

    # Single file build
    if len(sys.argv) > 1 and sys.argv[1].endswith(".md"):
        target = Path(sys.argv[1])
        if target.exists():
            build_article(target)
            return

    # Full build: process all .md files in content/
    md_files = sorted(CONTENT_DIR.glob("*.md"))
    articles = []
    for md_path in md_files:
        info = build_article(md_path)
        articles.append(info)

    if articles:
        update_index_page(articles)
        print("\n Build finished successfully!")
        print(" Run 'python3 -m http.server 8080' to test locally, or push to GitHub Pages.")
    else:
        print(" No .md files found in content/.")

if __name__ == "__main__":
    main()
