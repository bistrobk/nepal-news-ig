"""Instagram highlight covers (1080x1920, safe circle in the middle) in the brand palettes.

Run: python -m bot.highlights  ->  brand/highlights/<name>.png
"""
from PIL import Image, ImageDraw

from . import config
from .poster import PALETTES, avatar, mono, tracked

COVERS = [   # (file, label, palette)
    ("history", "HISTORY", "forest"),
    ("news", "NEWS", "bone"),
    ("numbers", "NUMBERS", "mint"),
    ("explainers", "EPISODES", "vermilion"),
    ("about", "ABOUT", "forest"),
]


def cover(path, label, palette):
    p = PALETTES[palette]
    w, h = 1080, 1920
    img = Image.new("RGB", (w, h), p["bg2"])
    r = 230
    avatar(img, w // 2, h // 2 - 70, r, p)
    d = ImageDraw.Draw(img)
    f = mono(64)
    tw = sum(d.textlength(c, font=f) + 10 for c in label) - 10
    tracked(d, ((w - tw) / 2, h // 2 + r - 20), label, f, p["ink"], 10)
    img.save(path)
    return path


def main():
    out = config.ROOT / "brand" / "highlights"
    out.mkdir(parents=True, exist_ok=True)
    for name, label, pal in COVERS:
        print(cover(out / f"{name}.png", label, pal))


if __name__ == "__main__":
    main()
