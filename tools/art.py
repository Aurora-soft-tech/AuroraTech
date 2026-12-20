"""The line illustrations of the inner pages: light threads that turn into the thing the page is about.

    python tools/art.py            # all of them
    python tools/art.py cloud      # only names that contain "cloud"

Writes assets/art/<name>.svg (600×500, no text, so one file serves both languages; Arabic pages mirror
them). The files are still pictures; js/ui/drawing.js lets light run along the threads in #lights.
Service pages use their own colour from content/pages. Standard library only.
"""
import math
import pathlib
import random
import sys

import build

OUT = build.ROOT / "public/assets/art"
W, H = 600, 500
MINT, TEAL, BLUE, VIOLET, ROSE, BRASS, IVORY = "#8ed8be", "#4fd1c5", "#7ba4f0", "#b49be6", "#f0789e", "#d9c79e", "#eef3f0"


# ───────────── drawing helpers ─────────────
def n(v) -> str:
    return f"{v:.1f}".rstrip("0").rstrip(".") if v % 1 else str(int(v))


def curve(x0, y0, x1, y1, k=0.5) -> str:
    """A thread between two points that leaves and arrives horizontally."""
    d = (x1 - x0) * k
    return f"M{n(x0)} {n(y0)}C{n(x0 + d)} {n(y0)} {n(x1 - d)} {n(y1)} {n(x1)} {n(y1)}"


def path(d, color=IVORY, w=1.2, o=1.0, fill="none", extra="") -> str:
    d = d if isinstance(d, str) else "".join(d)
    op = f' opacity="{n(o) if o >= 0.1 else round(o, 2)}"' if o < 1 else ""
    return f'<path d="{d}" fill="{fill}" stroke="{color}" stroke-width="{n(w)}"{op}{extra}/>'


def lines(ds, colors, w=1.2, o=0.8) -> str:
    """Many threads, grouped by colour so the file stays small."""
    groups: dict[str, list[str]] = {}
    for i, d in enumerate(ds):
        groups.setdefault(colors[i % len(colors)], []).append(d)
    return "".join(path(v, c, w, o) for c, v in groups.items())


def glow(d, color, w=2.0) -> str:
    """One bright thread: two wide faint strokes under a thin one."""
    return path(d, color, w * 6, 0.07) + path(d, color, w * 3, 0.16) + path(d, color, w)


def pulse(ds, color, w=2.2, dur=4.5) -> str:
    """Threads that a light runs along. They stay hidden in the picture: js/ui/drawing.js reads them and draws the light."""
    out = ""
    for i, d in enumerate(ds):
        out += f'<path data-every="{n(dur + i % 3 * 0.7)}" data-from="{i / max(1, len(ds)):.2f}" d="{d}" stroke="{color}" stroke-width="{n(w)}"/>'
    return f'<g id="lights" display="none">{out}</g>'


