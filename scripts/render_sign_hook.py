"""Renders the lifting eye on top of Rescue Blade's "Secret message" sign (member 3:149
SECRET~1, the sign the cable guy hooks and lifts in mission 2) in 3D, for the
"Graphics: HD" set.

The sign itself (flat black board with text) upscales well; its 14x19 px eye bolt does
not. The eye is modelled in original pixels (x to the right, y down) from the original:
a ring centred at (65, 6) and a short tapered shank down to the board at y 19, in a pale
lavender metal. It is rendered from the front with an orthographic camera and pasted,
at 4x, over the same area of the current HD frame, on the white key colour.

The sign is drawn with Background Transparent ink, so the white around the eye is keyed
out at runtime and the HD outline follows the original's mask (src/engine/render/
KeyedEdges.ts): the model matches the original's silhouette for that reason.

Run it after scripts/upscale_hd_assets.py, which would overwrite this file. It can be
re-run on its own output.

Needs: pip install bpy pillow
Run from the repository root:  python scripts/render_sign_hook.py [--preview DIR]
"""

from __future__ import annotations

import argparse
import math
import sys
from pathlib import Path

import bpy  # noqa: E402
from PIL import Image

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render_pickups import OVERSAMPLE, SCALE, cylinder, look_from, material, reset, setup_render, torus  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STEM = "3_149__SECRET_1"
H = 85  # the sign's height in original pixels
# the window of the original that the eye is drawn in (x0, y0, x1, y1), above the board
WINDOW = (50, 0, 80, 19)


def P(x, y, d=0.0):
    return (x, d, H - y)


def build() -> None:
    metal = material("eye_metal", (0.42, 0.42, 0.66), rough=0.35, metal=0.8)
    ring = torus("eye", 5.6, 1.65, metal)
    ring.rotation_euler = (math.pi / 2, 0, 0)
    ring.location = P(65, 6.1)
    ring.scale = (1.0, 0.88, 1.0)  # x, then (after the turn) height, depth
    # the shank, a little wider where it meets the ring, into the board
    shank = cylinder("shank", 1.75, 7.5, metal, segments=24)
    shank.location = P(65, 15.5)
    collar = cylinder("collar", 2.2, 1.6, metal, segments=24)
    collar.location = P(65, 11.9)
    nut = cylinder("nut", 2.6, 1.0, metal, segments=6)
    nut.location = P(65, 18.6)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", help="write the PNG here instead of the assets")
    args = ap.parse_args()
    reset()
    build()
    x0, y0, x1, y1 = WINDOW
    w, h = x1 - x0, y1 - y0
    loc, rot = look_from(0, 0, P((x0 + x1) / 2, (y0 + y1) / 2), dist=100)
    setup_render(w * SCALE * OVERSAMPLE, h * SCALE * OVERSAMPLE, w, loc, rot,
                 (math.radians(45), 0, math.radians(-35)), sun_energy=3.0, sky=0.6)
    raw = Path("/tmp") / "sign_hook_raw.png"
    bpy.context.scene.render.filepath = str(raw)
    bpy.ops.render.render(write_still=True)
    eye = Image.open(raw).convert("RGBA").resize((w * SCALE, h * SCALE), Image.LANCZOS)
    assets = ROOT / "extracted" / "rescueblade" / "assets"
    dst = assets / "bitmaps_hd" / f"{STEM}.webp"
    sign = Image.open(dst).convert("RGBA")
    box = (x0 * SCALE, y0 * SCALE, x1 * SCALE, y1 * SCALE)
    patch = Image.new("RGBA", eye.size, (255, 255, 255, 255))  # the key colour
    patch.alpha_composite(eye)
    sign.paste(patch, box[:2])
    if args.preview:
        Path(args.preview).mkdir(parents=True, exist_ok=True)
        sign.save(Path(args.preview) / f"{STEM}.png")
        return
    sign.save(dst, "WEBP", quality=92, method=6, alpha_quality=100)
    print(f"rescueblade: {STEM} eye")


if __name__ == "__main__":
    main()
