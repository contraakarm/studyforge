"""ThreeStudy app icon: dark squircle with three rising rounded steps in the three course colours
(Physics mint, Chemistry amber, Calculus rose) and a small spark above the top step: three courses, going up.
Usage: python tools/make_icon.py build/ThreeStudy.iconset  [--png out.png] [--web static]"""
import math
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter

S = 1024          # output size
W = S * 2         # drawn at 2x, then scaled down (smooth edges)

MINT, AMBER, ROSE = (94, 234, 212), (251, 191, 36), (244, 114, 182)


def gradient(w, h, c1, c2, angle=90):
    """Linear gradient c1 → c2; angle 90 = top to bottom."""
    a = math.radians(angle)
    dx, dy = math.cos(a), math.sin(a)
    g = Image.new("L", (256, 1))
    g.putdata(list(range(256)))
    g = g.resize((w * 2, h * 2)).rotate(-math.degrees(math.atan2(dy, dx)), expand=False).resize((w, h))
    return Image.composite(Image.new("RGB", (w, h), c2), Image.new("RGB", (w, h), c1), g)


def build():
    m = W * .06
    body = (m, m, W - m, W - m)
    radius = W * .225
    mask = Image.new("L", (W, W), 0)
    ImageDraw.Draw(mask).rounded_rectangle(body, radius=radius, fill=255)

    # background: near-black with a faint teal glow from the lower left
    bg = gradient(W, W, (20, 26, 28), (8, 10, 12))
    glow = Image.new("L", (W, W), 0)
    ImageDraw.Draw(glow).ellipse((-W * .25, W * .35, W * .75, W * 1.35), fill=90)
    glow = glow.filter(ImageFilter.GaussianBlur(W * .12))
    bg = Image.composite(Image.new("RGB", (W, W), (24, 70, 66)), bg, glow)

    # three rising steps
    bw, gap, base = W * .17, W * .05, W * .74
    x0 = (W - (3 * bw + 2 * gap)) / 2
    heights = (W * .20, W * .32, W * .44)
    bars = Image.new("RGB", (W, W), (0, 0, 0))
    bmask = Image.new("L", (W, W), 0)
    for i, (col, h) in enumerate(zip((MINT, AMBER, ROSE), heights)):
        box = (x0 + i * (bw + gap), base - h, x0 + i * (bw + gap) + bw, base)
        one = Image.new("L", (W, W), 0)
        ImageDraw.Draw(one).rounded_rectangle(box, radius=bw * .28, fill=255)
        light = tuple(min(255, int(c * 1.0 + 40)) for c in col)
        fill = gradient(W, W, light, tuple(int(c * .78) for c in col))
        bars.paste(fill, (0, 0), one)
        bmask = ImageChops.lighter(bmask, one)
    # soft coloured glow under the steps
    halo = bars.filter(ImageFilter.GaussianBlur(W * .05))
    bg = ImageChops.add(bg, Image.eval(halo, lambda v: int(v * .45)))
    bg.paste(bars, (0, 0), bmask)

    # spark above the tallest step
    sx = x0 + 2 * (bw + gap) + bw / 2
    sy = base - heights[2] - W * .11
    star = Image.new("L", (W, W), 0)
    r1, r2 = W * .07, W * .016
    pts = []
    for k in range(8):
        r = r1 if k % 2 == 0 else r2
        a = math.pi / 4 * k - math.pi / 2
        pts.append((sx + r * math.cos(a), sy + r * math.sin(a)))
    ImageDraw.Draw(star).polygon(pts, fill=255)
    bg = ImageChops.add(bg, Image.merge("RGB", [star.filter(ImageFilter.GaussianBlur(W * .02))] * 3))
    bg.paste((255, 250, 235), (0, 0), star)

    # thin top highlight border
    hl = Image.new("L", (W, W), 0)
    ImageDraw.Draw(hl).rounded_rectangle(body, radius=radius, outline=60, width=int(W * .004))
    bg = Image.composite(Image.new("RGB", (W, W), (160, 230, 220)), bg, hl)

    out = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    out.paste(bg, (0, 0), mask)
    sh = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    shm = mask.filter(ImageFilter.GaussianBlur(W * .02)).point(lambda v: int(v * .45))
    sh.paste((0, 0, 0, 255), (0, int(W * .012)), shm)
    return Image.alpha_composite(sh, out).resize((S, S), Image.LANCZOS)


def web_icons(img, folder):
    """The site's own icons: icon.png (1024) and the home-screen sizes."""
    d = Path(folder)
    img.save(d / "icon.png")
    for n in (180, 192, 512):
        img.resize((n, n), Image.LANCZOS).save(d / f"icon-{n}.png")


if __name__ == "__main__":
    args = sys.argv[1:]
    png = web = None
    if "--png" in args:
        i = args.index("--png")
        png = args[i + 1]
        del args[i:i + 2]
    if "--web" in args:
        i = args.index("--web")
        web = args[i + 1]
        del args[i:i + 2]
    img = build()
    if png:
        img.save(png)
    if web:
        web_icons(img, web)
    if args or not (png or web):
        out = Path(args[0] if args else "build/ThreeStudy.iconset")
        out.mkdir(parents=True, exist_ok=True)
        for size in (16, 32, 128, 256, 512):
            img.resize((size, size), Image.LANCZOS).save(out / f"icon_{size}x{size}.png")
            img.resize((size * 2, size * 2), Image.LANCZOS).save(out / f"icon_{size}x{size}@2x.png")
        print(out)
