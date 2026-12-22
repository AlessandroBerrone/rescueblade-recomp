"""Redraws the HD ground textures of the helipads and the medbay pad in front of Rescue
Control (Rescue Blade cast 2, members 64-67), for the "Graphics: HD" set.

Each pad is a 128x128 square of concrete split into two 128x64 textures: the far half
(2:65 HELIPA~1, 2:67 HQFRON~1) and the near half (2:64, 2:66), which the game lays on
the ground in perspective. The originals are grainy and their paint is jagged, and the
upscaler kept both. Here the pads are drawn again from their measured layout: concrete
slabs (joints every 33 px, faint plank lines), a yellow ring with an H and "HELIPAD" on
the helipad, a white ring with two arrows and "MEDBAY" on the medbay pad. Text that faces
away from the player in the original is upside down here too.

Output: 8x textures (1024x512) in extracted/<game>/assets/bitmaps_hd/, hd.json entries
updated. Both games share these bitmaps.

Fonts: scripts/fonts/ArchivoBlack-Regular.ttf (SIL OFL).
Needs: pip install numpy pillow
Run from the repository root:  python scripts/render_ground_pads.py [--preview DIR]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
GAMES = ("rescueblade", "bermuda")
FONT = ROOT / "scripts" / "fonts" / "ArchivoBlack-Regular.ttf"
SCALE = 8
SS = 2  # supersampling of the drawing
CONCRETE = (113, 113, 112)
YELLOW = (250, 232, 24)
WHITE = (228, 228, 226)
JOINTS_X = (14, 47, 80, 113)

# pad: (far texture, near texture, ring and symbol colour, ring box, ring thickness (x, y))
PADS = {
    "helipad": ("2_065__HELIPA_1", "2_064__HELIPA_1", YELLOW, (7, 35.5, 119.5, 92.5), (6.0, 3.0)),
    "medbay": ("2_067__HQFRON_1", "2_066__HQFRON_1", WHITE, (16, 42, 110, 86.5), (5.0, 2.4)),
}


def concrete(seed: int) -> Image.Image:
    """128x128 pad of concrete at SCALE: grain, soft mottling, slab joints and plank lines."""
    n = 128 * SCALE
    rng = np.random.default_rng(seed)
    base = np.full((n, n), 0.0, np.float32)
    # soft mottling: low-resolution noise blown up
    for size, amp in ((8, 3.0), (32, 2.5), (128, 3.0)):
        lo = rng.normal(0, 1, (size, size)).astype(np.float32)
        base += amp * np.asarray(Image.fromarray(lo).resize((n, n), Image.BICUBIC))
    base += rng.normal(0, 7.0, (n, n)).astype(np.float32)  # fine grain
    grain2 = rng.normal(0, 1, (n // 4, n // 4)).astype(np.float32)
    base += 5.0 * np.asarray(Image.fromarray(grain2).resize((n, n), Image.BILINEAR))
    # faint horizontal plank lines every 8 px, broken between the joints
    for y in range(4, 128, 8):
        for x0, x1 in zip((0,) + JOINTS_X, JOINTS_X + (128,)):
            if rng.random() < 0.8:
                yy = int((y + rng.uniform(-0.6, 0.6)) * SCALE)
                base[yy : yy + max(1, SCALE // 3), x0 * SCALE : x1 * SCALE] -= rng.uniform(10, 18)
    # slab joints: a dark groove with a lighter lip on one side
    for x in JOINTS_X:
        xx = x * SCALE + SCALE // 2
        base[:, xx - SCALE // 4 : xx + SCALE // 4] -= 30
        base[:, xx + SCALE // 4 : xx + SCALE // 2] += 6
    rgb = np.stack([base + c for c in CONCRETE], axis=-1)
    return Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB")


def text_mask(text: str, box: tuple[float, float, float, float], flip: bool, size: tuple[int, int]) -> Image.Image:
    """White-on-black mask of text stretched to fill box (pad px), flipped if flip."""
    font = ImageFont.truetype(str(FONT), 400)
    probe = Image.new("L", (400 * len(text), 600))
    ImageDraw.Draw(probe).text((50, 50), text, font=font, fill=255)
    glyphs = probe.crop(probe.getbbox())
    k = SCALE * SS
    w, h = round((box[2] - box[0]) * k), round((box[3] - box[1]) * k)
    glyphs = glyphs.resize((w, h), Image.LANCZOS)
    if flip:  # mirrored top to bottom, still reading left to right, as in the original
        glyphs = glyphs.transpose(Image.FLIP_TOP_BOTTOM)
    mask = Image.new("L", size)
    mask.paste(glyphs, (round(box[0] * k), round(box[1] * k)))
    return mask


def measured_text_box(original: np.ndarray, rows: tuple[int, int], paint) -> tuple[float, float, float, float]:
    """Box of the lettering within rows, ignoring stray light pixels of the concrete."""
    m = paint(original)[rows[0] : rows[1]]
    busy = m.sum(axis=1) > 15
    # the longest run of busy rows is the word (the ring's highlight can add a few rows)
    best, start = (0, 0), None
    for y, b in enumerate(list(busy) + [False]):
        if b and start is None:
            start = y
        elif not b and start is not None:
            best = max(best, (y - start, start))
            start = None
    y0, y1 = best[1], best[1] + best[0]
    xs = np.nonzero(m[y0:y1].sum(axis=0) > 1)[0]
    return (xs.min(), rows[0] + y0, xs.max() + 1, rows[0] + y1)


def is_white(a):
    return a.sum(axis=2) > 560


def is_yellow(a):
    return (a[..., 0] > 170) & (a[..., 1] > 150) & (a[..., 2] < 110)


def paint_masks(name: str, original: np.ndarray, ring, thick) -> tuple[Image.Image, Image.Image]:
    """Masks of the ring and its symbol (pad colour) and of the lettering (always white)."""
    k = SCALE * SS
    size = (128 * k, 128 * k)
    mask = Image.new("L", size)
    d = ImageDraw.Draw(mask)
    x0, y0, x1, y1 = ring
    d.ellipse([x0 * k, y0 * k, x1 * k, y1 * k], fill=255)
    tx, ty = thick
    d.ellipse([(x0 + tx) * k, (y0 + ty) * k, (x1 - tx) * k, (y1 - ty) * k], fill=0)
    if name == "helipad":
        # block H: legs 10 px wide, bar 6 px tall, as measured on the original
        for rx0, ry0, rx1, ry1 in ((43, 49, 53, 79), (73, 49, 83, 79), (53, 61, 73, 67)):
            d.rectangle([rx0 * k, ry0 * k, rx1 * k - 1, ry1 * k - 1], fill=255)
        near = measured_text_box(original, (90, 128), is_white)
        far = measured_text_box(original, (0, 40), is_white)
        word = "HELIPAD"
    else:
        # two arrows meeting tip to tip in the middle of the ring
        cx, tip = 62.5, 63.5
        for sgn in (-1, 1):
            stem = [(cx - 6.5, tip + sgn * 15.5), (cx + 6.5, tip + sgn * 15.5),
                    (cx + 6.5, tip + sgn * 7.5), (cx - 6.5, tip + sgn * 7.5)]
            head = [(cx - 13, tip + sgn * 7.5), (cx + 13, tip + sgn * 7.5), (cx, tip + sgn * 0.5)]
            d.polygon([(x * k, y * k) for x, y in stem], fill=255)
            d.polygon([(x * k, y * k) for x, y in head], fill=255)
        near = measured_text_box(original, (87, 128), is_white)
        far = measured_text_box(original, (0, 41), is_white)
        word = "MEDBAY"
    text = Image.composite(Image.new("L", size, 255), text_mask(word, far, True, size), text_mask(word, near, False, size))
    final = (128 * SCALE, 128 * SCALE)
    return mask.resize(final, Image.LANCZOS), text.resize(final, Image.LANCZOS)


def render_pad(name: str) -> tuple[Image.Image, Image.Image]:
    far_stem, near_stem, colour, ring, thick = PADS[name]
    src = ROOT / "extracted" / GAMES[0] / "assets" / "bitmaps"
    original = np.concatenate(
        [np.asarray(Image.open(src / f"{s}.png").convert("RGB")).astype(int) for s in (far_stem, near_stem)]
    )
    ground = concrete(seed=1 if name == "helipad" else 2)
    symbol, lettering = paint_masks(name, original, ring, thick)
    # worn paint: let some of the concrete grain through, and darken the paint slightly where
    # the concrete is dark
    rng = np.random.default_rng(7)
    n = 128 * SCALE
    wear = np.asarray(Image.fromarray(rng.normal(0, 1, (n // 2, n // 2)).astype(np.float32)).resize((n, n), Image.BICUBIC))
    out = np.asarray(ground, np.float32)
    shade = (out.mean(axis=2, keepdims=True) - CONCRETE[0]) * 0.35
    for mask, col in ((symbol, colour), (lettering, WHITE)):
        alpha = (np.asarray(mask, np.float32) / 255 * np.clip(0.93 + 0.05 * wear, 0, 1))[..., None]
        paint = np.clip(np.array(col, np.float32) + shade, 0, 255)
        out = out * (1 - alpha) + paint * alpha
    img = Image.fromarray(np.clip(out + 0.5, 0, 255).astype(np.uint8), "RGB").filter(ImageFilter.GaussianBlur(0.35))
    img = img.convert("RGBA")
    half = 64 * SCALE
    return img.crop((0, 0, n, half)), img.crop((0, half, n, n))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", help="write PNGs here instead of the assets")
    args = ap.parse_args()
    results = {}
    for name, (far_stem, near_stem, *_rest) in PADS.items():
        far, near = render_pad(name)
        results[far_stem], results[near_stem] = far, near
    if args.preview:
        Path(args.preview).mkdir(parents=True, exist_ok=True)
        for stem, img in results.items():
            img.save(Path(args.preview) / f"{stem}.png")
        return
    for game in GAMES:
        assets = ROOT / "extracted" / game / "assets"
        index = json.loads((assets / "hd.json").read_text())
        for stem, img in results.items():
            dst = assets / "bitmaps_hd" / f"{stem}.webp"
            img.save(dst, "WEBP", quality=90, method=6)
            index[f"bitmaps/{stem}.png"] = {"file": f"bitmaps_hd/{dst.name}", "scale": SCALE}
        (assets / "hd.json").write_text(json.dumps(index, indent=1, sort_keys=True) + "\n")
        print(f"{game}: {len(results)} pad textures")


if __name__ == "__main__":
    main()
