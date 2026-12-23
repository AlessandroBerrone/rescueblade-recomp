"""Composes and renders the music of the levels: one looping track per level, and one for Bermuda.

Usage: python scripts/make_level_music.py [helipads cable-guy ... bermuda] [--out DIR] [--stems DIR]
Default output: web/public/audio/<name>.mp3. Needs numpy, scipy, ffmpeg (libmp3lame), fluidsynth and the
Fluid R3 GM sound font (MIT licence; Debian/Ubuntu: apt install fluidsynth fluid-soundfont-gm).

The scores are in level_music/tracks.py, their notation in score.py, the sound in render.py.
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from scipy.io import wavfile

from level_music.render import OVERLAP_SEC, SR, render
from level_music.tracks import TRACKS

REPO = Path(__file__).resolve().parent.parent


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("names", nargs="*", metavar="track", help=f"any of {', '.join(TRACKS)} (default: all)")
    ap.add_argument("--out", type=Path, default=REPO / "web" / "public" / "audio")
    ap.add_argument("--stems", type=Path, help="also save each part's audio there (.npy), to check the mix")
    args = ap.parse_args()
    if unknown := set(args.names) - set(TRACKS):
        ap.error(f"unknown track: {', '.join(sorted(unknown))}")
    args.out.mkdir(parents=True, exist_ok=True)
    for name in args.names or TRACKS:
        track = TRACKS[name]()
        stems = args.stems and args.stems / name
        if stems:
            stems.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            mix = render(track, tmp, stems)
            mix = np.concatenate([mix, mix[:int(OVERLAP_SEC * SR)]])
            wavfile.write(tmp / "mix.wav", SR, (np.clip(mix, -1, 1) * 32767).astype(np.int16))
            out = args.out / f"{name}.mp3"
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(tmp / "mix.wav"),
                            "-codec:a", "libmp3lame", "-b:a", "160k", str(out)], check=True)
        print(f"{out}: loop of {track.seconds:.4f} s, {out.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
