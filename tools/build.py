"""Reference build of the site as static files (stdlib only). The live site is the Next.js app
(src/app, src/site), which renders the same templates; this script stays for the design tools
(tools/og.py and tools/art.py read the texts through it) and as a comparison:

    python3 tools/build.py && python3 tools/check.py

Reads site/ (templates, i18n.json), content/pages/, prisma/seed/{work,blog}/ and public/,
and writes dist/ (not committed). It does not read the database.
"""
from __future__ import annotations

import hashlib
import html
import json
import math
import pathlib
import re
import shutil
import sys
import urllib.parse
from datetime import date, datetime, timezone
from email.utils import format_datetime

import components
from icons import PATHS, icon
from texts import esc, front_matter, inline, markdown

if sys.version_info < (3, 10):
    # Path.write_text(newline=...) arrived in Python 3.10; some build images still ship 3.9.
    def _write_text(self, data, encoding=None, errors=None, newline=None):
        with self.open("w", encoding=encoding, errors=errors, newline=newline) as f:
            return f.write(data)
    pathlib.Path.write_text = _write_text

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "site"                 # templates (the Next.js app renders them too: src/site/)
PUB = ROOT / "public"               # what the site serves: css, js, vendor, assets
OUT = ROOT / "dist"
STATIC = ["assets", "css", "js", "vendor", "favicon.ico"]
SITE = "https://auroratech.me"
BUILD_DATE = date.today().isoformat()
INDEXNOW_KEY = "6765dff526d27dd87e52357379604391"   # public by design: see tools/indexnow.py

LANGS = {
    "en": {"prefix": "", "dir": "ltr", "locale": "en_US", "hreflang": "en"},
    "ar": {"prefix": "/ar", "dir": "rtl", "locale": "ar_EG", "hreflang": "ar"},
}
FONTS = {
    "en": "https://fonts.googleapis.com/css2?family=Bodoni+Moda:ital,opsz,wght@0,6..96,400..600;1,6..96,400..500&family=IBM+Plex+Mono:wght@400;500&family=Instrument+Sans:wght@400..600&display=swap",
    "ar": "https://fonts.googleapis.com/css2?family=Amiri:ital,wght@0,400;0,700;1,400&family=IBM+Plex+Mono:wght@400;500&family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&display=swap",
}

I18N = json.loads((SRC / "i18n.json").read_text(encoding="utf-8"))
# the company portfolio; every page offers both languages
PORTFOLIO = {"en": "/assets/docs/Aurora-Tech-Portfolio-2026.pdf", "ar": "/assets/docs/Aurora-Tech-Portfolio-2026-AR.pdf"}


# ───────────────────────── cache busting ─────────────────────────
# Every CSS/JS URL carries a hash of its content (?v=…), so browsers can cache them for a year
# and still pick up a new deploy at once. JS modules are mapped through the import map, which
# also covers the relative imports between modules (they resolve to /js/… URLs first).
def version(path: pathlib.Path) -> str:
    return hashlib.sha1(path.read_bytes()).hexdigest()[:10]

def asset_url(rel: str) -> str:
    return f"/{rel}?v={version(PUB / rel)}"

IMPORT_MAP = json.dumps({"imports": {
    "three": asset_url("vendor/three/build/three.module.min.js"),
    "three/addons/": "/vendor/three/addons/",
    "lenis": asset_url("vendor/lenis/lenis.mjs"),
    **{f"/{f.relative_to(PUB).as_posix()}": asset_url(f.relative_to(PUB).as_posix()) for f in sorted((PUB / "js").rglob("*.js"))},
}}, separators=(",", ":"))
# import x from '…' · import '…' · export { x } from '…'   (not import('…'), which loads later)
IMPORTS = re.compile(r"""(?:^|[;\n}])\s*(?:import\s*(?:[\w$*{},\s]+?\s*from\s*)?|export\s*[\w$*{},\s]+?\s*from\s*)['"]([^'"\n]+)['"]""")


def module_graph(entry: str) -> list[str]:
    """Every module the entry script ends up importing, as the URLs the browser will ask for."""
    root, seen, todo = PUB.resolve(), [], [PUB / f"js/{entry}.js"]
    special = {"three": "vendor/three/build/three.module.min.js", "lenis": "vendor/lenis/lenis.mjs"}
    while todo:
        f = todo.pop(0).resolve()
        if f in seen:
            continue
        seen.append(f)
        for spec in IMPORTS.findall(f.read_text(encoding="utf-8")):
            if spec in special:
                todo.append(PUB / special[spec])
            elif spec.startswith("three/addons/"):
                todo.append(PUB / "vendor" / spec)
            elif spec.startswith("."):
                todo.append(f.parent / spec)
    rel = [f.relative_to(root).as_posix() for f in seen]
    return [asset_url(r) if r.startswith("js/") or r in special.values() else f"/{r}" for r in rel]


written: list[pathlib.Path] = []
sitemap: list[dict] = []
DOCS: dict[str, dict[str, dict]] = {}   # content/pages, by language, then by key ("services/ai")


# ───────────────────────── templating ─────────────────────────
# every template can use {{ icon.mail }} and {{ art.faq }} (the address of a picture in assets/art)
SHARED = {"icon": {name: icon(name) for name in PATHS},
          "art": {f.stem.replace("-", "_"): asset_url(f"assets/art/{f.name}") for f in (PUB / "assets/art").glob("*.svg")}}


def lookup(ctx: dict, key: str):
    cur = {**SHARED, **ctx}
    for part in key.split("."):
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            raise KeyError(f"template key not found: {key}")
    return cur


def render(tpl: str, ctx: dict, depth: int = 0) -> str:
    if depth > 8:
        raise RecursionError("include depth")

    def inc(m):
        return render((SRC / m.group(1)).read_text(encoding="utf-8"), ctx, depth + 1)

    tpl = re.sub(r'{%\s*include\s+"([^"]+)"\s*%}', inc, tpl)
    return re.sub(r"{{\s*([\w.]+)\s*}}", lambda m: str(lookup(ctx, m.group(1))), tpl)


