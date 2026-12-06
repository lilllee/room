#!/usr/bin/env python3
"""Placeholder textures for room 01, drawn procedurally so the scene reads as a lived-in workshop.

Usage: python3 tools/gen_textures.py Assets/Game/Art/Textures

Every texture here is a stand-in: replace the PNG with real art and the scene keeps working.
"""
import math
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
FONT = ROOT / "Assets/Game/Fonts/NotoSansKR-Bold.otf"
rng = random.Random(1015)
np_rng = np.random.default_rng(1015)


def noise(w, h, scale, octaves=4):
    """Smooth value noise in [0, 1], tileable."""
    out = np.zeros((h, w))
    amp, total = 1.0, 0.0
    for o in range(octaves):
        cells = max(2, int(scale * 2 ** o))
        grid = np_rng.random((cells, cells))
        grid = np.vstack([grid, grid[:1]])
        grid = np.hstack([grid, grid[:, :1]])
        ys = np.linspace(0, cells, h, endpoint=False)
        xs = np.linspace(0, cells, w, endpoint=False)
        y0, x0 = ys.astype(int), xs.astype(int)
        fy, fx = ys - y0, xs - x0
        fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
        a = grid[y0][:, x0]
        b = grid[y0][:, x0 + 1]
        c = grid[y0 + 1][:, x0]
        d = grid[y0 + 1][:, x0 + 1]
        top = a + (b - a) * fx[None, :]
        bot = c + (d - c) * fx[None, :]
        out += (top + (bot - top) * fy[:, None]) * amp
        total += amp
        amp *= 0.5
    return out / total


def to_image(rgb):
    return Image.fromarray(np.clip(rgb * 255, 0, 255).astype(np.uint8))


def tint(base, n, strength):
    return base[None, None, :] * (1 - strength / 2 + n[..., None] * strength)


def wallpaper(size=512):
    n = noise(size, size, 3)
    rgb = tint(np.array([0.30, 0.37, 0.30]), n, 0.35)
    x = np.arange(size)
    stripes = (np.sin(x / size * math.tau * 8) > 0.92).astype(float)
    rgb *= (1 - 0.10 * stripes)[None, :, None]
    img = to_image(rgb)
    draw = ImageDraw.Draw(img, "RGBA")
    for row in range(4):
        for col in range(4):
            cx = col * size / 4 + size / 8 + (size / 8 if row % 2 else 0)
            cy = row * size / 4 + size / 8
            for k in range(4):
                a = k * math.pi / 2
                px, py = cx + math.cos(a) * 14, cy + math.sin(a) * 14
                draw.ellipse([px - 7, py - 11, px + 7, py + 11], fill=(214, 200, 150, 34))
            draw.ellipse([cx - 4, cy - 4, cx + 4, cy + 4], fill=(214, 200, 150, 46))
    stain = noise(size, size, 1.5, 3)
    rgb = np.asarray(img) / 255.0 * (0.82 + 0.18 * stain[..., None])
    return to_image(rgb)


def planks(size=1024, boards=6):
    rgb = np.zeros((size, size, 3))
    grain = noise(size, size, 2, 5)
    board_w = size // boards
    for b in range(boards):
        base = np.array([0.23, 0.15, 0.09]) * rng.uniform(0.82, 1.12)
        x0 = b * board_w
        cols = slice(x0, x0 + board_w)
        streak = np.sin(np.arange(size)[:, None] / size * math.tau * rng.uniform(10, 18)
                        + grain[:, cols] * 9) * 0.5 + 0.5
        rgb[:, cols] = base * (0.78 + 0.34 * streak[..., None])
        rgb[:, x0:x0 + 3] *= 0.45
        seam = rng.randrange(size)
        rgb[seam:seam + 3, cols] *= 0.5
    return to_image(rgb * (0.9 + 0.1 * grain[..., None]))


def wood(size=512):
    grain = noise(size, size, 2, 5)
    lines = np.sin(np.arange(size)[:, None] / size * math.tau * 14 + grain * 10) * 0.5 + 0.5
    return to_image(np.array([0.32, 0.20, 0.12])[None, None, :] * (0.7 + 0.4 * lines[..., None]))


