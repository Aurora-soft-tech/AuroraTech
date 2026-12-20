"""Turns the texts of content/pages into page sections (standard library only).

Nobody has to choose a component: every "## heading" becomes a section, and the shape of the text
under it decides how the section looks.

    ### questions with answers                   c-qa      questions that fold open
    table, last column all links                 c-pick    problem → the page that solves it
    any other table                              c-table   comparison; Yes and No become marks, a **bold** column stands out
    1. list                                      c-flow    steps along one thread
    - list of project links                      c-built   project cards (names without a page become plain cards)
    - **Title.** Text                            c-cards   the first on a service or company page, with icons
                                                 c-rows    later ones, and on project pages
    - short names only                           c-chips
    - any other list                             c-checks
    **Label:** text paragraphs                   c-pair    big statements side by side
    paragraphs only                              c-text

Every word of the text stays in the HTML, so search engines, AI assistants and visitors without
JavaScript read the same page.
"""
from __future__ import annotations

import re
from typing import NamedTuple

from icons import icon
from texts import ICON, blocks, esc, inline, plain, render, table

LEAD = re.compile(r"^(?:\*\*(?P<bold>.+?)\*\*|\[(?P<label>[^\]]+)\]\((?P<href>\S+?)\))\s*(?P<text>.*)$")
LABEL = re.compile(r"^\*\*(.+?):\*\*\s+(.+)$")
MARK = re.compile(r"^(Yes|No|نعم|لا)\b(?:[,،]\s*)?(.*)$")


class Page(NamedTuple):
    """What the sections need to know about the page they are on."""
    kind: str
    link: object       # link_map: "/work/uplo/" → "/ar/work/uplo/"
    doc: object        # "/work/uplo/" → that page's front matter, or None
    labels: dict       # the "doc" texts of src/i18n.json


def lead(entry: str):
    """"**Title.** Text", "**Title**: text" and "[Name](/link/): text" → (icon name, title, link, Text)"""
    name = ICON.match(entry)
    m = LEAD.match(ICON.sub("", entry))
    if not m:
        return None
    text = re.sub(r"^[:,،.]\s*", "", m["text"])
    title = (m["bold"] or m["label"]).rstrip(".")
    return name.group(1) if name else "", title, m["href"] or "", text[:1].upper() + text[1:]


def wrap_section(kind: str, sid: str, title: str, body: str, intro="", split=False, more="") -> str:
    intro = f'<div class="sec__intro">{intro}</div>' if intro else ""
    return (f'<section class="sec sec--{kind}{" sec--split" if split else ""}" aria-labelledby="{sid}"><div class="wrap">'
            f'<div class="sec__head"><h2 class="h2" id="{sid}">{title}</h2>{intro}{more}</div><div class="sec__body">{body}</div></div></section>')


def cards(entries, p: Page) -> str:
    out = "".join(f'<li>{icon(i) if i else ""}<h3>{inline(t, p.link)}</h3>' + (f"<p>{inline(x, p.link)}</p>" if x else "") + "</li>" for i, t, _, x in entries)
    return f'<ul class="c-cards c-cards--{len(entries)}">{out}</ul>'


def rows(entries, p: Page) -> str:
    out = "".join(f'<li>{icon(i) if i else ""}<div><h3>{inline(t, p.link)}</h3>' + (f"<p>{inline(x, p.link)}</p>" if x else "") + "</div></li>" for i, t, _, x in entries)
    return f'<ul class="c-rows{"" if entries[0][0] else " c-rows--plain"}">{out}</ul>'


def flow(entries, p: Page) -> str:
    out = ""
    for n, e in enumerate(entries, 1):
        one = lead(e)
        inner = f"<h3>{inline(one[1], p.link)}</h3><p>{inline(one[3], p.link)}</p>" if one else f"<p>{inline(e, p.link)}</p>"
        out += f'<li><b aria-hidden="true">{n}</b>{inner}</li>'
    return f'<ol class="c-flow c-flow--{len(entries)}">{out}</ol>'


def built(entries, p: Page) -> str:
    linked, others = [], []
    for _, title, href, text in entries:
        d = p.doc(href) if href else None
        if d:
            linked.append(
                f'<li class="post-card"><a class="post-card__link" href="{p.link(href)}"><figure class="post-card__img"><img src="{d["shots"]}/cover-m.webp" '
                f'alt="" width="1000" height="529" loading="lazy" decoding="async"></figure><div class="post-card__body"><h3 class="post-card__title" lang="en">{esc(title)}</h3>'
                f'<p class="post-card__desc">{inline(text, p.link)}</p><span class="post-card__more mono">{p.labels["more"] if d["kind"] == "product" else p.labels["case"]} <i aria-hidden="true">→</i></span></div></a></li>')
        else:
            others.append(f'<li class="c-note"><h3 lang="en">{esc(title)}</h3><p>{inline(text, p.link)}</p></li>')
    return f'<ul class="c-built c-built--{len(linked)}-{len(others)}">{"".join(linked + others)}</ul>'


