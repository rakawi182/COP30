#!/usr/bin/env python3
"""Generate the PWA icons (icons/*.png and icons/favicon.svg). Needs Pillow:  pip install pillow
Design: dark green field, topographic contour lines, white GPS target."""
import math
from pathlib import Path
from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / "icons"
BG = (11, 110, 79)          # #0b6e4f, the app accent
LINE = (79, 199, 155)       # #4fc79b
WHITE = (255, 255, 255)
CX, CY = 0.50, 0.52         # contour centre (fraction of the icon)
RINGS = [0.13, 0.21, 0.29, 0.37, 0.46, 0.56, 0.68]


def contour(r0, k):
    """Closed, slightly irregular contour as a list of (x, y) fractions."""
    pts = []
    for i in range(181):
        t = 2 * math.pi * i / 180
        r = r0 * (1 + 0.10 * math.sin(3 * t + 0.6 + k) + 0.05 * math.sin(5 * t + 1.9 * k) + 0.03 * math.sin(2 * t))
        pts.append((CX + r * math.cos(t), CY + 0.92 * r * math.sin(t)))
    return pts


def target():
    """GPS target as line segments in fractions: ring, ticks, centre dot."""
    return {"ring": (0.5, 0.5, 0.150), "dot": (0.5, 0.5, 0.034),
            "ticks": [((0.5, 0.5 - 0.235), (0.5, 0.5 - 0.105)), ((0.5, 0.5 + 0.105), (0.5, 0.5 + 0.235)),
                      ((0.5 - 0.235, 0.5), (0.5 - 0.105, 0.5)), ((0.5 + 0.105, 0.5), (0.5 + 0.235, 0.5))]}


def draw(size, rounded):
    S = size * 4                       # supersampling
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im, "RGBA")
    if rounded:
        d.rounded_rectangle((0, 0, S - 1, S - 1), radius=int(S * 0.22), fill=BG + (255,))
    else:
        d.rectangle((0, 0, S, S), fill=BG + (255,))
    layer = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer, "RGBA")
    for k, r0 in enumerate(RINGS):
        pts = [(x * S, y * S) for x, y in contour(r0, k)]
        ld.line(pts, fill=LINE + (150,), width=max(2, int(S * 0.011)), joint="curve")
    if rounded:                        # keep contours inside the rounded corners
        mask = Image.new("L", (S, S), 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, S - 1, S - 1), radius=int(S * 0.22), fill=255)
        layer.putalpha(Image.composite(layer.getchannel("A"), Image.new("L", (S, S), 0), mask))
    im.alpha_composite(layer)
    t = target()
    w = int(S * 0.032)
    cx, cy, r = t["ring"]
    d.ellipse(((cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S), outline=WHITE + (255,), width=w)
    for (x1, y1), (x2, y2) in t["ticks"]:
        d.line((x1 * S, y1 * S, x2 * S, y2 * S), fill=WHITE + (255,), width=w)
    cx, cy, r = t["dot"]
    d.ellipse(((cx - r) * S, (cy - r) * S, (cx + r) * S, (cy + r) * S), fill=WHITE + (255,))
    return im.resize((size, size), Image.LANCZOS)


def svg():
    s = 512
    p = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512">',
         '<rect width="512" height="512" rx="112" fill="#0b6e4f"/>',
         '<g fill="none" stroke="#4fc79b" stroke-opacity=".6" stroke-width="5.5" stroke-linejoin="round" clip-path="url(#c)">']
    p.insert(1, '<clipPath id="c"><rect width="512" height="512" rx="112"/></clipPath>')
    for k, r0 in enumerate(RINGS):
        pts = " ".join("%.1f,%.1f" % (x * s, y * s) for x, y in contour(r0, k))
        p.append('<polygon points="%s"/>' % pts)
    p.append("</g>")
    t = target()
    cx, cy, r = t["ring"]
    p.append('<g fill="none" stroke="#fff" stroke-width="16" stroke-linecap="butt">')
    p.append('<circle cx="%d" cy="%d" r="%.1f"/>' % (cx * s, cy * s, r * s))
    for (x1, y1), (x2, y2) in t["ticks"]:
        p.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f"/>' % (x1 * s, y1 * s, x2 * s, y2 * s))
    p.append("</g>")
    cx, cy, r = t["dot"]
    p.append('<circle cx="%d" cy="%d" r="%.1f" fill="#fff"/>' % (cx * s, cy * s, r * s))
    p.append("</svg>")
    return "\n".join(p) + "\n"


def main():
    OUT.mkdir(exist_ok=True)
    draw(192, True).save(OUT / "icon-192.png")
    draw(512, True).save(OUT / "icon-512.png")
    draw(512, False).save(OUT / "icon-maskable-512.png")      # full bleed: the OS applies its own mask
    draw(180, False).save(OUT / "apple-touch-icon.png")        # iOS rounds the corners itself
    (OUT / "favicon.svg").write_text(svg(), encoding="utf-8")
    print("icons written to", OUT)


if __name__ == "__main__":
    main()