def painting(w=1024, h=720):
    y = np.linspace(0, 1, h)[:, None, None]
    sky = (1 - y) * np.array([0.95, 0.80, 0.60]) + y * np.array([0.55, 0.62, 0.72])
    img = to_image(np.broadcast_to(sky, (h, w, 3)).copy())
    d = ImageDraw.Draw(img)
    d.ellipse([700, 120, 790, 210], fill=(250, 226, 170))
    d.rectangle([0, 400, w, h], fill=(48, 86, 112))
    for _ in range(140):
        x, yy = rng.randrange(w), rng.randrange(410, h)
        d.line([x, yy, x + rng.randrange(20, 60), yy], fill=(150, 180, 196), width=2)
    d.polygon([(0, 430), (180, 300), (420, 360), (560, 430)], fill=(78, 92, 64))
    for i, x in enumerate(range(40, 520, 62)):
        hh = rng.randrange(60, 110)
        top = 430 - hh
        wall = [(214, 196, 160), (196, 170, 132), (226, 214, 186)][i % 3]
        d.rectangle([x, top, x + 50, 430], fill=wall)
        d.polygon([(x - 6, top), (x + 25, top - 34), (x + 56, top)], fill=(150, 62, 48))
        d.rectangle([x + 18, top + 22, x + 30, top + 38], fill=(70, 66, 74))
    d.rectangle([840, 230, 870, 420], fill=(230, 224, 210))
    d.rectangle([836, 214, 874, 236], fill=(176, 54, 44))
    for _ in range(3):
        bx = rng.randrange(560, 980)
        d.polygon([(bx, 470), (bx + 50, 470), (bx + 40, 486), (bx + 8, 486)], fill=(92, 60, 40))
        d.line([bx + 25, 470, bx + 25, 430], fill=(60, 40, 30), width=2)
        d.polygon([(bx + 27, 432), (bx + 27, 466), (bx + 48, 466)], fill=(236, 230, 214))
    img = img.filter(ImageFilter.GaussianBlur(1.2))
    rgb = np.asarray(img) / 255.0
    rgb *= 0.92 + 0.14 * noise(w, h, 24, 2)[..., None]
    img = to_image(rgb)
    font = ImageFont.truetype(str(FONT), 9)
    ImageDraw.Draw(img).text((w - 58, h - 26), "10:15", font=font, fill=(40, 34, 30))
    return img