def write(rel: str, text: str):
    out = OUT / rel.lstrip("/")
    if rel.endswith("/"):
        out = out / "index.html"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8", newline="\n")
    written.append(out)


def url(lang: str, path: str) -> str:
    return LANGS[lang]["prefix"] + path


def reading_minutes(md: str, lang: str) -> int:
    words = len(re.findall(r"[\w؀-ۿ]+", md))
    return max(1, round(words / (180 if lang == "ar" else 220)))


# ───────────────────────── structured data ─────────────────────────
# One graph per page. Everything points at the same two nodes by @id: the company (#org) and the
# website (#site). Only facts that a visitor can also read on the site belong in here.
ORG = {"@id": f"{SITE}/#org"}


def org_ld(lang="en", full=False):
    org = {
        "@type": "Organization", "@id": f"{SITE}/#org", "name": "Aurora Tech", "alternateName": "أورورا تك", "url": f"{SITE}/",
        "logo": {"@type": "ImageObject", "@id": f"{SITE}/#logo", "url": f"{SITE}/assets/brand/icon-512.png", "width": 512, "height": 512},
    }
    if not full:
        return org
    # the complete profile lives on the home and about pages
    contact = {"@type": "ContactPoint", "contactType": "sales", "email": "info@auroratech.me", "availableLanguage": ["Arabic", "English"]}
    return {
        **org,
        "description": I18N[lang]["org_description"],
        "image": SITE + I18N[lang]["og_image"],
        "email": "info@auroratech.me",
        "telephone": "+201033573845",
        "contactPoint": [{**contact, "telephone": "+201033573845"}, {**contact, "telephone": "+201069965752"}],
        "address": {"@type": "PostalAddress", "addressCountry": "EG"},
        "areaServed": [{"@type": "Country", "name": "Egypt"}, {"@type": "Place", "name": "Gulf countries"}, {"@type": "Place", "name": "Worldwide"}],
        "knowsLanguage": ["ar", "en"],
        "knowsAbout": ["Artificial intelligence", "Chatbots", "AI agents", "Retrieval-augmented generation", "Web development", "E-commerce",
                       "Mobile app development", "User interface design", "Digital marketing", "Search engine optimization", "Data analytics", "Cloud computing"],
        "hasOfferCatalog": {"@type": "OfferCatalog", "name": I18N[lang]["services_catalog"], "itemListElement": [
            {"@type": "Offer", "itemOffered": {"@type": "Service", "@id": SITE + doc_url(lang, d) + "#service", "name": d["name"],
                                               "description": d["card"], "url": SITE + doc_url(lang, d)}} for d in of_kind(lang, "service")]},
        "sameAs": [
            "https://www.linkedin.com/company/aurora-software-tech/",
            "https://www.instagram.com/auroratech.me/",
            "https://www.facebook.com/profile.php?id=61551227603812",
        ],
    }


def site_ld():
    return {"@type": "WebSite", "@id": f"{SITE}/#site", "url": f"{SITE}/", "name": "Aurora Tech", "alternateName": ["أورورا تك", "auroratech.me"],
            "inLanguage": ["en", "ar"], "publisher": ORG}


def webpage_ld(lang, meta, kind="WebPage", **extra):
    page_url = SITE + meta["path"]
    image = SITE + (meta.get("og_image") or I18N[lang]["og_image"])
    return {
        "@type": kind, "@id": f"{page_url}#webpage", "url": page_url, "name": meta["title"], "description": meta["description"], "inLanguage": lang,
        "isPartOf": {"@id": f"{SITE}/#site"}, "publisher": ORG, "dateModified": meta["updated"],
        "primaryImageOfPage": {"@type": "ImageObject", "url": image, "width": 1200, "height": 630}, **extra,
    }


def snapplyze_ld(lang):
    d = DOCS[lang]["snapplyze"]
    return {
        "@type": "SoftwareApplication", "@id": f"{SITE}/snapplyze/#app", "name": "Snapplyze", "url": SITE + doc_url(lang, d), "sameAs": d["url"],
        "applicationCategory": "BusinessApplication", "operatingSystem": "Web", "description": d["description"],
        "screenshot": [f"{SITE}{d['shots']}/{i}.webp" for i in range(1, len(d["alts"]) + 1)],
        "offers": {"@type": "Offer", "description": "14-day free trial, no card needed"}, "creator": ORG, "publisher": ORG,
    }


def ld_script(objs) -> str:
    graph = json.dumps({"@context": "https://schema.org", "@graph": objs}, ensure_ascii=False, separators=(",", ":"))
    return '<script type="application/ld+json">' + graph.replace("</", "<\\/") + "</script>"


def breadcrumb(lang, items):
    return {
        "@type": "BreadcrumbList",
        "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": name, "item": SITE + path} for i, (name, path) in enumerate(items)
        ],
    }