def panel(x, y, w, h, r=14, stroke=IVORY, so=0.26, extra="") -> str:
    return f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" rx="{n(r)}" fill="url(#s)" stroke="{stroke}" stroke-opacity="{so}" stroke-width="1.2"{extra}/>'


def bar(x, y, w, h=6, color=IVORY, o=0.3) -> str:
    return f'<rect x="{n(x)}" y="{n(y)}" width="{n(w)}" height="{n(h)}" rx="{n(h / 2)}" fill="{color}" opacity="{o}"/>'


def dot(x, y, r, color, o=1.0) -> str:
    return f'<circle cx="{n(x)}" cy="{n(y)}" r="{n(r)}" fill="{color}"' + (f' opacity="{o}"' if o < 1 else "") + "/>"


def light(x, y, r, color) -> str:
    return dot(x, y, r * 4, color, 0.08) + dot(x, y, r * 2.1, color, 0.2) + dot(x, y, r, color)


def spread(a, b, count) -> list[float]:
    return [a + (b - a) * i / (count - 1) for i in range(count)] if count > 1 else [(a + b) / 2]


def offsets(points, dists) -> list[str]:
    """Parallel copies of a line, each a little further to the side: a ribbon of threads."""
    out = []
    for dist in dists:
        pts = []
        for i, (x, y) in enumerate(points):
            (x0, y0), (x1, y1) = points[max(0, i - 1)], points[min(len(points) - 1, i + 1)]
            length = math.hypot(x1 - x0, y1 - y0) or 1
            pts.append((x - (y1 - y0) / length * dist, y + (x1 - x0) / length * dist))
        out.append("M" + "L".join(f"{n(x)} {n(y)}" for x, y in pts))
    return out


def bezier(p, steps=26) -> list[tuple[float, float]]:
    """Points along a chain of cubic curves: [start, (c1, c2, end), (c1, c2, end) …]."""
    at, pts = p[0], [p[0]]
    for c1, c2, end in p[1:]:
        for i in range(1, steps + 1):
            t = i / steps
            u = 1 - t
            pts.append(tuple(u ** 3 * at[k] + 3 * u * u * t * c1[k] + 3 * u * t * t * c2[k] + t ** 3 * end[k] for k in (0, 1)))
        at = end
    return pts


def svg(body, color) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" fill="none" stroke-linecap="round" stroke-linejoin="round">'
            '<defs><linearGradient id="s" x1="0" y1="0" x2="0.4" y2="1"><stop stop-color="#13263a"/><stop offset="1" stop-color="#08131f"/></linearGradient>'
            f'<linearGradient id="c" x1="0" y1="0" x2="1" y2="0"><stop stop-color="{color}" stop-opacity="0"/><stop offset="0.35" stop-color="{color}"/></linearGradient></defs>'
            + body + "</svg>")


# ───────────── the pictures ─────────────
def ai(c):
    """Documents → one ring → a short answer in a chat."""
    out, into, ends = "", [], []
    cx, cy = 292, 250
    for k, y in enumerate((70, 205, 340)):
        into += [curve(132, yy, cx, cy + (i + k * 7 - 10) * 3.4, 0.55) for i, yy in enumerate(spread(y + 16, y + 74, 7))]
    out += lines(into, [c, TEAL, BLUE, VIOLET], 1.15, 0.6)
    for k, y in enumerate((70, 205, 340)):
        out += panel(18, y, 114, 90, 10) + bar(34, y + 18, 46, 7, c, 0.8) + "".join(bar(34, y + 36 + i * 13, (80, 68, 52)[(i + k) % 3], 5) for i in range(3))
    ends = [curve(cx, cy + (i - 4) * 6, 420, 226 + i * 17, 0.5) for i in range(9)]
    out += lines(ends, [c], 1.5, 0.9)
    out += panel(398, 96, 172, 62, 18, so=0.3) + bar(418, 116, 118, 7, IVORY, 0.55) + bar(418, 133, 76, 7, IVORY, 0.35)
    out += panel(400, 196, 184, 198, 20, c, 0.75)
    out += "".join(path(f"M420 {226 + i * 17}h{(144, 128, 140, 96, 0, 136, 144, 112, 0)[i]}", c, 3 if i in (0,) else 2.2, 0.95 if i < 4 else 0.5) for i in range(9) if i not in (4, 8))
    out += "".join(panel(420 + i * 50, 364, 42, 16, 8, c, 0.5) for i in range(3))
    for i, (rx, ry) in enumerate(((30, 104), (24, 88), (36, 120))):
        out += f'<ellipse cx="{cx}" cy="{cy}" rx="{rx}" ry="{ry}" stroke="{(IVORY, c, c)[i]}" stroke-width="{(2.6, 1.2, 1)[i]}" opacity="{(1, 0.7, 0.35)[i]}"/>'
    return out + light(cx, cy - 104, 4, IVORY) + pulse(into[3:20:4], IVORY) + pulse(ends[1:8:3], IVORY, 2.4, 2.6)


