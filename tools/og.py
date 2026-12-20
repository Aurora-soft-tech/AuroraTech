"""Share pictures (1200×630): what WhatsApp, LinkedIn, Facebook and X show next to a link.

    python tools/og.py            # all of them
    python tools/og.py services   # only names that contain "services"

Needs Pillow and an installed Chrome. Texts come from content/pages/ (name, card, kicker), the
background is design/og-aurora.jpg, projects show their cover from assets/work/. Writes
  assets/og/<page>-<lang>.jpg   home, services, about …
  assets/og/<page>.jpg          one for both languages: projects and Snapplyze
"""
import concurrent.futures
import html
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile

from PIL import Image

import build

ROOT = build.ROOT
OUT = ROOT / "public/assets/og"
CHROME = next((p for p in (
    os.environ.get("CHROME", ""),
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    shutil.which("google-chrome") or "", shutil.which("chromium") or "") if p and pathlib.Path(p).exists()), None)

CSS = """
* { box-sizing: border-box; margin: 0 }
body { width: 1200px; height: 630px; overflow: hidden; background: #02060c; color: #eef3f0; position: relative }
.bg { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: cover }
.veil { position: absolute; inset: 0; background: linear-gradient(to top, rgba(2,6,12,.96) 12%, rgba(2,6,12,.62) 52%, rgba(2,6,12,.12)) }
.text { position: absolute; inset-block: 60px 58px; inset-inline-start: 68px; width: 1000px; display: flex; flex-direction: column }
.brand { display: flex; align-items: center; gap: 16px; font: 500 30px 'Bodoni Moda', serif; direction: ltr; align-self: flex-start }
.brand img { height: 46px } .brand em { color: #8ed8be }
[dir=rtl] .brand { align-self: flex-start }
.k { margin-top: auto; font: 400 20px 'IBM Plex Mono', monospace; letter-spacing: .14em; text-transform: uppercase; color: #8ed8be }
h1 { font: 400 92px/1.04 'Bodoni Moda', serif; letter-spacing: -.015em; margin: 18px 0 20px; text-wrap: balance }
p { font: 400 30px/1.42 'Instrument Sans', sans-serif; color: rgba(238,243,240,.86); text-wrap: pretty }
[lang=ar] .k { font: 500 25px 'IBM Plex Sans Arabic', sans-serif; letter-spacing: 0 }
[lang=ar] h1 { font: 700 88px/1.32 'Amiri', serif; letter-spacing: 0; margin: 8px 0 12px }
[lang=ar] p { font: 400 30px/1.65 'IBM Plex Sans Arabic', sans-serif }
h1 em { background: linear-gradient(90deg, #8ed8be, #4fd1c5 25%, #7ba4f0 50%, #b49be6 75%, #f0789e); -webkit-background-clip: text; color: transparent; padding-inline-end: .08em }
[lang=ar] h1 em { font-style: normal }
.line { position: absolute; inset-inline: 0; bottom: 0; height: 5px; background: linear-gradient(90deg, #8ed8be, #4fd1c5 25%, #7ba4f0 50%, #b49be6 75%, #f0789e) }
/* projects: the screenshot runs off the right edge */
.shot { position: absolute; left: 560px; top: 88px; width: 860px; border-radius: 18px; border: 1px solid rgba(238,243,240,.22); box-shadow: 0 40px 120px #000 }
.project .text { width: 450px } .project h1 { font-size: 72px } .project p { font-size: 26px }
.project .veil { background: linear-gradient(to top, rgba(2,6,12,.9), rgba(2,6,12,.45)) }
"""
FONTS = ("https://fonts.googleapis.com/css2?family=Amiri:wght@700&family=Bodoni+Moda:ital,opsz,wght@0,6..96,400..500;1,6..96,400..500"
         "&family=IBM+Plex+Mono&family=IBM+Plex+Sans+Arabic:wght@400;500&family=Instrument+Sans&display=block")


def card(lang, kicker, title, text, shot=""):
    e = html.escape
    uri = lambda p: (ROOT / p).as_uri()
    return f"""<!doctype html><html lang="{lang}" dir="{'rtl' if lang == 'ar' else 'ltr'}"><meta charset="utf-8"><link rel="stylesheet" href="{e(FONTS)}"><style>{CSS}</style>
<body class="{'project' if shot else ''}"><img class="bg" src="{uri('design/og-aurora.jpg')}"><div class="veil"></div>{f'<img class="shot" src="{uri(shot)}">' if shot else ''}
<div class="text"><div class="brand"><img src="{uri('public/assets/brand/mark.svg')}"><span>Aurora <em>Tech</em></span></div>
<div class="k">{e(kicker)}</div><h1>{title}</h1><p>{e(text)}</p></div><div class="line"></div></body></html>"""


def jobs():
    build.load_docs()
    yield "home-en", card("en", "AI & software studio · Egypt", "We weave <em>intelligence</em> into everything you build.", "Websites, mobile apps, AI systems and digital marketing.")
    yield "home-ar", card("ar", "شركة برمجيات وذكاء اصطناعي من مصر", "نبني <em>بذكاء</em> كل ما يحتاجه عملك لينمو.", "مواقع وتطبيقات موبايل وحلول ذكاء اصطناعي وتسويق رقمي.")
    for lang in build.LANGS:
        for key, d in build.DOCS[lang].items():
            name = key.replace("/", "-")
            if d["kind"] in ("work", "product"):
                if lang == "en":
                    yield name, card("en", "Case study" if d["kind"] == "work" else "14-day free trial", html.escape(d["name"]), d["card"], "public" + d["shots"] + "/cover.webp")
            elif key != "privacy":
                title = build.inline(d["h1"], lambda h: h) if d["kind"] == "index" else html.escape(d["name"])
                yield f"{name}-{lang}", card(lang, d["kicker"], title, d["card"])


def shoot(job):
    name, page = job
    with tempfile.TemporaryDirectory(prefix="aurora-og-") as tmp:
        tmp = pathlib.Path(tmp)
        (tmp / "card.html").write_text(page, encoding="utf-8")
        subprocess.run([CHROME, "--headless=new", f"--user-data-dir={tmp / 'profile'}", "--no-first-run", "--hide-scrollbars", "--allow-file-access-from-files",
                        "--window-size=1200,630", "--virtual-time-budget=8000", f"--screenshot={tmp / 'card.png'}", (tmp / "card.html").as_uri()],
                       check=True, timeout=90, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        with Image.open(tmp / "card.png") as im:
            im.convert("RGB").crop((0, 0, 1200, 630)).save(OUT / f"{name}.jpg", "JPEG", quality=84, optimize=True, progressive=True)
    return name


def main():
    if not CHROME:
        sys.exit("Chrome not found: set the CHROME environment variable to its path")
    OUT.mkdir(parents=True, exist_ok=True)
    wanted = [j for j in jobs() if len(sys.argv) < 2 or sys.argv[1] in j[0]]
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        for name in pool.map(shoot, wanted):
            print(f"assets/og/{name}.jpg", (OUT / f"{name}.jpg").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