# ───────────────────────── page assembly ─────────────────────────
def head(lang, meta, alternates):
    t = I18N[lang]
    canonical = SITE + meta["path"]
    og_image = meta.get("og_image") or t["og_image"]
    og_abs = og_image if og_image.startswith("http") else SITE + og_image
    tags = [
        f"<title>{esc(meta['title'])}</title>",
        f'<meta name="description" content="{esc(meta["description"])}">',
        f'<link rel="canonical" href="{canonical}">',
    ]
    # let search engines show large pictures and quote as much text as they like
    robots = "noindex" if meta.get("noindex") else "index, follow, max-image-preview:large, max-snippet:-1, max-video-preview:-1"
    tags.append(f'<meta name="robots" content="{robots}">')
    for alt_lang, alt_path in alternates.items():
        tags.append(f'<link rel="alternate" hreflang="{LANGS[alt_lang]["hreflang"]}" href="{SITE + alt_path}">')
    if "en" in alternates:
        tags.append(f'<link rel="alternate" hreflang="x-default" href="{SITE + alternates["en"]}">')
    tags += [
        f'<meta property="og:type" content="{meta.get("og_type", "website")}">',
        '<meta property="og:site_name" content="Aurora Tech">',
        f'<meta property="og:locale" content="{LANGS[lang]["locale"]}">',
        *[f'<meta property="og:locale:alternate" content="{LANGS[l]["locale"]}">' for l in alternates if l != lang],
        f'<meta property="og:url" content="{canonical}">',
        f'<meta property="og:title" content="{esc(meta.get("og_title", meta["title"]))}">',
        f'<meta property="og:description" content="{esc(meta["description"])}">',
        f'<meta property="og:image" content="{og_abs}">',
        '<meta property="og:image:width" content="1200">',
        '<meta property="og:image:height" content="630">',
        f'<meta property="og:image:alt" content="{esc(meta.get("og_alt", t["og_alt"]))}">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{esc(meta.get("og_title", meta["title"]))}">',
        f'<meta name="twitter:description" content="{esc(meta["description"])}">',
        f'<meta name="twitter:image" content="{og_abs}">',
    ]
    if meta.get("article"):
        a = meta["article"]
        tags += [
            f'<meta property="article:published_time" content="{a["date"]}">',
            f'<meta property="article:modified_time" content="{a["updated"]}">',
            f'<meta property="article:section" content="{esc(a["section"])}">',
        ]
    tags.append(f'<link rel="alternate" type="application/rss+xml" title="{esc(t["blog"]["meta_title"])}" href="{SITE + url(lang, "/blog/feed.xml")}">')
    return "\n".join(tags)


def fonts_url(lang, meta):
    """Pages that mix scripts (the 404) can ask for extra families via "font_families"."""
    extra = "".join(f"&family={f}" for f in meta.get("font_families", []))
    return FONTS[lang].replace("&display=swap", extra + "&display=swap")


def webp_size(path) -> str:
    """The picture's own width and height, as attributes (the page reserves the right space before it loads)."""
    b = path.read_bytes()[:30]
    num = lambda i, n: int.from_bytes(b[i:i + n], "little")
    if b[12:16] == b"VP8X":
        w, h = num(24, 3) + 1, num(27, 3) + 1
    elif b[12:16] == b"VP8L":
        w, h = (num(21, 4) & 0x3fff) + 1, (num(21, 4) >> 14 & 0x3fff) + 1
    else:
        w, h = num(26, 2) & 0x3fff, num(28, 2) & 0x3fff
    return f'width="{w}" height="{h}"'


def nav_html(lang, path) -> dict[str, str]:
    """The menus. Every link opens a page of its own, and does the same wherever you click it."""
    t = I18N[lang]
    n, p = t["nav"], t["paths"]
    pages = [(p[k], n[k]) for k in ("services", "ai", "snapplyze", "work", "blog", "faq")]
    # the most specific match is the current one: /services/ai/ lights up "AI", not "Services"
    here = max((href for href, _ in pages if path.startswith(href)), key=len, default="")
    bar = [(href, label, (' class="is-active"' if href == here else "") + (' aria-current="page"' if href == path else "")) for href, label in pages]
    menu = [(url(lang, "/"), n["home"]), *pages[:4], (p["about"], n["about"]), *pages[4:], (p["contact"], n["contact"])]
    return {
        "nav_links": "\n".join(f'    <a href="{href}"{attrs}>{esc(label)}</a>' for href, label, attrs in bar),
        "menu_links": "\n".join(f'      <li><a href="{href}"' + (' aria-current="page"' if href == path else "") + f'><span class="mono">{i:02d}</span>{esc(label)}</a></li>' for i, (href, label) in enumerate(menu)),
        "footer_services": "\n".join(f'        <li><a href="{doc_url(lang, d)}">{esc(d["name"])}</a></li>' for d in of_kind(lang, "service")),
    }


def page(lang, meta, main, alternates, schema, entry):
    t = I18N[lang]
    other = "ar" if lang == "en" else "en"
    switch_href = alternates.get(other, url(other, "/"))
    ctx = {
        "t": t,
        "lang": lang,
        "dir": LANGS[lang]["dir"],
        "home": url(lang, "/"),
        "fonts": fonts_url(lang, meta),
        "head": head(lang, meta, alternates),
        "schema": ld_script(schema),
        "body_class": meta.get("body_class", ""),
        "main": main,
        "entry": entry,
        "entry_src": asset_url(f"js/{entry}.js"),
        "css_href": asset_url("css/style.css"),
        "preloads": "\n".join(f'<link rel="modulepreload" href="{u}">' for u in module_graph(entry)),
        "importmap": IMPORT_MAP,
        "switch_href": switch_href,
        "year": BUILD_DATE[:4],
        "portfolio": PORTFOLIO,
        "latest_posts": meta.get("latest_posts", ""),
        **nav_html(lang, meta["path"]),
    }
    html_out = render((SRC / "layout.html").read_text(encoding="utf-8"), ctx)
    html_out = render(html_out, ctx)  # second pass for keys inside page bodies
    write(meta["path"], html_out)
    if not meta.get("noindex"):
        sitemap.append({"loc": SITE + meta["path"], "alternates": alternates, "updated": meta["updated"], "images": meta.get("images", [])})