def web(c):
    """Threads run in from the side and become the rows of a web page."""
    x0, y0, w, h = 168, 62, 412, 376
    rows = spread(y0 + 78, y0 + h - 26, 40)
    into = [curve(0, 40 + i * 10.6, x0, r, 0.6) for i, r in enumerate(rows)]
    out = lines(into, [c, BLUE, TEAL, VIOLET], 1.1, 0.55) + panel(x0, y0, w, h, 16, c, 0.6)
    out += "".join(dot(x0 + 20 + i * 14, y0 + 19, 3.6, IVORY, 0.45) for i in range(3)) + panel(x0 + 78, y0 + 10, 210, 18, 9, so=0.18) + path(f"M{x0} {y0 + 38}h{w}", IVORY, 1, 0.2)
    out += bar(x0 + 22, y0 + 54, 34, 7, c, 0.9) + "".join(bar(x0 + w - 150 + i * 34, y0 + 55, 22, 5) for i in range(3)) + bar(x0 + w - 44, y0 + 50, 26, 14, c, 0.8)
    out += bar(x0 + 22, y0 + 92, 146, 15, IVORY, 0.85) + bar(x0 + 22, y0 + 115, 108, 15, IVORY, 0.85) + bar(x0 + 22, y0 + 144, 136, 5) + bar(x0 + 22, y0 + 156, 118, 5) + bar(x0 + 22, y0 + 176, 64, 20, c, 1)
    # the picture: a hill and a sun made of threads
    px, py, pw, ph = x0 + 196, y0 + 84, 194, 122
    out += panel(px, py, pw, ph, 10, so=0.2)
    hatch = []
    for i in range(1, 20):
        y = py + i * 6
        left, right = px + 8, px + pw - 8
        top = py + 46
        if y > top:
            span = (y - top) * 1.5
            hatch.append(f"M{n(max(left, px + 70 - span))} {n(y)}H{n(min(right, px + 70 + span * 1.25))}")
        r = 22
        if abs(y - (py + 38)) < r:
            half = math.sqrt(r * r - (y - (py + 38)) ** 2)
            hatch.append(f"M{n(px + 142 - half)} {n(y)}H{n(px + 142 + half)}")
    out += lines(hatch, [c, TEAL], 2.1, 0.9)
    for k in range(3):
        bx = x0 + 22 + k * 126
        out += panel(bx, y0 + 226, 116, 124, 10, so=0.2) + lines([f"M{n(bx + 10)} {n(y0 + 240 + i * 6)}h96" for i in range(9)], [(c, VIOLET, TEAL)[k]], 1.8, 0.75)
        out += bar(bx + 10, y0 + 306, 66, 7, IVORY, 0.7) + bar(bx + 10, y0 + 321, 92, 5) + bar(bx + 10, y0 + 332, 70, 5)
    return out + pulse(into[4:38:7], IVORY)


def mobile(c):
    """Two phones hanging in the threads: a booking calendar in front, a message list behind."""
    def phone(inner, x, y, turn):
        return f'<g transform="translate({x} {y}) rotate({turn})">{panel(0, 0, 178, 356, 26, c, 0.75)}<rect x="8" y="8" width="162" height="340" rx="20" stroke="{IVORY}" stroke-opacity="0.12"/>{bar(66, 18, 46, 8, "#02060c", 1)}{inner}</g>'
    back = bar(24, 46, 70, 10, IVORY, 0.8)
    for i in range(5):
        back += dot(36, 92 + i * 48, 12, (c, VIOLET, TEAL, BLUE, ROSE)[i], 0.75) + bar(58, 83 + i * 48, (72, 58, 80, 64, 70)[i], 6, IVORY, 0.6) + bar(58, 96 + i * 48, (94, 84, 76, 90, 60)[i], 5, IVORY, 0.25)
    front = bar(22, 44, 84, 12, IVORY, 0.9) + bar(22, 64, 58, 6)
    for r in range(5):
        for k in range(6):
            x, y = 31 + k * 23.4, 98 + r * 25
            front += light(x, y, 8.5, c) if (r, k) == (2, 3) else dot(x, y, 3.2, IVORY, 0.6 if (r * 6 + k) % 5 else 0.25)
    front += panel(18, 226, 142, 48, 12, so=0.2) + dot(40, 250, 11, c, 0.8) + bar(60, 241, 74, 6, IVORY, 0.65) + bar(60, 254, 52, 5) + f'<rect x="18" y="290" width="142" height="40" rx="20" fill="{c}"/>' + bar(58, 307, 62, 6, "#04121a", 0.8)
    under = [curve(0, 60 + i * 11, 600, 110 + i * 8.6, 0.5) for i in range(34)]
    over = [curve(0, 120 + i * 16, 340, 210 + i * 9, 0.6) for i in range(14)]
    return (lines(under, [c, TEAL, BLUE, VIOLET], 1.05, 0.42) + phone(back, 108, 84, -8) + lines(over[:5], [c], 1.1, 0.5) + phone(front, 320, 56, 6)
            + panel(402, 24, 172, 52, 16, c, 0.8) + dot(428, 50, 11, c) + bar(448, 40, 92, 6, IVORY, 0.8) + bar(448, 54, 66, 5) + pulse(under[3:34:8], IVORY))


