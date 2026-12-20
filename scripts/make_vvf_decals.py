"""Draws the lettering of the Vigili del Fuoco AW139 (the Italian fire service) as decals
for scripts/build_aw139_model.py --livery vvf: "VIGILI DEL FUOCO" in red along the white
band, the registration "VF 149" with the Italian roundel on the tail boom, and the white
"115" emergency-number badge on the engine cowling.

Needs: pip install pillow, and the FreeSans Bold font (fonts-freefont-ttf on Debian/Ubuntu).
Run from the repository root:  python scripts/make_vvf_decals.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent / "aw139_decals"
FONT = "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"
H = 160  # pixel height of the capital letters
RED = (200, 16, 30, 255)
NAVY = (24, 36, 72, 255)
WHITE = (255, 255, 255, 255)


def text_strip(parts, pad=12):
    """parts: list of (text, scale, colour, tracking) drawn on one baseline; returns an RGBA image
    cropped to the capitals (cap height = H)."""
    fonts = [ImageFont.truetype(FONT, int(H * 1.4 * s)) for _, s, _, _ in parts]
    width = pad * 2
    for (text, s, _, track), f in zip(parts, fonts):
        width += sum(f.getlength(ch) + track * s for ch in text)
    img = Image.new("RGBA", (int(width), int(H * 1.6)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    x, base = pad, int(H * 1.3)
    for (text, s, colour, track), f in zip(parts, fonts):
        if callable(text):
            x = text(d, x, base, s)
            continue
        for ch in text:
            d.text((x, base), ch, font=f, fill=colour, anchor="ls")
            x += f.getlength(ch) + track * s
    return img.crop(img.getbbox())


def roundel(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float) -> None:
    for rad, colour in ((r, (0, 140, 69, 255)), (r * 0.66, WHITE), (r * 0.33, (205, 33, 42, 255))):
        d.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=colour)


def registration() -> Image.Image:
    f = ImageFont.truetype(FONT, int(H * 1.4))
    vf, num = "VF", "149"
    gap = H * 0.18
    r = H * 0.42
    w = f.getlength(vf) + gap + 2 * r + gap + f.getlength(num) + 24
    img = Image.new("RGBA", (int(w), int(H * 1.6)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    base = int(H * 1.3)
    x = 12
    d.text((x, base), vf, font=f, fill=NAVY, anchor="ls")
    x += f.getlength(vf) + gap
    roundel(d, x + r, base - H / 2, r)
    x += 2 * r + gap
    d.text((x, base), num, font=f, fill=NAVY, anchor="ls")
    return img.crop(img.getbbox())


def badge_115() -> Image.Image:
    f = ImageFont.truetype(FONT, int(H * 1.4))
    r = H * 0.55
    w = 2 * r + H * 0.2 + f.getlength("115") + 24
    img = Image.new("RGBA", (int(w), int(H * 1.6)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    base = int(H * 1.3)
    cx, cy = 12 + r, base - H / 2
    d.ellipse((cx - r, cy - r, cx + r, cy + r), outline=WHITE, width=int(H * 0.12))
    # a small flame in the ring, as on the fire service's badge
    d.polygon([(cx, cy - r * 0.6), (cx + r * 0.32, cy + r * 0.1), (cx, cy + r * 0.45),
               (cx - r * 0.32, cy + r * 0.1)], fill=WHITE)
    d.text((12 + 2 * r + H * 0.2, base), "115", font=f, fill=WHITE, anchor="ls")
    return img.crop(img.getbbox())


def main() -> None:
    OUT.mkdir(exist_ok=True)
    name = text_strip([("VIGILI ", 1.0, RED, 18), ("DEL ", 0.72, RED, 18), ("FUOCO", 1.0, RED, 18)])
    name.save(OUT / "vvf-name.png")
    registration().save(OUT / "vvf-registration.png")
    badge_115().save(OUT / "vvf-115.png")
    for p in ("vvf-name.png", "vvf-registration.png", "vvf-115.png"):
        im = Image.open(OUT / p)
        print(p, im.size, f"aspect {im.width / im.height:.2f}")


if __name__ == "__main__":
    main()