# ───────────────────────── content pages ─────────────────────────
# content/pages/<lang>/**/*.md. `kind` decides what surrounds the text:
#   index    services/ and work/: the list of everything inside that folder
#   service  the projects that used it + the other services
#   work     cover, facts, gallery (assets/work/<name>/, captions from "alt 1", "alt 2", …), services behind it
#   product  Snapplyze: like a project, with a page of its own
#   page     about, questions, privacy
def load_docs():
    for lang in LANGS:
        folder, DOCS[lang] = ROOT / "content/pages" / lang, {}
        # the projects live in the database on the live site; prisma/seed/work holds the same texts
        files = [(f, f.relative_to(folder).with_suffix("").as_posix()) for f in sorted(folder.rglob("*.md"))]
        files += [(f, f"work/{f.stem}") for f in sorted((ROOT / "prisma/seed/work" / lang).glob("*.md"))]
        for f, key in files:
            meta, body = front_matter(f.read_text(encoding="utf-8"))
            if key.endswith("/index"):
                key = key[:-len("/index")]
            names = lambda field: [x.strip() for x in meta.get(field, "").split(",") if x.strip()]
            DOCS[lang][key] = {
                **meta, "key": key, "slug": key.split("/")[-1], "body": body, "order": int(meta.get("order", 0)),
                "facts": [(k[5:], v) for k, v in meta.items() if k.startswith("fact ")],
                "alts": [v for k, v in meta.items() if k.startswith("alt ")],
                "related": names("related"), "services": names("services"), "shots": f"/assets/work/{key.split('/')[-1]}",
            }
    alone = set(DOCS["en"]) ^ set(DOCS["ar"])
    if alone:
        raise ValueError(f"content/pages: not in both languages: {sorted(alone)}")


def of_kind(lang, *kinds):
    return sorted((d for d in DOCS[lang].values() if d["kind"] in kinds), key=lambda d: d["order"])


def doc_url(lang, d):
    return url(lang, f"/{d['key']}/")


def make_link_map(lang, post_slugs):
    """Links in texts are written without the language folder: /services/ai/, /blog/some-article/."""
    def link_map(href):
        if not href.startswith("/") or href.startswith("/assets/"):
            return href
        key = href.strip("/")
        if key in DOCS[lang] or key in ("", "blog", "contact"):
            return url(lang, f"/{key}/" if key else "/")
        if key.startswith("blog/"):
            return url(lang, f"/{key}/") if key[5:] in post_slugs else None
        raise ValueError(f"{lang}: link to a page that doesn't exist: {href}")
    return link_map


def project_card(lang, d, big=False, h="h3") -> str:
    td, shots = I18N[lang]["doc"], d["shots"]
    tag = d["kicker"].split(" · ", 1)[-1]
    more = td["more"] if d["kind"] == "product" else td["case"]
    return f"""<article class="post-card{' post-card--big' if big else ''}">
  <a class="post-card__link" href="{doc_url(lang, d)}">
    <figure class="post-card__img"><img src="{shots}/cover-m.webp" srcset="{shots}/cover-m.webp 1000w, {shots}/cover.webp 1920w" sizes="(max-width: 760px) 92vw, {'44rem' if big else '25rem'}" alt="" width="1000" height="529" loading="lazy" decoding="async"></figure>
    <div class="post-card__body">
      <p class="post-card__meta mono"><span>{esc(tag)}</span></p>
      <{h} class="post-card__title" lang="en">{esc(d['name'])}</{h}>
      <p class="post-card__desc">{esc(d['card'])}</p>
      <span class="post-card__more mono">{more} <i aria-hidden="true">→</i></span>
    </div>
  </a>
</article>"""


def art(name, cls="art") -> str:
    """A line illustration (tools/art.py); on larger screens js/ui/drawing.js lets light run along its threads."""
    src = asset_url(f"assets/art/{name}.svg")
    return f'<figure class="{cls}" data-art="{name}" aria-hidden="true"><img src="{src}" alt="" width="600" height="500" fetchpriority="high"></figure>'


def service_cards(lang, docs, h="h3") -> str:
    """Services with their illustration: the list on /services/ and "Services behind this project"."""
    more = I18N[lang]["doc"]["more"]
    out = "".join(
        f'<li style="--c:{d["color"]}"><a href="{doc_url(lang, d)}"><figure><img src="{asset_url("assets/art/" + d["slug"] + ".svg")}" alt="" width="600" height="500" loading="lazy" decoding="async"></figure>'
        f'<div><{h}>{esc(d["name"])}</{h}><p>{esc(d["card"])}</p><span class="post-card__more mono">{more} <i aria-hidden="true">→</i></span></div></a></li>' for d in docs)
    return f'<ul class="c-svc c-svc--{len(docs)}">{out}</ul>'


def service_tiles(lang, docs) -> str:
    """The short form: the other services, at the end of a service page."""
    out = "".join(f'<li style="--c:{d["color"]}"><a href="{doc_url(lang, d)}"><h3>{esc(d["name"])} <i aria-hidden="true">→</i></h3><p>{esc(d["card"])}</p></a></li>' for d in docs)
    return f'<ul class="c-tiles">{out}</ul>'


def project_grid(lang, docs) -> str:
    return '<div class="blog-grid blog-grid--related">' + "\n".join(project_card(lang, d, big=len(docs) == 1) for d in docs) + "</div>"


def section(sid, title, inner, href="", label="") -> str:
    """A section that the builder adds around the text: projects, services, pictures."""
    more = f'<a class="btn btn--ghost btn--sm" href="{href}"><span>{esc(label)}</span></a>' if href else ""
    return components.wrap_section("more", sid, esc(title), inner, more=more)


def button(href, label, kind="light", attrs="") -> str:
    out = ' target="_blank" rel="noopener"' if href.startswith("http") else ""
    return f'<a class="btn btn--{kind}"{attrs} href="{href}"{out}><span>{esc(label)}{" ↗" if out else ""}</span></a>'


def questions(body, link_map) -> list[tuple[str, str]]:
    """The ### questions of a text with their answers, for the structured data of the FAQ."""
    found = re.findall(r"^### (.+?)\n+(.*?)(?=^#{2,3} |\Z)", body, re.S | re.M)
    return [(q.strip(), html.unescape(re.sub(r"<[^>]+>", "", markdown(a, link_map)[0])).strip()) for q, a in found]


