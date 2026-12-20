"""Image pipeline: converts source images to web-ready WebP (and the icon set).

    python tools/images.py

- assets/work/**/*.{png,jpg,jpeg}  ->  same path .webp (max 1600px wide), originals removed
- design/blog-covers/*.png        ->  assets/blog/<name>.webp (1600w) + <name>-og.jpg (1200x630)
- design/favicon-source.png       ->  assets/brand/favicon-32.png, apple-touch-icon.png, icon-192.png, icon-512.png, /favicon.ico
"""
import pathlib
import sys

from PIL import Image

ROOT = pathlib.Path(__file__).resolve().parent.parent


def to_webp(src: pathlib.Path, dst: pathlib.Path, max_w=1600, quality=80):
    im = Image.open(src)
    im = im.convert("RGBA" if im.mode in ("RGBA", "LA", "P") else "RGB")
    if im.width > max_w:
        im = im.resize((max_w, round(im.height * max_w / im.width)), Image.LANCZOS)
    if im.mode == "RGBA" and im.getextrema()[3][0] == 255:
        im = im.convert("RGB")
    im.save(dst, "WEBP", quality=quality, method=6)
    return dst.stat().st_size


def cover_crop(im: Image.Image, w: int, h: int) -> Image.Image:
    r = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    x = (im.width - w) // 2
    y = (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def main():
    total_before = total_after = 0
    for src in sorted((ROOT / "public/assets/work").rglob("*")):
        if src.suffix.lower() not in (".png", ".jpg", ".jpeg"):
            continue
        dst = src.with_suffix(".webp")
        before = src.stat().st_size
        after = to_webp(src, dst)
        total_before += before
        total_after += after
        src.unlink()
        print(f"{src.relative_to(ROOT)}: {before // 1024}KB -> {after // 1024}KB")

    blog_src = ROOT / "design/blog-covers"
    if blog_src.exists():
        for src in sorted(blog_src.glob("*.png")):
            out = ROOT / "public/assets/blog" / (src.stem + ".webp")
            to_webp(src, out, max_w=1600, quality=82)
            og = cover_crop(Image.open(src).convert("RGB"), 1200, 630)
            og.save(ROOT / "public/assets/blog" / (src.stem + "-og.jpg"), "JPEG", quality=84, optimize=True, progressive=True)
            print("cover", src.stem, out.stat().st_size // 1024, "KB")

    fav = ROOT / "design/favicon-source.png"
    if fav.exists():
        im = Image.open(fav).convert("RGBA")
        for size, name in ((32, "favicon-32.png"), (180, "apple-touch-icon.png"), (192, "icon-192.png"), (512, "icon-512.png")):
            icon = im.resize((size, size), Image.LANCZOS)
            if name == "apple-touch-icon.png":  # iOS wants an opaque tile
                bg = Image.new("RGBA", (size, size), (2, 6, 12, 255))
                pad = round(size * 0.14)
                bg.alpha_composite(im.resize((size - 2 * pad, size - 2 * pad), Image.LANCZOS), (pad, pad))
                icon = bg.convert("RGB")
            icon.save(ROOT / "public/assets/brand" / name, optimize=True)
        # crawlers and feed readers still ask for /favicon.ico directly
        im.save(ROOT / "public/favicon.ico", sizes=[(16, 16), (32, 32), (48, 48)])
        print("icons written")

    if total_before:
        print(f"work screenshots: {total_before // 1024}KB -> {total_after // 1024}KB")


if __name__ == "__main__":
    sys.exit(main())