def design(c):
    """A curve on a drawing board, its handles, and the parts kit beneath it."""
    out = lines([curve(0, 70 + i * 13, 96, 92 + i * 11, 0.5) for i in range(26)], [c, VIOLET, TEAL], 1.05, 0.45)
    out += panel(96, 52, 474, 298, 10, c, 0.55) + path("".join(f"M{96 + i * 39.5} 52v298" for i in range(1, 12)) + "".join(f"M96 {52 + i * 37.2:.1f}h474" for i in range(1, 8)), IVORY, 0.8, 0.07)
    out += "".join(f'<rect x="{x - 5}" y="{y - 5}" width="10" height="10" rx="2" fill="#08131f" stroke="{c}" stroke-width="1.6"/>' for x in (96, 570) for y in (52, 350))
    spine = bezier([(150, 290), ((215, 60), (300, 60), (333, 200)), ((366, 340), (450, 340), (516, 112))], 24)
    ribbon = offsets(spine, spread(-27, 27, 13))
    out += lines(ribbon, [ROSE, VIOLET, c, BLUE, TEAL], 1.9, 0.9)
    for a, b in (((150, 290), (205, 96)), ((333, 200), (296, 92)), ((333, 200), (370, 308)), ((516, 112), (456, 300))):
        out += path(f"M{a[0]} {a[1]}L{b[0]} {b[1]}", IVORY, 1.2, 0.55) + dot(*b, 5, IVORY)
    out += "".join(f'<rect x="{x - 6}" y="{y - 6}" width="12" height="12" rx="2" fill="{IVORY}"/>' for x, y in ((150, 290), (333, 200), (516, 112)))
    out += panel(40, 378, 168, 76, 16) + "".join(dot(68 + i * 28, 416, 11, k) for i, k in enumerate((ROSE, VIOLET, BLUE, TEAL, MINT)))
    out += panel(224, 378, 150, 76, 16) + f'<rect x="244" y="402" width="50" height="28" rx="14" fill="{c}"/>' + dot(280, 416, 10, "#08131f") + f'<rect x="306" y="402" width="50" height="28" rx="14" stroke="{IVORY}" stroke-opacity="0.4"/>' + dot(320, 416, 9, IVORY, 0.5)
    out += panel(390, 378, 180, 76, 16) + path("M412 416h136", IVORY, 3, 0.25) + path("M412 416h82", c, 3) + light(494, 416, 8, c)
    return out + path("M541 262l8 34 8-13 14-4z", "#08131f", 1.6, 1, IVORY) + pulse(ribbon[2:12:4], IVORY)