def build_docs(posts):
    tpl = (SRC / "templates/doc.html").read_text(encoding="utf-8")
    for lang in LANGS:
        t = I18N[lang]
        td, nav, paths = t["doc"], t["nav"], t["paths"]
        link_map = make_link_map(lang, {p["slug"] for p in posts[lang]})
        services, projects = of_kind(lang, "service"), of_kind(lang, "product", "work")
        for key, d in DOCS[lang].items():
            kind, path = d["kind"], doc_url(lang, d)
            page_url = SITE + path
            view = components.Page(kind, link_map, lambda href, lang=lang: DOCS[lang].get(href.strip("/")), td)
            body, toc, shown = components.sections(d["body"], view)

            # where am I: Home / Services / AI
            trail = [(nav["home"], url(lang, "/"))]
            if "/" in key:
                parent = DOCS[lang][key.split("/")[0]]
                trail.append((parent["name"], doc_url(lang, parent)))
            trail.append((d["name"], path))
            crumbs = [f'<a href="{href}">{esc(name)}</a>' for name, href in trail[:-1]] + [f'<span aria-current="page">{esc(d["name"])}</span>']

            topic = d.get("contact") or ("snapplyze" if kind == "product" else "")
            contact = paths["contact"] + (f"?service={topic}" if topic else "")
            ctas = cover_html = gallery = listing = related = picture = ""
            images, node, extra = [], None, {}

            if kind == "service":
                ctas = button(contact, td["talk"]) + button(paths["work"], DOCS[lang]["work"]["name"], "ghost")
                picture = art(d["slug"])
                used = sorted((x for x in projects if x["slug"] in d["related"]), key=lambda x: d["related"].index(x["slug"]))
                # only projects that really used this service go under that heading ("related" in the text);
                # when the text already shows them as cards, other work follows instead
                if used and not shown:
                    related = section("projects", td["projects"], project_grid(lang, used), paths["work"], td["all_work"])
                elif not shown:
                    related = section("projects", td["more_work"], project_grid(lang, projects[:3]), paths["work"], td["all_work"])
                related += section("services", td["other_services"], service_tiles(lang, [s for s in services if s is not d]), paths["services"], td["all_services"])
                node = {"@type": "Service", "@id": f"{page_url}#service", "name": d["name"], "serviceType": d["name"], "description": d["description"], "url": page_url,
                        "provider": ORG, "areaServed": [{"@type": "Country", "name": "Egypt"}, {"@type": "Place", "name": "Worldwide"}]}

            elif kind in ("work", "product"):
                shots, count = d["shots"], len(d["alts"])
                have = len(list((PUB / shots.lstrip("/")).glob("[0-9].webp")))
                if count != have:
                    raise ValueError(f"{lang}/{key}: {count} alt texts for {have} pictures")
                # the cover is the first screenshot, so the gallery starts with the second
                images = [f"{SITE}{shots}/cover.webp"] + [f"{SITE}{shots}/{i}.webp" for i in range(2, count + 1)]
                cover_html = (f'<figure class="doc__cover wrap"><img src="{shots}/cover.webp" srcset="{shots}/cover-m.webp 1000w, {shots}/cover.webp 1920w" '
                              f'sizes="(max-width: 1300px) 94vw, 76rem" alt="{esc(d["alts"][0])}" width="1920" height="1016" fetchpriority="high"></figure>')
                figures = "".join(f'<figure><img src="{shots}/{i}.webp" alt="{esc(a)}" {webp_size(PUB / shots.lstrip("/") / f"{i}.webp")} loading="lazy" decoding="async">'
                                  f'<figcaption aria-hidden="true">{esc(a)}</figcaption></figure>' for i, a in enumerate(d["alts"][1:], 2))
                gallery = section("screens", td["screens"], f'<div class="doc__gallery{" doc__gallery--one" if count == 2 else ""}">{figures}</div>')
                at = projects.index(d)
                following = [projects[(at + i) % len(projects)] for i in (1, 2, 3)]
                behind = [s for s in services if s["slug"] in d["services"]]
                more = section("projects", td["more_work"], project_grid(lang, following), paths["work"], td["all_work"])
                if kind == "product":
                    ctas = button(contact, td["join"], attrs=" data-snap-cta") + button(d["url"], td["open_snap"], "ghost")
                    related = section("services", td["services_product"], service_cards(lang, behind)) + more
                    node = snapplyze_ld(lang)
                else:
                    ctas = (button(d["url"], td["visit"]) if d.get("url") else "") + button(contact, nav["start"], "ghost" if d.get("url") else "light")
                    related = section("services", td["services_used"], service_cards(lang, behind)) + more
                    node = {"@type": "CreativeWork", "@id": f"{page_url}#project", "name": d["name"], "description": d["lede"], "url": page_url, "creator": ORG,
                            "inLanguage": lang, "image": images, "keywords": ", ".join(v for _, v in d["facts"])}
                    if d.get("url"):
                        node["sameAs"] = d["url"]

            elif kind == "index":
                items = services if key == "services" else projects
                if key == "services":
                    picture = art("services")
                    listing = f'<section class="wrap doc__list" aria-label="{esc(d["name"])}">{service_cards(lang, items, "h2")}</section>'
                else:
                    cards = "\n".join(project_card(lang, x, big=(i == 0), h="h2") for i, x in enumerate(items))
                    five = " blog-grid--five" if len(items) == 6 else ""
                    listing = f'<section class="wrap blog-grid{five} doc__list" aria-label="{esc(d["name"])}">{cards}</section>'
                extra["mainEntity"] = {"@type": "ItemList", "itemListElement": [
                    {"@type": "ListItem", "position": i + 1, "name": x["name"], "url": SITE + doc_url(lang, x)} for i, x in enumerate(items)]}

            elif key == "about":
                ctas = button(contact, nav["start"]) + button(paths["work"], DOCS[lang]["work"]["name"], "ghost")
                picture = art("about")
                extra["mainEntity"] = ORG
            elif d.get("faq"):
                picture = art("faq")
                extra["mainEntity"] = [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in questions(d["body"], link_map)]
            elif key == "privacy":
                picture = art("privacy")
            if node:
                extra["mainEntity"] = {"@id": node["@id"]}

            # share picture: one per project, one per language for the rest (made by tools/og.py)
            name = key.replace("/", "-")
            og = next((o for o in (f"/assets/og/{name}.jpg", f"/assets/og/{name}-{lang}.jpg") if (PUB / o.lstrip("/")).exists()), t["og_image"])
            meta = {"path": path, "title": d["title"], "description": d["description"], "og_image": og, "og_alt": f"{d['name']} | Aurora Tech", "updated": d["updated"],
                    "images": images, "body_class": f"page-sub page-doc page-{kind}"}
            page_type = "CollectionPage" if kind == "index" else {"about": "AboutPage", "faq": "FAQPage"}.get(key, "WebPage")
            schema = [org_ld(lang, full=key == "about"), site_ld(), webpage_ld(lang, meta, page_type, **extra), *([node] if node else []), breadcrumb(lang, trail)]

            facts = "".join(f"<div><dt>{esc(k)}</dt><dd>{esc(v)}</dd></div>" for k, v in d["facts"])
            jumps = "".join(f'<li><a class="chip" href="#{sid}">{esc(h)}</a></li>' for sid, h in toc)
            main = render(tpl, {
                "t": t, "kind": kind, "color": d.get("color", "#8ED8BE"), "kicker": esc(d["kicker"]), "h1": inline(d["h1"], lambda h: h), "lede": esc(d["lede"]),
                "crumbs": f'<nav class="crumbs" aria-label="{nav["breadcrumb"]}">' + '<span aria-hidden="true">/</span>'.join(crumbs) + "</nav>",
                "shape": "art" if picture else "wide", "picture": picture,
                "ctas": f'<div class="hero__ctas">{ctas}</div>' if ctas else "", "cover": cover_html, "listing": listing, "body": body, "gallery": gallery, "related": related,
                "facts": f'<div class="wrap"><dl class="c-facts c-facts--{len(d["facts"])}" aria-label="{td["facts"]}">{facts}</dl></div>' if facts else "",
                "jump": f'<nav aria-label="{td["toc"]}"><ul class="jump">{jumps}</ul></nav>' if kind == "page" and not ctas else "",
                "updated": d["updated"], "updated_h": fmt_date(d["updated"], lang), "cta_h": td["cta_h"], "cta": esc(d.get("cta", td["cta"])), "contact_href": contact,
            })
            page(lang, meta, main, {l: url(l, f"/{key}/") for l in LANGS}, schema, "page")