def picker(heads, lines, p: Page) -> str:
    out = ""
    for question, target in lines:
        m = LEAD.match(target)
        d = p.doc(m["href"])
        out += (f'<li style="--c:{d.get("color", "#8ED8BE")}"><a href="{p.link(m["href"])}"><span class="c-pick__q">{inline(question, p.link)}</span>'
                f'<span class="c-pick__a"><span class="c-pick__to">{esc(heads[1])}</span> {esc(m["label"])} <i aria-hidden="true">→</i></span></a></li>')
    return f'<p class="c-pick__head">{esc(heads[0])}</p><ul class="c-pick">{out}</ul>'


def cell(text: str, p: Page) -> str:
    m = MARK.match(text)
    if not m:
        return inline(text, p.link)
    yes = m[1] in ("Yes", "نعم")
    return f'<span class="mark mark--{"yes" if yes else "no"}">{icon("check" if yes else "cross")}<span>{inline(text, p.link)}</span></span>'


def questions(parts, p: Page, first_open: bool) -> str:
    out, at = "", 0
    while at < len(parts):
        _, _, qid, question = parts[at]
        end = next((i for i in range(at + 1, len(parts)) if parts[i][0] == "h"), len(parts))
        out += (f'<details class="c-qa__item"{" open" if first_open and not out else ""}><summary><h3 id="{qid}">{inline(question, p.link)}</h3><i aria-hidden="true"></i></summary>'
                f'<div class="c-qa__a">{render(parts[at + 1:end], p.link)}</div></details>')
        at = end
    return f'<div class="c-qa">{out}</div>'


def sections(md: str, p: Page) -> tuple[str, list[tuple[str, str]], set[str]]:
    """Returns (html, [(id, heading)], the projects already shown as cards)."""
    parts = blocks(md)
    starts = [i for i, b in enumerate(parts) if b[0] == "h" and b[1] == 2]
    if not starts or starts[0] != 0:
        raise ValueError("a page text starts with a ## heading")
    out, toc, shown, seen = [], [], set(), set()
    for a, b in zip(starts, starts[1:] + [len(parts)]):
        _, _, sid, heading = parts[a]
        toc.append((sid, plain(heading)))
        title, inner = inline(heading, p.link), parts[a + 1:b]
        main = next((i for i, x in enumerate(inner) if x[0] in ("ul", "ol", "table") or x[0] == "h"), None)
        html = lambda some: render(some, p.link)
        if main is None:
            pairs = [LABEL.match(x[1]) for x in inner if x[0] == "p"]
            if len(pairs) > 1 and all(pairs):
                body = "".join(f"<div><h3>{inline(m[1], p.link)}</h3><p>{inline(m[2][:1].upper() + m[2][1:], p.link)}</p></div>" for m in pairs)
                out.append(wrap_section("pair", sid, title, f'<div class="c-pair">{body}</div>', split=True))
            else:
                out.append(wrap_section("text", sid, title, f'<div class="c-text">{html(inner)}</div>', split=True))
            continue
        before, x, after = html(inner[:main]), inner[main], inner[main + 1:]
        if x[0] == "h":
            out.append(wrap_section("qa", sid, title, questions(inner[main:], p, "qa" not in seen), before, split=True))
            seen.add("qa")
            continue
        note = f'<div class="sec__note">{html(after)}</div>' if after else ""
        if x[0] == "table":
            links = [LEAD.match(r[-1]) for r in x[2]]
            if len(x[1]) == 2 and all(m and m["href"] for m in links):
                out.append(wrap_section("pick", sid, title, picker(x[1], x[2], p) + note, before))
            else:
                width = f" c-table--{len(x[1])}" + (" c-table--links" if all(r[0].startswith("[") for r in x[2]) else "")
                out.append(wrap_section("table", sid, title, table(x[1], x[2], p.link, lambda c: cell(c, p), width) + note, before))
        elif x[0] == "ol":
            out.append(wrap_section("flow", sid, title, flow(x[1], p) + note, before))
        else:
            leads = [lead(e) for e in x[1]]
            if all(leads) and any(href for _, _, href, _ in leads):
                shown |= {p.doc(href)["key"] for _, _, href, _ in leads if href and p.doc(href)}
                out.append(wrap_section("built", sid, title, built(leads, p) + note, before))
            elif all(leads):
                as_cards = p.kind != "work" and leads[0][0] and "cards" not in seen
                seen.add("cards")
                out.append(wrap_section("cards", sid, title, cards(leads, p) + note, before) if as_cards else wrap_section("rows", sid, title, rows(leads, p) + note, before, split=True))
            elif all(len(plain(e)) < 26 for e in x[1]):
                chips = "".join(f'<li lang="en">{inline(e, p.link)}</li>' for e in x[1])
                out.append(wrap_section("chips", sid, title, f'<ul class="c-chips">{chips}</ul>' + note, before, split=True))
            else:
                checks = "".join(f'<li>{icon("check")}<span>{inline(e, p.link)}</span></li>' for e in x[1])
                out.append(wrap_section("checks", sid, title, f'<ul class="c-checks">{checks}</ul>' + note, before, split=True))
    return "\n".join(out), toc, shown