def marketing(c):
    """A search, its first result, and a fan of threads that keeps climbing."""
    fan = []
    for i in range(30):
        top = 34 + i * 12.5
        fan.append(f"M0 {n(470 - i * 1.4)}C{n(230 + i * 4)} {n(472 - i * 2)} {n(430 - i)} {n(400 - i * 1.5)} 600 {n(top)}")
    out = lines(fan, [c, VIOLET, ROSE, BLUE], 1.15, 0.55) + glow(fan[0], c, 2.2)
    out += panel(44, 44, 384, 58, 29, IVORY, 0.4) + f'<circle cx="78" cy="71" r="9" stroke="{IVORY}" stroke-width="2.4"/>' + path("M85 78l8 8", IVORY, 2.4) + bar(106, 69, 170, 8, IVORY, 0.75) + path("M288 62v22", c, 2.4)
    out += f'<circle cx="396" cy="73" r="19" fill="{c}"/>' + path("M388 73h15m-6-6l6 6-6 6", "#12060c", 2.4)
    for i, y in enumerate((122, 218, 290)):
        first = i == 0
        out += panel(44, y, 344 if first else 320, 80 if first else 58, 14, c if first else IVORY, 0.9 if first else 0.2)
        out += (f'<rect x="60" y="{y + 16}" width="48" height="48" rx="10" fill="{c}" opacity="0.9"/>' + path(f"M84 {y + 27}l3.7 8.7 9.3.8-7.1 6.1 2.2 9.1-8.1-4.9-8.1 4.9 2.2-9.1-7.1-6.1 9.3-.8z", "#12060c", 1.6, 1, "#12060c") if first else f'<rect x="60" y="{y + 14}" width="30" height="30" rx="8" fill="{IVORY}" opacity="0.12"/>')
        tx = 124 if first else 104
        out += bar(tx, y + (20 if first else 17), 170 if first else 130, 9 if first else 7, IVORY, 0.9 if first else 0.45) + bar(tx, y + (40 if first else 34), 220 if first else 190, 5, IVORY, 0.3) + (bar(tx, y + 53, 180, 5, IVORY, 0.3) if first else "")
    return out + light(566, 62, 7, c) + pulse(fan[2:30:6], IVORY, 2.2, 5.5)


def data(c):
    """Loose threads are combed into bars, with the trend drawn across them."""
    random.seed(7)
    heights, base = [92, 128, 108, 164, 150, 212, 258], 420
    out, knots, xs = "", [], []
    for b, h in enumerate(heights):
        for k in range(6):
            x = 222 + b * 52 + k * 6.4
            xs.append(x)
            y = base - h
            sx, sy = random.uniform(-10, 60), random.uniform(60, 440)
            a, d = random.uniform(40, 170), random.uniform(30, 470)
            knots.append(f"M0 {n(sy)}C{n(a)} {n(d)} {n(sx + 90)} {n(random.uniform(40, 460))} {n(150 + b * 6)} {n(250 + (k - 2.5) * 4 + (b - 3) * 9)}S{n(x)} {n(y - 70)} {n(x)} {n(y)}V{base}")
    out += lines(knots, [c, BRASS, TEAL, MINT, BLUE], 1.25, 0.62)
    out += "".join(f'<rect x="{n(216 + b * 52)}" y="{n(base - h)}" width="44" height="{h}" rx="3" fill="{c}" opacity="{0.34 if b == 6 else 0.13}"/>' for b, h in enumerate(heights))
    out += path(f"M196 {base}h392", IVORY, 1.4, 0.5) + "".join(path(f"M196 {base - 80 * i}h392", IVORY, 0.8, 0.12) for i in range(1, 5)) + "".join(bar(226 + b * 52, base + 16, 24, 5) for b in range(7))
    tops = [(238 + b * 52, base - h - 16) for b, h in enumerate(heights)]
    trend = "M" + "L".join(f"{x} {y}" for x, y in tops)
    out += glow(trend, IVORY, 2.2) + "".join(dot(x, y, 4, "#08131f") + f'<circle cx="{x}" cy="{y}" r="4" stroke="{IVORY}" stroke-width="1.8"/>' for x, y in tops[:-1]) + light(*tops[-1], 6.5, c)
    out += panel(372, 48, 148, 66, 14, c, 0.8) + bar(390, 66, 54, 11, IVORY, 0.9) + bar(390, 88, 96, 5) + path(f"M488 78l9-9 9 9", c, 2.6)
    return out + pulse(knots[2:40:8], IVORY, 2.2, 5)