# ───────────────────────── blog ─────────────────────────
def load_posts():
    posts = {}
    for lang in LANGS:
        folder = ROOT / "prisma/seed/blog" / lang
        items = []
        for f in sorted(folder.glob("*.md")):
            meta, body = front_matter(f.read_text(encoding="utf-8"))
            slug = meta["slug"].rstrip("/").split("/")[-1]
            items.append({
                "file": f.name, "slug": slug, "title": meta["title"], "description": meta["meta_description"],
                "category": meta.get("category", ""), "cta": meta.get("cta", ""), "body": body,
                "date": meta["date"], "updated": meta.get("updated", meta["date"]), "service": meta.get("service", "services"), "keywords": [meta.get("target_keyword", "")] + meta.get("secondary_keywords", []),
                "cta_kind": "snapplyze" if "snapplyze" in meta.get("cta", "").lower() or "سنابلايز" in meta.get("cta", "") or "Snapplyze" in meta.get("cta", "") else "contact",
                "minutes": reading_minutes(body, lang),
            })
        items.sort(key=lambda p: p["file"], reverse=True)  # newest (highest number) first
        posts[lang] = items
    return posts


def fmt_date(d: str, lang: str) -> str:
    y, m, dd = d.split("-")
    months = I18N[lang]["months"]
    return f"{int(dd)} {months[int(m) - 1]} {y}"


def cover(slug: str) -> str:
    return f"/assets/blog/{slug}.webp" if (PUB / f"assets/blog/{slug}.webp").exists() else "/assets/blog/default.webp"


def card(lang, p, big=False, h="h3") -> str:
    t = I18N[lang]["blog"]
    href = url(lang, f"/blog/{p['slug']}/")
    cls = "post-card post-card--big" if big else "post-card"
    return f"""<article class="{cls}">
  <a class="post-card__link" href="{href}" aria-label="{esc(p['title'])}">
    <figure class="post-card__img"><img src="{cover(p['slug'])}" alt="" width="1600" height="900" loading="lazy" decoding="async"></figure>
    <div class="post-card__body">
      <p class="post-card__meta mono"><span>{esc(p['category'])}</span><span>{p['minutes']} {t['min']}</span></p>
      <{h} class="post-card__title">{esc(p['title'])}</{h}>
      <p class="post-card__desc">{esc(p['description'])}</p>
      <span class="post-card__more mono">{t['read']} <i aria-hidden="true">→</i></span>
    </div>
  </a>
</article>"""


