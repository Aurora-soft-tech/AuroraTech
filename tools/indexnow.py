"""Tell Bing (and the assistants that search with it, such as Copilot), Yandex, Naver and Seznam that pages changed.

    python tools/indexnow.py           # shows what would be sent
    python tools/indexnow.py --send    # sends it

Run it after a deploy to https://auroratech.me, once the new pages are live. It sends only the public
addresses from the live sitemap. The key proves the site is ours: tools/build.py puts it at /<key>.txt.
Google doesn't take part; it reads the sitemap (add it once in Google Search Console).
"""
import json
import re
import sys
import urllib.request

from build import INDEXNOW_KEY, SITE


def get(url: str) -> str:
    with urllib.request.urlopen(url, timeout=20) as r:
        return r.read().decode("utf-8")


def main():
    pages = re.findall(r"<loc>([^<]+)</loc>", re.sub(r"<image:image>.*?</image:image>", "", get(f"{SITE}/sitemap.xml"), flags=re.S))
    pages = [p for p in pages if p.startswith(f"{SITE}/")]
    print(f"{len(pages)} pages in {SITE}/sitemap.xml")
    if "--send" not in sys.argv:
        print("Nothing sent. Add --send to submit them.")
        return
    if get(f"{SITE}/{INDEXNOW_KEY}.txt").strip() != INDEXNOW_KEY:
        sys.exit("The key file isn't live yet: deploy this version of the site first.")
    body = json.dumps({"host": SITE.split("//")[1], "key": INDEXNOW_KEY, "keyLocation": f"{SITE}/{INDEXNOW_KEY}.txt", "urlList": pages}).encode()
    req = urllib.request.Request("https://api.indexnow.org/indexnow", body, {"Content-Type": "application/json; charset=utf-8"})
    with urllib.request.urlopen(req, timeout=30) as r:
        print("Sent:", r.status, r.reason)


if __name__ == "__main__":
    main()
