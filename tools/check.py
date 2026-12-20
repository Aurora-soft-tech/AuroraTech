"""Reads the built site in dist/ and reports what would hurt visitors or search engines (stdlib only).

    python tools/build.py && python tools/check.py

Errors (exit code 1): broken links, anchors and files, missing pictures or alt attributes, pages without
exactly one <h1>, missing or repeated titles and descriptions, language versions that don't point at
each other, invalid structured data, pages missing from the sitemap, untranslated template keys.
Notes: titles and descriptions that search engines will probably cut short.
"""
import html.parser
import json
import pathlib
import re
import sys
import urllib.parse
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(__file__).resolve().parent.parent
DIST = ROOT / "dist"
SITE = "https://auroratech.me"
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


class Page(html.parser.HTMLParser):
    def __init__(self, path: pathlib.Path):
        super().__init__(convert_charrefs=True)
        self.path = path
        self.url = "/" + path.relative_to(DIST).as_posix().replace("index.html", "")
        self.title, self.meta, self.alternates, self.canonical = "", {}, {}, ""
        self.ids, self.links, self.files, self.ld, self.headings = set(), [], [], [], []
        self.problems, self.stack, self.hidden = [], [], 0
        self.html = path.read_text(encoding="utf-8")
        self.feed(self.html)
        if self.stack:
            self.problems.append(f"unclosed tags: {self.stack[-3:]}")

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "template" or self.hidden:   # parts that only scripts use
            self.hidden += tag == "template"
            if tag not in VOID:
                self.stack.append((tag, a))
            return
        if a.get("id"):
            if a["id"] in self.ids:
                self.problems.append(f"id used twice: {a['id']}")
            self.ids.add(a["id"])
        if tag == "meta":
            self.meta[a.get("name") or a.get("property") or ""] = a.get("content", "")
        elif tag == "link":
            rel = a.get("rel", "")
            if rel == "canonical":
                self.canonical = a["href"]
            elif rel == "alternate" and "hreflang" in a:
                self.alternates[a["hreflang"]] = a["href"]
            elif rel in ("stylesheet", "icon", "manifest", "modulepreload", "apple-touch-icon", "alternate"):
                self.files.append(a["href"])
        elif tag == "a" and "href" in a:
            self.links.append(a["href"])
        elif tag == "img":
            if "src" in a:
                self.files.append(a["src"])
            self.files += [c.strip().split()[0] for c in a.get("srcset", "").split(",") if c.strip()]
            if "alt" not in a:
                self.problems.append(f"picture without alt: {a.get('src')}")
            if not (a.get("width") and a.get("height")):
                self.problems.append(f"picture without width/height (the page jumps while it loads): {a.get('src')}")
        elif tag == "script" and "src" in a:
            self.files.append(a["src"])
        if re.fullmatch(r"h[1-6]", tag):
            self.headings.append([tag, ""])
        if tag not in VOID:
            self.stack.append((tag, a))

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack or self.stack[-1][0] != tag:
            self.problems.append(f"</{tag}> closes {self.stack[-1][0] if self.stack else 'nothing'} near line {self.getpos()[0]}")
            return
        self.stack.pop()
        self.hidden -= tag == "template"

    def handle_data(self, data):
        if not self.stack:
            return
        tag, attrs = self.stack[-1]
        if tag == "title":
            self.title += data
        elif tag == "script" and attrs.get("type") == "application/ld+json":
            self.ld.append(data)
        if self.headings and not self.hidden and any(re.fullmatch(r"h[1-6]", t) for t, _ in self.stack):
            self.headings[-1][1] += data


def ld_nodes(obj):
    if isinstance(obj, dict):
        yield obj
        for v in obj.values():
            yield from ld_nodes(v)
    elif isinstance(obj, list):
        for v in obj:
            yield from ld_nodes(v)