def build_blog(posts):
    slugs = {lang: {p["slug"] for p in items} for lang, items in posts.items()}
    for lang, items in posts.items():
        t = I18N[lang]
        tb = t["blog"]

        link_map = make_link_map(lang, slugs[lang])

        # index
        cats = sorted({p["category"] for p in items})
        chips = "".join(f'<li><button type="button" class="chip" data-filter="{esc(c)}">{esc(c)}</button></li>' for c in cats)
        grid = "\n".join(card(lang, p, big=(i == 0), h="h2") for i, p in enumerate(items))
        main = render((SRC / "pages" / lang / "blog.html").read_text(encoding="utf-8"), {
            "t": t, "home": url(lang, "/"), "chips": chips, "grid": grid, "cta_h": t["doc"]["cta_h"], "cta": esc(t["doc"]["cta"]), "contact_href": t["paths"]["contact"]})
        alt = {l: url(l, "/blog/") for l in LANGS}
        meta = {"path": url(lang, "/blog/"), "title": tb["meta_title"], "description": tb["meta_description"], "body_class": "page-sub page-blog",
                "updated": max(p["updated"] for p in items)}
        schema = [org_ld(lang), site_ld(), webpage_ld(lang, meta, "CollectionPage"), {
            "@type": "Blog", "@id": SITE + url(lang, "/blog/") + "#blog", "url": SITE + url(lang, "/blog/"), "name": f"Aurora Tech: {tb['title']}", "inLanguage": lang, "publisher": {"@id": f"{SITE}/#org"},
            "blogPost": [{"@type": "BlogPosting", "headline": p["title"], "url": SITE + url(lang, f"/blog/{p['slug']}/"), "datePublished": p["date"]} for p in items],
        }, breadcrumb(lang, [(t["nav"]["home"], url(lang, "/")), (tb["title"], url(lang, "/blog/"))])]
        page(lang, meta, main, alt, schema, "page")
        build_feed(lang, items)

        # posts
        for i, p in enumerate(items):
            body_html, toc = markdown(p["body"], link_map)
            toc_html = "".join(f'<li><a href="#{sid}">{esc(h)}</a></li>' for sid, h in toc)
            others = [q for q in items if q is not p][:3]
            related = "\n".join(card(lang, q) for q in others)
            service = DOCS[lang][p["service"]]
            cta_href = t["paths"]["snapplyze"] if p["cta_kind"] == "snapplyze" else url(lang, "/contact/")
            cta_btn = tb["cta_snapplyze"] if p["cta_kind"] == "snapplyze" else tb["cta_contact"]
            path = url(lang, f"/blog/{p['slug']}/")
            share_url = esc(SITE + path)
            ctx = {
                "t": t, "home": url(lang, "/"), "blog_href": url(lang, "/blog/"),
                "title": esc(p["title"]), "description": esc(p["description"]), "category": esc(p["category"]),
                "minutes": p["minutes"], "date_iso": p["date"], "date_h": fmt_date(p["date"], lang),
                "cover": cover(p["slug"]), "body": body_html, "toc": toc_html,
                "cta_text": esc(p["cta"]), "cta_href": cta_href, "cta_btn": cta_btn, "related": related,
                "service_href": doc_url(lang, service), "service_name": esc(service["name"]), "service_color": service.get("color", "#8ED8BE"),
                "share_x": f"https://twitter.com/intent/tweet?url={share_url}&text={urllib.parse.quote(p['title'])}",
                "share_li": f"https://www.linkedin.com/sharing/share-offsite/?url={share_url}",
                "share_wa": f"https://wa.me/?text={share_url}",
            }
            main = render((SRC / "pages" / lang / "post.html").read_text(encoding="utf-8"), ctx)
            alt = {l: url(l, f"/blog/{p['slug']}/") for l in LANGS if p["slug"] in slugs[l]}
            og = f"/assets/blog/{p['slug']}-og.jpg" if (PUB / f"assets/blog/{p['slug']}-og.jpg").exists() else "/assets/blog/default-og.jpg"
            meta = {
                "path": path, "title": p["title"] + (" | Aurora Tech" if len(p["title"]) <= 54 else ""), "description": p["description"], "og_image": og, "updated": p["updated"],
                "og_type": "article", "og_title": p["title"], "og_alt": p["title"], "body_class": "page-sub page-post", "images": [SITE + cover(p["slug"])],
                "article": {"date": p["date"], "updated": p["updated"], "section": p["category"]},
            }
            schema = [org_ld(lang), site_ld(), webpage_ld(lang, meta), {
                "@type": "BlogPosting", "@id": f"{SITE + path}#article", "headline": p["title"], "description": p["description"], "inLanguage": lang, "url": SITE + path,
                "datePublished": p["date"], "dateModified": p["updated"], "mainEntityOfPage": {"@id": f"{SITE + path}#webpage"},
                "isPartOf": {"@id": SITE + url(lang, "/blog/") + "#blog"}, "image": [SITE + og, SITE + cover(p["slug"])],
                "articleSection": p["category"], "keywords": ", ".join(k for k in p["keywords"] if k),
                "author": {"@type": "Organization", "@id": f"{SITE}/#org", "name": "Aurora Tech", "url": f"{SITE}/about/"}, "publisher": ORG,
                "wordCount": len(re.findall(r"[\w؀-ۿ]+", p["body"])),
            }, breadcrumb(lang, [(t["nav"]["home"], url(lang, "/")), (tb["title"], url(lang, "/blog/")), (p["title"], path)])]
            page(lang, meta, main, alt, schema, "page")