def painting_lens(size=512):
    """What the corner of the painting looks like through the magnifier."""
    base = painting().crop((1024 - 260, 720 - 70, 1024 - 150, 720 - 6))  # sea beside the tiny text
    img = base.resize((size, size // 2 + 40), Image.LANCZOS).resize((size, size))
    draw = ImageDraw.Draw(img)
    font = ImageFont.truetype(str(FONT), 150)
    draw.text((size / 2, size / 2), "10:15", font=font, fill=(36, 30, 26), anchor="mm")
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse([4, 4, size - 4, size - 4], fill=255)
    img.putalpha(mask)
    return img


def clock_face(size=512):
    img = Image.new("RGB", (size, size), (226, 214, 186))
    d = ImageDraw.Draw(img)
    c = size / 2
    d.ellipse([8, 8, size - 8, size - 8], outline=(60, 46, 34), width=6)
    for i in range(60):
        a = i / 60 * math.tau
        r0 = c - (48 if i % 5 == 0 else 34)
        r1 = c - 24
        width = 7 if i % 5 == 0 else 2
        d.line([c + math.sin(a) * r0, c - math.cos(a) * r0, c + math.sin(a) * r1, c - math.cos(a) * r1],
               fill=(46, 36, 28), width=width)
    font = ImageFont.truetype(str(FONT), 44)
    numerals = ["XII", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "IX", "X", "XI"]
    for i, text in enumerate(numerals):
        a = i / 12 * math.tau
        r = c - 92
        d.text((c + math.sin(a) * r, c - math.cos(a) * r), text, font=font, fill=(46, 36, 28), anchor="mm")
    rgb = np.asarray(img) / 255.0 * (0.9 + 0.1 * noise(size, size, 3, 3)[..., None])
    return to_image(rgb)


GOLD = (224, 186, 104, 255)


def emblem(kind, size=256):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = size / 2
    if kind == "sun":
        d.ellipse([c - 46, c - 46, c + 46, c + 46], fill=GOLD)
        for i in range(12):
            a = i / 12 * math.tau
            d.line([c + math.cos(a) * 62, c + math.sin(a) * 62, c + math.cos(a) * 104, c + math.sin(a) * 104],
                   fill=GOLD, width=12)
    elif kind == "wave":
        for row in range(3):
            pts = [(x, c - 50 + row * 50 + math.sin(x / size * math.tau * 2) * 18) for x in range(16, size - 16, 4)]
            d.line(pts, fill=GOLD, width=14, joint="curve")
    elif kind == "tree":
        d.rectangle([c - 12, c + 30, c + 12, c + 104], fill=GOLD)
        d.polygon([(c, 20), (c - 84, c + 40), (c + 84, c + 40)], fill=GOLD)
    elif kind == "moon":
        d.ellipse([c - 90, c - 90, c + 90, c + 90], fill=GOLD)
        d.ellipse([c - 50, c - 110, c + 120, c + 60], fill=(0, 0, 0, 0))
    return img


WHITE = (255, 255, 255, 255)


def symbol(kind, size=256):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c, r = size / 2, size * 0.36
    if kind == "star":
        pts = []
        for i in range(10):
            a = -math.pi / 2 + i * math.pi / 5
            rr = r if i % 2 == 0 else r * 0.42
            pts.append((c + math.cos(a) * rr, c + math.sin(a) * rr * 1.02 + 8))
        d.polygon(pts, fill=WHITE)
    elif kind == "circle":
        d.ellipse([c - r * 0.85, c - r * 0.85, c + r * 0.85, c + r * 0.85], fill=WHITE)
    elif kind == "triangle":
        d.polygon([(c, c - r), (c - r * 1.05, c + r * 0.8), (c + r * 1.05, c + r * 0.8)], fill=WHITE)
    elif kind == "square":
        s = r * 0.8
        d.rectangle([c - s, c - s, c + s, c + s], fill=WHITE)
    return img


def paper(w=512, h=384):
    rgb = tint(np.array([0.90, 0.86, 0.76]), noise(w, h, 4, 3), 0.18)
    img = to_image(rgb)
    d = ImageDraw.Draw(img)
    for line in range(6):
        y = 60 + line * 48
        x = 40
        while x < w - 60 - rng.randrange(0, 120 if line == 5 else 20):
            seg = rng.randrange(18, 50)
            pts = [(x + t, y + math.sin((x + t) * 0.35) * 4 + rng.uniform(-1.5, 1.5)) for t in range(0, seg, 3)]
            d.line(pts, fill=(52, 50, 74), width=3)
            x += seg + rng.randrange(8, 16)
    return img


def ui_shade(h=256):
    """Vertical fade for the bottom bar: transparent at the top, dark at the bottom."""
    img = Image.new("RGBA", (8, h))
    for y in range(h):
        t = y / (h - 1)
        img.paste((14, 11, 9, int(235 * t ** 1.6)), (0, y, 8, y + 1))
    return img


def cursor_hover(size=32):
    """A brass ring: the pointer over something that can be examined."""
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([3, 3, size - 4, size - 4], outline=(20, 14, 10, 200), width=5)
    d.ellipse([4, 4, size - 5, size - 5], outline=(214, 178, 104, 255), width=3)
    c = size / 2
    d.ellipse([c - 2.5, c - 2.5, c + 2.5, c + 2.5], fill=(233, 223, 199, 255))
    return img


def main(out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    images = {
        "wallpaper": wallpaper(),
        "planks": planks(),
        "wood": wood(),
        "painting": painting(),
        "painting_lens": painting_lens(),
        "clock_face": clock_face(),
        "paper": paper(),
        "ui_shade": ui_shade(),
        "cursor_hover": cursor_hover(),
    }
    for kind in ("sun", "wave", "tree", "moon"):
        images["emblem_" + kind] = emblem(kind)
    for kind in ("star", "circle", "triangle", "square"):
        images["symbol_" + kind] = symbol(kind)
    for name, img in images.items():
        img.save(out / f"{name}.png")
    print(f"{len(images)} textures -> {out}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "Assets/Game/Art/Textures")
