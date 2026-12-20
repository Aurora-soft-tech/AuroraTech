"""The reference output of texts.py, components.py and icons.py, for scripts/oracle-check.ts to compare against.

    python3 tools/oracle_dump.py [out.json]      (stdout when no path is given)

Every .md under content/pages/{en,ar}/** and prisma/seed/{work,blog}/{en,ar}/*.md, plus the synthetic cases
below. Blog posts go through markdown(), the others through components.sections(). The link map and the doc
lookup are stubs, the same on both sides.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import components  # noqa: E402
import icons  # noqa: E402
from texts import front_matter, markdown  # noqa: E402

I18N = json.loads((ROOT / "site/i18n.json").read_text(encoding="utf-8"))

SYNTHETIC = [
    {"name": "empty", "mode": "markdown", "lang": "en", "text": ""},
    {"name": "inline", "mode": "markdown", "lang": "en", "text": (
        "## Inline bits\n\n"
        "See [the docs](https://example.com/a?b=1&c=2) and [ours](/services/ai/) and [gone](/blog/missing-post/).\n"
        "Use `npm run dev` or `a < b && c > \"d\"` in 'quotes'.\n\n"
        "*Italic*, (*in parens*), *spaced *not*, word*not*italic, **bold *nested* one**, a*b*c, *x*.\n"
        "**Bold.** then *تجربة*، و*عربي*؟ و كلمة*عربي*كلمة.\n\n"
        "- :chat: **Title.** text with [a link](/work/uplo/)\n"
        "  continued line\n"
        "- second\n"
        "1. one\n"
        "2) two\n"
        "١. arabic digit\n\n"
        "> quote one\n"
        ">> quote two\n\n"
        "---\n\n"
        "***\n\n"
        "# Skipped h1\n\n"
        "## Inline bits\n\n"
        "## ***\n\n"
        "## \u0645\u064e\u0631\u0652\u062d\u064e\u0628\u064b\u0627 \u060c \u0628\u0643\u0645 \u061f \u0661\u0662\u0663 \u0640 end\n\n"
        "## A very long heading that keeps going well past the sixty character limit for ids\n\n"
        "#### Level four with trailing spaces   \n\n"
        "##### five is a paragraph\n\n"
        "Text\u00a0with\u3000odd\x1cspaces\ufeff and\x85more\n"
    )},
    {"name": "table-marks", "mode": "sections", "lang": "en", "kind": "service", "text": (
        "## Compare\n\nIntro.\n\n"
        "| | **Us** | Them |\n|---|---|---|\n"
        "| Support | Yes, always | No |\n| Price | Yes | No, never |\n| Yesterday | Nope | Noted |\n| [Link](/faq/) | `x` | y |\n\n"
        "After note.\n"
    )},
    {"name": "table-marks-ar", "mode": "sections", "lang": "ar", "kind": "service", "text": (
        "## مقارنة\n\n"
        "| | نحن | هم |\n|---|---|---|\n"
        "| الدعم | نعم، دائمًا | لا |\n| السعر | نعم | لا، أبدًا |\n| لاحقًا | نعمة | لامع |\n"
    )},
    {"name": "components-mix", "mode": "sections", "lang": "en", "kind": "page", "text": (
        "## Pairs\n\n**Fast:** we ship weekly.\n\n**Honest:** we say no.\n\n"
        "## Text only\n\nJust words.\n\n> And a quote.\n\n"
        "## Picker\n\n| If you need | Go to |\n|---|---|\n| An app | [Mobile](/services/mobile-apps/) |\n| A site | [Web](/services/web-development/) |\n\n"
        "## Steps\n\n1. **Talk.** we listen\n2. [Plan](/faq/): we write it down\n3. plain step\n\n"
        "## Built\n\n- [Uplo](/work/uplo/), a thing.\n- [Snapplyze](/snapplyze/): ours\n- **Other**, no page\n\n"
        "## Cards\n\n- :bot: **One.** first\n- :chat: **Two**: second\n\n"
        "## Rows\n\n- :bot: **Three.** third\n\n"
        "## Chips\n\n- OpenAI\n- Claude\n\n"
        "## Checks\n\n- This one is a much longer sentence than chips allow.\n- short\n\n"
        "## Questions\n\nBefore.\n\n### Why?\n\nBecause.\n\n### How?\n\n- a\n- b\n\n#### Deeper\n\nok\n\n"
        "## More questions\n\n### Again?\n\nYes.\n"
    )},
    {"name": "work-rows", "mode": "sections", "lang": "ar", "kind": "work", "text": (
        "## الميزات\n\n- :bot: **أولًا.** نص\n- **ثانيًا**، نص آخر\n\n## الخطوات\n\n1. خطوة\n"
    )},
    {"name": "front-matter", "mode": "markdown", "lang": "en", "text": (
        "---  \n\ntitle: \"Quoted: with colon\"\nsecondary_keywords: [a, 'b', \"c\" , , ]\nempty: []\nnokey\n  spaced key :  v  \n"
        "alt 1: first\ntitle: again\n---\n\n## Body\n\nText\n"
    )},
    {"name": "no-front-matter", "mode": "markdown", "lang": "en", "text": "Just text\n---\nnot front matter\n"},
    {"name": "crlf", "mode": "markdown", "lang": "en", "text": "---\r\nkind: page\r\n---\r\n## Head\r\n\r\nLine\r\n"},
    {"name": "not-a-page", "mode": "sections", "lang": "en", "kind": "page", "text": "Intro first\n\n## Then\n"},
]


def link_map_for(lang):
    def link_map(href):
        if href.startswith("/blog/missing"):
            return None
        if lang == "ar" and href.startswith("/"):
            return "/ar" + href
        return href
    return link_map


def doc(href):
    m = re.match(r"^/(work|services)/([^/]+)/$", href)
    if m:
        kind = "work" if m[1] == "work" else "service"
        return {"key": f"{m[1]}/{m[2]}", "kind": kind, "shots": f"/assets/work/{m[2]}", "color": "#123456"}
    if href == "/snapplyze/":
        return {"key": "snapplyze", "kind": "product", "shots": "/assets/work/snapplyze", "color": "#123456"}
    return None


def run(name, mode, lang, text, kind=None):
    rec = {"file": name}
    try:
        meta, body = front_matter(text)
        rec["meta"] = meta
        link_map = link_map_for(lang)
        if mode == "markdown":
            html, toc = markdown(body, link_map)
            shown = []
        else:
            page = components.Page(kind or meta.get("kind", ""), link_map, doc, I18N[lang]["doc"])
            html, toc, shown = components.sections(body, page)
        rec.update(html=html, toc=[list(t) for t in toc], shown=sorted(shown))
    except Exception as e:  # the port must fail the same way
        rec["error"] = str(e)
    return rec


def files():
    found = []
    for lang in ("en", "ar"):
        found += sorted((ROOT / "content/pages" / lang).rglob("*.md"))
        found += sorted((ROOT / "prisma/seed/work" / lang).glob("*.md"))
        found += sorted((ROOT / "prisma/seed/blog" / lang).glob("*.md"))
    return found


def main():
    records = []
    for f in files():
        rel = f.relative_to(ROOT).as_posix()
        lang = rel.split("/")[2] if rel.startswith("content/") else rel.split("/")[3]
        mode = "markdown" if "/blog/" in rel else "sections"
        records.append(run(rel, mode, lang, f.read_text(encoding="utf-8")))
    synthetic = []
    for case in SYNTHETIC:
        rec = run("synthetic:" + case["name"], case["mode"], case["lang"], case["text"], case.get("kind"))
        synthetic.append({**case, **rec})
    out = {
        "files": records,
        "synthetic": synthetic,
        "icons": {name: icons.icon(name) for name in icons.PATHS} | {"chat (cls)": icons.icon("chat", "x y")},
    }
    data = json.dumps(out, ensure_ascii=False, indent=1)
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(data, encoding="utf-8")
    else:
        sys.stdout.write(data)


if __name__ == "__main__":
    main()