def build_feed(lang, items):
    """RSS, for feed readers and for search engines that use it to notice new articles."""
    tb = I18N[lang]["blog"]
    when = lambda d: format_datetime(datetime.fromisoformat(d).replace(tzinfo=timezone.utc))
    link = lambda p: SITE + url(lang, f"/blog/{p['slug']}/")
    rows = "".join(f"""
    <item>
      <title>{esc(p["title"])}</title>
      <link>{link(p)}</link>
      <guid isPermaLink="true">{link(p)}</guid>
      <pubDate>{when(p["date"])}</pubDate>
      <category>{esc(p["category"])}</category>
      <description>{esc(p["description"])}</description>
    </item>""" for p in items)
    (OUT / url(lang, "/blog/feed.xml").lstrip("/")).write_text(f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
  <channel>
    <title>{esc(tb["meta_title"])}</title>
    <link>{SITE + url(lang, "/blog/")}</link>
    <description>{esc(tb["meta_description"])}</description>
    <language>{lang}</language>
    <lastBuildDate>{when(max(p["updated"] for p in items))}</lastBuildDate>
    <atom:link href="{SITE + url(lang, "/blog/feed.xml")}" rel="self" type="application/rss+xml"/>{rows}
  </channel>
</rss>
""", encoding="utf-8", newline="\n")


# ───────────────────────── static pages ─────────────────────────
def build_pages(posts):
    for lang in LANGS:
        for f in sorted((SRC / "pages" / lang).glob("*.html")):
            if f.stem in ("blog", "post"):
                continue
            text = f.read_text(encoding="utf-8")
            m = re.match(r"^<!--page\s*(\{.*?\})\s*-->\s*(.*)$", text, re.S)
            if not m:
                raise ValueError(f"{f}: missing <!--page --> header")
            meta = json.loads(m.group(1))
            main = m.group(2)
            meta["path"] = url(lang, meta["path"]) if not meta["path"].endswith(".html") else (LANGS[lang]["prefix"] + meta["path"])
            alternates = {l: url(l, json.loads(re.match(r"^<!--page\s*(\{.*?\})", (SRC / "pages" / l / f.name).read_text(encoding="utf-8"), re.S).group(1))["path"])
                          for l in LANGS if (SRC / "pages" / l / f.name).exists()} if not meta.get("noindex") else {}
            if f.stem == "home":
                meta["latest_posts"] = "\n".join(card(lang, p) for p in posts[lang][:3])
            t = I18N[lang]
            schema = [org_ld(lang, full=f.stem == "home")]
            if not meta.get("noindex"):
                schema += [site_ld(), webpage_ld(lang, meta, "ContactPage" if f.stem == "contact" else "WebPage", about=ORG)]
                if f.stem == "home":
                    schema.append(snapplyze_ld(lang))
                else:
                    schema.append(breadcrumb(lang, [(t["nav"]["home"], url(lang, "/")), (t["nav"][f.stem], meta["path"])]))
            page(lang, meta, main, alternates, schema, meta.get("entry", "page"))


# "*" already lets everyone in. The names are listed so that the choice is visible and easy to change:
# move one into its own group with "Disallow: /" to keep it out.
ROBOTS = """# Search engines and AI assistants are welcome here.
User-agent: *
# answers with a link back (ChatGPT, Perplexity, Claude, Copilot)
User-agent: OAI-SearchBot
User-agent: ChatGPT-User
User-agent: PerplexityBot
User-agent: Claude-SearchBot
User-agent: Claude-User
User-agent: Bingbot
# model training and grounding
User-agent: GPTBot
User-agent: ClaudeBot
User-agent: Google-Extended
User-agent: Applebot-Extended
Allow: /
Disallow: /api/
"""


def llms_txt(posts) -> str:
    """A plain list of the site's pages for AI tools that look for /llms.txt (Google ignores it)."""
    out = ["# Aurora Tech", "", f"> {I18N['en']['org_description']}", "",
           "Contact: info@auroratech.me, +20 103 357 3845 (phone and WhatsApp). Replies within one business day. Works in Arabic and English."]
    line = lambda lang, d: f"- [{d['name']}]({SITE + doc_url(lang, d)}): {d['card']}"
    heads = {"en": ("Services", "Product and projects", "Company", "Articles"), "ar": ("الخدمات", "المنتج والمشاريع", "الشركة", "المقالات")}
    for lang, (a, b, c, e) in heads.items():
        out += ["", f"## {a}", "", *[line(lang, d) for d in of_kind(lang, "service")]]
        out += ["", f"## {b}", "", *[line(lang, d) for d in of_kind(lang, "product", "work")]]
        out += ["", f"## {c}", "", *[line(lang, DOCS[lang][k]) for k in ("about", "faq")], f"- [{I18N[lang]['nav']['contact']}]({SITE + url(lang, '/contact/')})"]
        out += ["", f"## {e}", "", *[f"- [{p['title']}]({SITE + url(lang, '/blog/' + p['slug'] + '/')}): {p['description']}" for p in posts[lang]]]
    return "\n".join(out) + "\n"


def build_meta_files(posts):
    # sitemap with hreflang alternates
    rows = []
    for e in sitemap:
        alts = "".join(f'\n    <xhtml:link rel="alternate" hreflang="{LANGS[l]["hreflang"]}" href="{SITE + p}"/>' for l, p in e["alternates"].items())
        if "en" in e["alternates"]:
            alts += f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{SITE + e["alternates"]["en"]}"/>'
        pics = "".join(f"\n    <image:image><image:loc>{i}</image:loc></image:image>" for i in e["images"])
        # lastmod is the day the text last changed ("updated" on each page), not the day of the build
        rows.append(f"  <url>\n    <loc>{e['loc']}</loc>\n    <lastmod>{e['updated']}</lastmod>{alts}{pics}\n  </url>")
    (OUT / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml" xmlns:image="http://www.google.com/schemas/sitemap-image/1.1">\n'
        + "\n".join(rows) + "\n</urlset>\n", encoding="utf-8", newline="\n")
    (OUT / "robots.txt").write_text(ROBOTS + f"\nSitemap: {SITE}/sitemap.xml\n", encoding="utf-8", newline="\n")
    (OUT / f"{INDEXNOW_KEY}.txt").write_text(INDEXNOW_KEY, encoding="utf-8")
    (OUT / "llms.txt").write_text(llms_txt(posts), encoding="utf-8", newline="\n")
    (OUT / "site.webmanifest").write_text(json.dumps({
        "name": "Aurora Tech", "short_name": "Aurora Tech", "start_url": "/", "display": "standalone",
        "background_color": "#02060c", "theme_color": "#02060c",
        "icons": [{"src": "/assets/brand/icon-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "/assets/brand/icon-512.png", "sizes": "512x512", "type": "image/png"},
                  {"src": "/assets/brand/mark.svg", "sizes": "any", "type": "image/svg+xml"}],
    }, indent=2) + "\n", encoding="utf-8", newline="\n")


def copy_static():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    for name in STATIC:
        src = PUB / name
        if src.is_dir():
            shutil.copytree(src, OUT / name)
        elif src.exists():
            shutil.copy2(src, OUT / name)


def main():
    copy_static()
    load_docs()
    posts = load_posts()
    build_pages(posts)
    build_docs(posts)
    build_blog(posts)
    build_meta_files(posts)
    if "-v" in sys.argv:
        for p in written:
            print("wrote", p.relative_to(ROOT))
    print(f"dist/: {len(written)} pages, sitemap with {len(sitemap)} urls")


if __name__ == "__main__":
    sys.exit(main())
