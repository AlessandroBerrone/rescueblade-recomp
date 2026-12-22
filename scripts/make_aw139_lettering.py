"""Draws the lettering of the AW139 liveries as decals for scripts/build_aw139_model.py:
the tail registrations of the two Piedmont air ambulances (I-NOST in red on the yellow one,
I-GREE in green on the white one), and for the Vigili del Fuoco (the Italian fire service)
"VIGILI DEL FUOCO" in crimson along the white band, with a smaller "DEL", and the
registration "VF 149" in navy with the Italian cockade (red outside, white, green in the
middle) between the letters and the number, styled after Alessandro's photo of VF 149: a
geometric sans (Jost) for the name, a narrow DIN-like sans (Barlow Semi Condensed) for the
registration. Both fonts are in scripts/fonts/ under the SIL Open Font License. (The white
115 badge, vvf-115.png, is Alessandro's own picture of it with the red background taken out.)
For the Netherlands Coastguard, after his photos of PH-SAR: "COAST GUARD", white where it lies on
the blue band and blue on the white (so the two sides differ), "RESCUE" and the registration. (The
crest, kustwacht-crest.png, is cut out of one of those photos.)

Needs: pip install pillow, and the FreeSans Bold font for the Piedmont registrations
(fonts-freefont-ttf on Debian/Ubuntu).
Run from the repository root:  python scripts/make_aw139_lettering.py
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

OUT = Path(__file__).resolve().parent / "aw139_decals"
FONT = "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf"
FONTS = Path(__file__).resolve().parent / "fonts"
JOST = FONTS / "Jost[wght].ttf"
BARLOW = FONTS / "BarlowSemiCondensed-Medium.ttf"
LIBERATION = FONTS / "LiberationSans-Bold.ttf"
H = 160  # pixel height of the capital letters
CRIMSON = (176, 22, 42, 255)
NAVY = (28, 34, 64, 255)
WHITE = (255, 255, 255, 255)
COAST_BLUE = (24, 62, 140, 255)
GREEN = (0, 140, 69, 255)


def font(path, size, weight=None):
    f = ImageFont.truetype(str(path), size)
    if weight is not None:
        f.set_variation_by_axes([weight])
    return f


def text_strip(parts, pad=12, path=FONT, weight=None):
    """parts: list of (text, scale, colour, tracking) drawn on one baseline; returns an RGBA image
    cropped to the capitals (cap height = H)."""
    fonts = [font(path, int(H * 1.4 * s), weight) for _, s, _, _ in parts]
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


def cockade(d: ImageDraw.ImageDraw, cx: float, cy: float, r: float) -> None:
    """The Italian cockade as the fire service paints it: red ring, white ring, green centre."""
    for rad, colour in ((r, CRIMSON), (r * 0.7, WHITE), (r * 0.31, GREEN)):
        d.ellipse((cx - rad, cy - rad, cx + rad, cy + rad), fill=colour)


def registration() -> Image.Image:
    f = font(BARLOW, int(H * 1.43))
    vf, num = "VF", "149"
    gap = H * 0.12
    r = H * 0.4
    w = f.getlength(vf) + gap + 2 * r + gap + f.getlength(num) + 24
    img = Image.new("RGBA", (int(w), int(H * 1.6)), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    base = int(H * 1.3)
    x = 12
    d.text((x, base), vf, font=f, fill=NAVY, anchor="ls")
    x += f.getlength(vf) + gap
    cockade(d, x + r, base - H / 2, r)
    x += 2 * r + gap
    d.text((x, base), num, font=f, fill=NAVY, anchor="ls")
    return img.crop(img.getbbox())


def kustwacht() -> None:
    """The forward word lies on the blue band: COAST on the left side, GUARD on the right."""
    for side, coast, guard in (("left", WHITE, COAST_BLUE), ("right", COAST_BLUE, WHITE)):
        text_strip([("COAST ", 1.0, coast, 4), ("GUARD", 1.0, guard, 4)],
                   path=LIBERATION).save(OUT / f"kustwacht-coast-guard-{side}.png")
    text_strip([("RESCUE", 1.0, WHITE, 6)], path=BARLOW).save(OUT / "kustwacht-rescue.png")
    text_strip([("PH-SAR", 1.0, NAVY, 6)], path=BARLOW).save(OUT / "kustwacht-ph-sar.png")


def main() -> None:
    OUT.mkdir(exist_ok=True)
    kustwacht()
    name = text_strip([("VIGILI ", 1.0, CRIMSON, 6), ("DEL ", 0.72, CRIMSON, 6), ("FUOCO", 1.0, CRIMSON, 6)],
                      path=JOST, weight=480)
    name.save(OUT / "vvf-name.png")
    registration().save(OUT / "vvf-registration.png")
    # colours of the livery: the yellow one's red, the white one's green cheat line
    text_strip([("I-NOST", 1.0, (176, 20, 22, 255), 6)]).save(OUT / "reg-i-nost.png")
    text_strip([("I-GREE", 1.0, (14, 110, 80, 255), 6)]).save(OUT / "reg-i-gree.png")
    for p in ("vvf-name.png", "vvf-registration.png", "reg-i-nost.png", "reg-i-gree.png",
              "kustwacht-coast-guard-left.png", "kustwacht-coast-guard-right.png",
              "kustwacht-rescue.png", "kustwacht-ph-sar.png"):
        im = Image.open(OUT / p)
        print(p, im.size, f"aspect {im.width / im.height:.2f}")


if __name__ == "__main__":
    main()
