"""The small, predictable Markdown the site is written in (standard library only).

    blocks(md)              the text as a list of blocks, so that components.py can look at its shape
    markdown(md, link_map)  plain HTML, for articles and for the answers inside components

Known: ## headings, paragraphs, - and 1. lists, | tables |, > quotes, ---, **bold**, *italic*, `code`,
[links](/page/). A list entry may begin with the name of an icon (tools/icons.py): "- :chat: **Title.** Text".
"""
from __future__ import annotations

import html
import re

ICON = re.compile(r"^:([a-z]+):\s+")


def esc(s: str) -> str:
    return html.escape(s, quote=True)


def plain(s: str) -> str:
    """The words without any markup, for labels and ids."""
    return re.sub(r"\[([^\]]+)\]\([^)\s]+\)", r"\1", re.sub(r"[*`]", "", ICON.sub("", s)))


def inline(text: str, link_map) -> str:
    text = esc(ICON.sub("", text))
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", text)
    text = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", text)

    def link(m):
        label, href = m.group(1), html.unescape(m.group(2))
        href = link_map(href)
        if href is None:
            return label
        ext = href.startswith("http")
        attrs = ' target="_blank" rel="noopener"' if ext else ""
        return f'<a href="{esc(href)}"{attrs}>{label}</a>'

    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, text)


def blocks(md: str) -> list[tuple]:
    """("h", level, id, text) · ("p", text) · ("ul" or "ol", [entries]) · ("table", [heads], [[cells]]) · ("quote", text) · ("hr",)"""
    out: list[tuple] = []
    para: list[str] = []
    entries: list[str] = []
    quote: list[str] = []
    rows: list[str] = []
    kind, used = None, set()

    def flush():
        nonlocal para, entries, quote, rows
        if para:
            out.append(("p", " ".join(para)))
        if entries:
            out.append((kind, entries))
        if quote:
            out.append(("quote", " ".join(quote)))
        if rows:
            cells = [[c.strip() for c in r.strip().strip("|").split("|")] for r in rows]
            out.append(("table", cells[0], cells[2:]))
        para, entries, quote, rows = [], [], [], []

    for raw in md.strip("\n").split("\n") + [""]:
        line = raw.rstrip()
        if line.startswith("|"):
            if not rows:
                flush()
            rows.append(line)
            continue
        if rows or not line.strip():
            flush()
        if not line.strip():
            continue
        m = re.match(r"^(#{1,4})\s+(.*)$", line)
        if m:
            flush()
            level, text = len(m.group(1)), m.group(2).strip()
            if level == 1:
                continue  # the page template renders the title as <h1>
            slug = re.sub(r"[^\w؀-ۿ]+", "-", text.lower()).strip("-")[:60] or f"s{len(used)}"
            while slug in used:
                slug += "-2"
            used.add(slug)
            out.append(("h", level, slug, text))
            continue
        if re.match(r"^\s*(-{3,}|\*{3,})\s*$", line):
            flush()
            out.append(("hr",))
            continue
        m = re.match(r"^\s*(?:([-*])|\d+[.)])\s+(.*)$", line)
        if m:
            t = "ul" if m.group(1) else "ol"
            if para or quote or (entries and kind != t):
                flush()
            kind = t
            entries.append(m.group(2))
            continue
        if line.startswith(">"):
            if para or entries:
                flush()
            quote.append(line.lstrip("> ").strip())
            continue
        if entries and raw.startswith(("  ", "\t")):
            entries[-1] += " " + line.strip()
            continue
        if entries or quote:
            flush()
        para.append(line.strip())
    flush()
    return out


def table(heads, rows, link_map, cell=None, cls="") -> str:
    """The first column is each row's heading. On phones a row becomes a card, and data-label repeats the
    column's heading inside it. A **bold** column heading marks the column to look at."""
    cell = cell or (lambda text: inline(text, link_map))
    hi = [' class="is-hi"' if h.startswith("**") else "" for h in heads]
    strip = lambda h: h.strip("*") if h.startswith("**") else h
    thead = "".join(f'<th scope="col"{hi[i]}>{inline(strip(h), link_map)}</th>' if h else "<td></td>" for i, h in enumerate(heads))
    body = "".join(
        f'<tr><th scope="row">{inline(r[0], link_map)}</th>'
        + "".join(f'<td data-label="{esc(plain(heads[i]))}"{hi[i]}>{cell(c)}</td>' for i, c in enumerate(r[1:], 1)) + "</tr>" for r in rows)
    return f'<div class="c-table{cls}"><table><thead><tr>{thead}</tr></thead><tbody>{body}</tbody></table></div>'


def render(parts: list[tuple], link_map) -> str:
    out = []
    for b in parts:
        if b[0] == "h":
            out.append(f'<h{b[1]} id="{b[2]}">{inline(b[3], link_map)}</h{b[1]}>')
        elif b[0] == "p":
            out.append(f"<p>{inline(b[1], link_map)}</p>")
        elif b[0] in ("ul", "ol"):
            out.append(f"<{b[0]}>" + "".join(f"<li>{inline(i, link_map)}</li>" for i in b[1]) + f"</{b[0]}>")
        elif b[0] == "table":
            out.append(table(b[1], b[2], link_map))
        elif b[0] == "quote":
            out.append(f"<blockquote><p>{inline(b[1], link_map)}</p></blockquote>")
        else:
            out.append("<hr>")
    return "\n".join(out)


def markdown(md: str, link_map) -> tuple[str, list[tuple[str, str]]]:
    """Returns (html, [(id, heading)]) with the ## headings."""
    parts = blocks(md)
    return render(parts, link_map), [(b[2], plain(b[3])) for b in parts if b[0] == "h" and b[1] == 2]


def front_matter(text: str) -> tuple[dict, str]:
    m = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.S)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).split("\n"):
        if ":" not in line:
            continue
        k, v = line.split(":", 1)
        v = v.strip()
        if v.startswith("[") and v.endswith("]"):
            meta[k.strip()] = [x.strip().strip("\"'") for x in v[1:-1].split(",") if x.strip()]
        else:
            meta[k.strip()] = v.strip("\"'")
    return meta, m.group(2)
