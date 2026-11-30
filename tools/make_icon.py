"""StudyForge app icon: dark squircle, glowing gradient "SF", orbit ring + spark.
Usage: python tools/make_icon.py build/StudyForge.iconset  [--png out.png]
"""
import math
import sys
from pathlib import Path

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

S = 1024
SS = 2  # supersampling


def font(size):
    cands = []
    try:
        import matplotlib
        cands.append(str(Path(matplotlib.get_data_path()) / "fonts/ttf/DejaVuSans-Bold.ttf"))
    except Exception:
        pass
    cands += ["/System/Library/Fonts/Supplemental/Arial Bold.ttf", "/Library/Fonts/Arial Bold.ttf"]
    for c in cands:
        try:
            return ImageFont.truetype(c, size)
        except Exception:
            continue
    return ImageFont.load_default()


def gradient(w, h, c1, c2, angle=45):
    g = Image.new("RGB", (w, h))
    px = g.load()
    a = math.radians(angle)
    dx, dy = math.cos(a), math.sin(a)
    for y in range(h):
        for x in range(w):
            t = ((x / w) * dx + (y / h) * dy) / (abs(dx) + abs(dy))
            t = min(1, max(0, t))
            px[x, y] = tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))
    return g


def build():
    W = S * SS
    inset = int(100 / 1024 * W)          # Apple icon grid: 824px body inside 1024 canvas
    body = [inset, inset, W - inset, W - inset]
    radius = int(185 / 1024 * W)
    mask = Image.new("L", (W, W), 0)
    ImageDraw.Draw(mask).rounded_rectangle(body, radius=radius, fill=255)

    bg = gradient(W // 4, W // 4, (20, 24, 48), (8, 10, 22), 60).resize((W, W), Image.BICUBIC)
    # faint graph-paper grid
    grid = Image.new("L", (W, W), 0)
    gd = ImageDraw.Draw(grid)
    step = W // 16
    for i in range(0, W, step):
        gd.line([(i, 0), (i, W)], fill=22, width=SS)
        gd.line([(0, i), (W, i)], fill=22, width=SS)
    bg = Image.composite(Image.new("RGB", (W, W), (129, 140, 248)), bg, grid)
    # soft colour glow top-left / bottom-right
    glow = Image.new("RGB", (W, W), (0, 0, 0))
    g = ImageDraw.Draw(glow)
    g.ellipse([-W * .2, -W * .25, W * .7, W * .6], fill=(70, 60, 190))
    g.ellipse([W * .45, W * .5, W * 1.2, W * 1.2], fill=(150, 40, 150))
    glow = glow.filter(ImageFilter.GaussianBlur(W * .12))
    bg = ImageChops.add(bg, glow.point(lambda v: int(v * .55)))

    # orbit ring (ellipse) behind letters
    ring = Image.new("L", (W, W), 0)
    rd = ImageDraw.Draw(ring)
    cx, cy = W / 2, W / 2 + W * .01
    rx, ry = W * .36, W * .14
    rd.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], outline=255, width=int(W * .012))
    ring = ring.rotate(-24, resample=Image.BICUBIC, center=(cx, cy))
    ring_col = gradient(W // 4, W // 4, (56, 189, 248), (232, 121, 249), 0).resize((W, W), Image.BICUBIC)
    bg.paste(ring_col, (0, 0), ring.point(lambda v: int(v * .85)))

    # "SF" letters with gradient fill + glow
    f = font(int(W * .42))
    txt = Image.new("L", (W, W), 0)
    td = ImageDraw.Draw(txt)
    td.text((cx, cy), "SF", font=f, fill=255, anchor="mm")
    glow_t = txt.filter(ImageFilter.GaussianBlur(W * .03))
    bg = ImageChops.add(bg, Image.merge("RGB", [glow_t.point(lambda v: int(v * .55))] * 2 +
                                       [glow_t.point(lambda v: int(v * .9))]))
    fill = gradient(W // 4, W // 4, (255, 255, 255), (199, 210, 254), 90).resize((W, W), Image.BICUBIC)
    bg.paste(fill, (0, 0), txt)

    # front arc of the orbit passes over the letters (bottom part)
    front = ring.copy()
    cut = Image.new("L", (W, W), 0)
    ImageDraw.Draw(cut).rectangle([0, cy + W * .02, W, W], fill=255)
    front = ImageChops.multiply(front, cut)
    bg.paste(ring_col, (0, 0), front)

    # spark (4-point star) on the ring
    sx, sy = cx + W * .30, cy - W * .17
    star = Image.new("L", (W, W), 0)
    sd = ImageDraw.Draw(star)
    r1, r2 = W * .055, W * .014
    pts = []
    for k in range(8):
        r = r1 if k % 2 == 0 else r2
        a = math.pi / 4 * k - math.pi / 2
        pts.append((sx + r * math.cos(a), sy + r * math.sin(a)))
    sd.polygon(pts, fill=255)
    bg = ImageChops.add(bg, Image.merge("RGB", [star.filter(ImageFilter.GaussianBlur(W * .012))] * 3))
    bg.paste((255, 250, 220), (0, 0), star)

    # subtle top highlight + border
    hl = Image.new("L", (W, W), 0)
    ImageDraw.Draw(hl).rounded_rectangle(body, radius=radius, outline=70, width=int(W * .004))
    bg = Image.composite(Image.new("RGB", (W, W), (180, 190, 255)), bg, hl)

    out = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    out.paste(bg, (0, 0), mask)
    # drop shadow
    sh = Image.new("RGBA", (W, W), (0, 0, 0, 0))
    shm = mask.filter(ImageFilter.GaussianBlur(W * .02)).point(lambda v: int(v * .45))
    sh.paste((0, 0, 0, 255), (0, int(W * .012)), shm)
    final = Image.alpha_composite(sh, out)
    return final.resize((S, S), Image.LANCZOS)


if __name__ == "__main__":
    args = sys.argv[1:]
    png = None
    if "--png" in args:
        i = args.index("--png")
        png = args[i + 1]
        del args[i:i + 2]
    img = build()
    if png:
        img.save(png)
    out = Path(args[0] if args else "build/StudyForge.iconset")
    out.mkdir(parents=True, exist_ok=True)
    for size in (16, 32, 128, 256, 512):
        img.resize((size, size), Image.LANCZOS).save(out / f"icon_{size}x{size}.png")
        img.resize((size * 2, size * 2), Image.LANCZOS).save(out / f"icon_{size}x{size}@2x.png")
    print(out)