def main():
    errors, notes = [], []
    pages = {p.url: p for p in (Page(f) for f in sorted(DIST.rglob("*.html")))}
    public = {u: p for u, p in pages.items() if "noindex" not in p.meta.get("robots", "")}

    def resolve(page, href):
        """None if the address exists on the site (or is external), otherwise what is wrong with it."""
        if href.startswith(SITE):
            href = href[len(SITE):] or "/"
        u = urllib.parse.urlsplit(href)
        if u.scheme or href.startswith("//"):
            return None
        path = urllib.parse.unquote(urllib.parse.urljoin(page.url, u.path) if u.path else page.url)
        if path in pages:
            frag = urllib.parse.unquote(u.fragment)
            return f"no element #{frag} on {path}" if frag and frag not in pages[path].ids else None
        if (DIST / path.lstrip("/")).is_file():
            return None
        return "missing the slash at the end" if path + "/" in pages else "does not exist"

    seen = {"title": {}, "description": {}}
    for u, p in pages.items():
        bad = list(p.problems)
        for href in dict.fromkeys(p.links + p.files + [p.meta.get("og:image", "")]):
            wrong = resolve(p, href) if href else "empty address"
            if wrong:
                bad.append(f"{href or '(empty)'}: {wrong}")
        h1 = [t for h, t in p.headings if h == "h1"]
        if len(h1) != 1:
            bad.append(f"{len(h1)} h1 headings")
        bad += [f"empty {h}" for h, t in p.headings if not t.strip()]
        levels = [int(h[1]) for h, _ in p.headings]
        bad += [f"heading jumps from h{a} to h{b}: {p.headings[i + 1][1].strip()[:50]}" for i, (a, b) in enumerate(zip(levels, levels[1:])) if b > a + 1]
        if "{{" in p.html or "{%" in p.html:
            bad.append("template code left in the page")
        for raw in p.ld:
            try:
                data = json.loads(raw)
            except ValueError as e:
                bad.append(f"structured data is not valid JSON: {e}")
                continue
            for node in ld_nodes(data):
                bad += [f"structured data: empty {k} in {node.get('@type')}" for k, v in node.items() if v in ("", None, [], {})]
                for k in ("url", "item"):
                    if isinstance(node.get(k), str) and (wrong := resolve(p, node[k])):
                        bad.append(f"structured data: {node[k]}: {wrong}")
        if u in public:
            if not p.ld:
                bad.append("no structured data")
            if p.canonical != SITE + u:
                bad.append(f"canonical is {p.canonical}")
            for name, text, low, high in (("title", p.title.strip(), 20, 68), ("description", p.meta.get("description", "").strip(), 70, 175)):
                if not text:
                    bad.append(f"no {name}")
                elif text in seen[name]:
                    bad.append(f"same {name} as {seen[name][text]}")
                elif not low <= len(text) <= high:
                    notes.append(f"{u}: {name} has {len(text)} characters (best {low}-{high}): {text}")
                seen[name][text] = u
            for lang, href in p.alternates.items():
                other = pages.get(href[len(SITE):])
                if not other:
                    bad.append(f"hreflang {lang}: {href} does not exist")
                elif SITE + u not in other.alternates.values():
                    bad.append(f"hreflang {lang}: {href} does not point back")
            if set(p.alternates) != {"en", "ar", "x-default"}:
                bad.append(f"language versions: {sorted(p.alternates)}")
        errors += [f"{u}: {b}" for b in bad]

    linked = {urllib.parse.urlsplit(urllib.parse.urljoin(p.url, h)).path for p in public.values() for h in p.links if not h.startswith(("http", "mailto", "tel"))}
    errors += [f"{u}: no page links to it" for u in public if u not in linked]
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    listed = {e.text[len(SITE):] for e in ET.parse(DIST / "sitemap.xml").iterfind(".//s:loc", ns)}
    errors += [f"sitemap: {'missing' if u in public else 'should not list'} {u}" for u in sorted(listed ^ set(public))]
    for feed in DIST.rglob("feed.xml"):
        ET.parse(feed)

    for n in notes:
        print("note ", n)
    for e in errors:
        print("ERROR", e)
    print(f"{len(pages)} pages, {sum(len(p.links) for p in pages.values())} links, {len(errors)} errors, {len(notes)} notes")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