def cloud(c):
    """A cloud of parallel lines feeding three servers, and a steady pulse under them."""
    def outline(k):
        # a cloud scaled from its middle, so the lines never touch
        pts = bezier([(170, 196), ((104, 190), (108, 106), (176, 110)), ((190, 38), (304, 34), (326, 90)), ((384, 62), (446, 104), (428, 150)), ((470, 160), (456, 196), (424, 196))], 12)
        mx, my = 290, 136
        return "M" + "L".join(f"{n(mx + (x - mx) * k)} {n(my + (y - my) * k)}" for x, y in pts) + "Z"
    feeds = [f"M{n(176 + i * 12)} 196C{n(176 + i * 12)} 240 {n(140 + i * 16.4)} 220 {n(140 + i * 16.4)} 262V428" for i in range(20)]
    loop = [f"M{n(118 - i * 8)} 446C{n(40 - i * 8)} 446 {n(20 - i * 6)} {n(150 - i * 9)} {n(130 - i)} {n(150 - i * 9)}" for i in range(6)] + [f"M{n(482 + i * 8)} 446C{n(560 + i * 8)} 446 {n(580 + i * 4)} {n(150 - i * 9)} {n(452 + i)} {n(150 - i * 9)}" for i in range(6)]
    out = lines(feeds, [c, BLUE, TEAL, VIOLET], 1.2, 0.5) + lines(loop, [c, BLUE, TEAL], 1.3, 0.6)
    out += path(outline(1), c, 2.4, 1, "#0b1826") + lines([outline(k) for k in (0.9, 0.8, 0.7, 0.6, 0.5, 0.4, 0.3)], [c, TEAL, BLUE, VIOLET], 1.4, 0.75)
    for i in range(3):
        y = 252 + i * 64
        out += panel(112, y, 376, 52, 12, c if i == 0 else IVORY, 0.7 if i == 0 else 0.28) + light(140, y + 26, 4.6, c) + dot(160, y + 26, 4, IVORY, 0.35) + bar(184, y + 23, (110, 84, 128)[i], 6, IVORY, 0.45)
        out += "".join(path(f"M{352 + k * 11} {y + 15}v22", (c, TEAL, BLUE)[i], 2.6, 0.85 if k < (8, 5, 10)[i] else 0.2) for k in range(11))
    beat = "M20 468H196l14-26 18 48 16-34 10 12H580"
    return out + glow(beat, c, 2) + pulse([beat], IVORY, 3, 3) + pulse(feeds[2:20:6] + [loop[0]], IVORY)


def services(colors):
    """Seven bundles, one colour each, woven into a single piece of cloth."""
    x1, y1, size = 352, 132, 236
    out, mid = "", []
    rows = spread(y1 + 6, y1 + size - 6, 42)
    bundles = []
    for b, col in enumerate(colors):
        ds = []
        for k in range(6):
            i = b * 6 + k
            y0 = 24 + b * 70 + k * 5.5
            # every bundle crosses its neighbours once before it reaches the cloth
            swap = 220 + (b - 3) * -26 + k * 4
            ds.append(f"M0 {n(y0)}C110 {n(y0)} 120 {n(250 + swap / 6 - 36)} 205 {n(250 + (swap - 220) * 1.1)}S290 {n(rows[i])} {x1} {n(rows[i])}")
        bundles += ds
        out += path(ds, col, 1.5, 0.85)
    out += f'<rect x="{x1}" y="{y1}" width="{size}" height="{size}" rx="14" fill="#08131f"/>'
    cols = spread(x1 + 10, x1 + size - 10, 22)
    weft = {col: [] for col in colors}
    for i, y in enumerate(rows):
        for j in range(21):
            if (i + j * 2) % 4 < 3:       # a twill: the diagonal you see in jeans
                weft[colors[i // 6]].append(f"M{n(cols[j] - 1)} {n(y)}h{n(cols[1] - cols[0] + 1)}")
    out += "".join(path(d, k, 3.1, 0.95) for k, d in weft.items()) + path("".join(f"M{n(x)} {y1 + 5}V{y1 + size - 5}" for x in cols), IVORY, 1, 0.22)
    out += f'<rect x="{x1}" y="{y1}" width="{size}" height="{size}" rx="14" stroke="{IVORY}" stroke-opacity="0.45" stroke-width="1.4"/>'
    return out + pulse(bundles[2::6], IVORY, 2.4, 4)


def about(c):
    """Jacquard's punched cards, and the threads that come out of them as the company's mark."""
    random.seed(1804)
    out, holes = "", []
    for k in range(3):
        y = 48 + k * 140
        out += panel(34, y, 208, 124, 8, BRASS, 0.6) + (path(f"M62 {y + 124}v16M214 {y + 124}v16", BRASS, 1.6, 0.6) if k < 2 else "")
        for r in range(5):
            for q in range(9):
                x, yy = 56 + q * 20.6, y + 22 + r * 20
                if random.random() < 0.52:
                    out += dot(x, yy, 4.6, BRASS, 0.85)
                    if q > 5:
                        holes.append((x, yy))
                else:
                    out += f'<circle cx="{n(x)}" cy="{n(yy)}" r="4.6" stroke="{BRASS}" stroke-opacity="0.3"/>'
    threads = [curve(x, y, 420 + (i % 5) * 9, 110 + i * (280 / len(holes)), 0.55) for i, (x, y) in enumerate(sorted(holes, key=lambda p: p[1]))]
    out += lines(threads, [MINT, TEAL, BLUE, VIOLET, ROSE], 1.3, 0.75)
    mark = (build.ROOT / "public/assets/brand/mark.svg").read_text(encoding="utf-8")
    inner = mark[mark.index("<defs>"):mark.rindex("</svg>")].replace('id="a"', 'id="ma"').replace('id="b"', 'id="mb"').replace("#a)", "#ma)").replace("#b)", "#mb)")
    return out + dot(478, 250, 150, MINT, 0.05) + dot(478, 250, 100, MINT, 0.06) + f'<g transform="translate(375 80) scale(0.585 0.486) translate(-175 -10)" stroke="none">{inner}</g>'.replace("scale(0.585 0.486)", "scale(0.5)") + pulse(threads[1::5], IVORY)


def faq(c):
    """A question mark drawn with a ribbon of threads (mirrored, it is the Arabic one)."""
    spine = bezier([(176, 186), ((176, 40), (424, 40), (424, 178)), ((424, 268), (300, 262), (300, 366))], 30)
    ribbon = offsets(spine, spread(-34, 34, 15))
    out = lines([curve(0, 120 + i * 16, 600, 60 + i * 24, 0.5) for i in range(17)], [c, BLUE, VIOLET], 1, 0.16)
    out += lines(ribbon, [MINT, TEAL, BLUE, VIOLET, ROSE], 2, 0.95)
    for i, r in enumerate((34, 27, 20, 13)):
        out += f'<circle cx="300" cy="436" r="{r}" stroke="{(ROSE, VIOLET, BLUE, TEAL)[i]}" stroke-width="2"/>'
    return out + light(300, 436, 5, MINT) + pulse(ribbon[1:15:4], IVORY, 2.6, 4)


def privacy(c):
    """A shield in closed lines, and a keyhole."""
    def shield(k):
        pts = bezier([(300, 52), ((350, 92), (410, 104), (462, 104)), ((470, 270), (420, 390), (300, 452)), ((180, 390), (130, 270), (138, 104)), ((190, 104), (250, 92), (300, 52))], 16)
        return "M" + "L".join(f"{n(300 + (x - 300) * k)} {n(246 + (y - 246) * k)}" for x, y in pts) + "Z"
    rings = [shield(k) for k in spread(1, 0.4, 12)]
    out = lines([curve(0, 90 + i * 20, 600, 120 + i * 17, 0.5) for i in range(17)], [MINT, BLUE], 1, 0.16) + path(rings[0], "none", 0, 1, "#08131f")
    return out + lines(rings, [MINT, TEAL, BLUE, VIOLET], 1.8, 0.9) + dot(300, 226, 22, IVORY) + path("M300 232l13 56h-26z", IVORY, 2, 1, IVORY) + pulse(rings[0:9:4], IVORY, 2.6, 5)


def lost(c):
    """404, woven from threads. The last figure comes undone."""
    def four(x):
        bar_ = offsets(bezier([(x + 74, 92), ((x + 50, 160), (x + 22, 214), (x + 4, 252)), ((x + 50, 262), (x + 96, 260), (x + 138, 258))], 18), spread(-17, 17, 9))
        return bar_, offsets(bezier([(x + 96, 168), ((x + 99, 220), (x + 97, 280), (x + 96, 342))], 18), spread(-17, 17, 9))
    colors = [MINT, TEAL, BLUE, VIOLET, ROSE]
    out = lines([curve(0, 100 + i * 17, 600, 70 + i * 21, 0.5) for i in range(17)], [c, BLUE, VIOLET], 1, 0.14)
    for stroke in four(20):
        out += lines(stroke, colors, 2, 0.95)
    out += "".join(f'<ellipse cx="290" cy="217" rx="{n(82 - i * 4.25)}" ry="{n(130 - i * 4.25)}" stroke="{colors[i % 5]}" stroke-width="2" opacity="0.95"/>' for i in range(9))
    bar_, _ = four(400)
    out += lines(bar_, colors, 2, 0.95)
    random.seed(404)
    loose = []
    for i, dx in enumerate(spread(-17, 17, 9)):
        x, end = 496 + dx, random.uniform(330, 590)
        loose.append(f"M{n(x)} 168C{n(x + 2)} 230 {n(x)} 262 {n(x)} 290S{n(x + random.uniform(-120, 70))} {n(random.uniform(350, 400))} {n(x + random.uniform(-70, 60))} {n(random.uniform(400, 440))}S{n(end + 40)} {n(random.uniform(400, 500))} {n(end)} {n(random.uniform(440, 490))}")
    return out + lines(loose, colors, 2, 0.95) + pulse(loose[1::3], IVORY, 2.6, 4)


def closing(c):
    """The wide bundle of threads behind the last card of every page (1200×420)."""
    colors = [MINT, TEAL, BLUE, VIOLET, ROSE]
    ds = []
    for i in range(40):
        # every thread starts its wave a little later than the one before: a fold, without a knot behind the buttons
        wave = lambda x: 250 + (i - 20) * 5.5 + (50 + i * 2.1) * math.sin(x / 1200 * 5.2 + 2.4 + i * 0.052)
        ds.append("M" + "L".join(f"{x} {n(wave(x))}" for x in range(0, 1201, 24)))
    return "".join(path(ds[i::5], colors[i], 1.3, 0.75) for i in range(5))


def main():
    build.load_docs()
    docs = build.of_kind("en", "service")
    by = {d["slug"]: d["color"] for d in docs}
    jobs = {"ai": (ai, by["ai"]), "web-development": (web, by["web-development"]), "mobile-apps": (mobile, by["mobile-apps"]), "ui-ux-design": (design, by["ui-ux-design"]),
            "digital-marketing": (marketing, by["digital-marketing"]), "data-analytics": (data, by["data-analytics"]), "cloud-devops": (cloud, by["cloud-devops"]),
            "services": (services, [d["color"] for d in docs]), "about": (about, MINT), "faq": (faq, MINT), "privacy": (privacy, MINT), "lost": (lost, MINT), "cta": (closing, MINT)}
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (draw, color) in jobs.items():
        if len(sys.argv) > 1 and sys.argv[1] not in name:
            continue
        text = svg(draw(color), color if isinstance(color, str) else MINT)
        if name == "cta":
            text = text.replace(f'viewBox="0 0 {W} {H}"', 'viewBox="0 0 1200 420" preserveAspectRatio="xMaxYMid slice"')
        (OUT / f"{name}.svg").write_text(text, encoding="utf-8", newline="\n")
        print(f"assets/art/{name}.svg {len(text) / 1024:.1f} KB")


if __name__ == "__main__":
    main()
