"""Restores the original games' sounds and writes them to web/public/audio/clean/.

The extracted WAVs (extracted/<game>/assets/sounds) stay as they are. They are 16 kHz decodes
of heavily compressed sounds: RescueBlade's copies stop at 4.8 kHz, Bermuda Triangle's at
7.4 kHz, both have holes in the treble, many are clipped, and some have hiss or clicks.

For each sound, in this order:

1. source: the two games share most recordings, sample for sample, so both use Bermuda's
   better copy (real treble, nothing invented);
2. declip: samples stuck at full scale are rebuilt from the sound around them;
3. hiss: lowered (never gated) in the sounds that have a pause to measure it in; noise-like
   effects such as wind, flames and water are left alone;
4. treble: the holes and the octave the codec cut off are filled, quietly, with harmonics of
   the sound's own upper mids, following the slope it already has;
5. ends: loops are joined with a crossfade, other sounds start and stop without a click;
6. level: matched to the original (rebuilt peaks cost up to about 1 dB), so the balance between sounds does not change.

One-shot sounds keep their exact length: the game waits for some of them to end.

Writes 32 kHz mono FLACs, one per distinct sound, and web/src/engine/audio/cleanSounds.json,
which maps each game's cast members to them. Needs numpy and ffmpeg.

Usage: python scripts/clean_sounds.py [--only 57,64] [--out DIR]
"""
import argparse
import json
import re
import subprocess
import wave
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
INDEX = ROOT / "web/src/engine/audio/cleanSounds.json"
SR_IN, SR = 16000, 32000

# The same recording under another member number: RescueBlade member -> Bermuda member.
SAME_AS = {79: 88}
# Bermuda reuses these member numbers for other sounds.
RESCUEBLADE_ONLY = {9, 71, 76, 77, 78, 80, 81, 82, 84, 85, 86, 87}
# Replaced by the recreated rotor loops (make_rotor_sound.py).
SKIP = {7}
# Noise is the sound here: hiss reduction would eat it.
NOISY = {6, 10, 13, 14, 20, 21, 27, 28, 30, 31, 33, 38, 41, 42}
NOISY_RESCUEBLADE = {71, 78, 81}
NOISY_BERMUDA = {71, 84, 85, 86, 87, 93, 94, 98}

HISS_MAX_DB = 10.0
LOOP_JOIN_SEC = 0.05
EASE_MAX_DB = 1.0
PEAK_KNEE, PEAK_TOP = 0.8, 0.98
REBUILT_PEAK = 1.5  # how far past full scale a clipped peak may be rebuilt
TREBLE_DB = -18.0  # fill level against the line through the mids: more sounds raspy on phones


def read_wav(path):
    with wave.open(str(path)) as w:
        assert (w.getframerate(), w.getnchannels(), w.getsampwidth()) == (SR_IN, 1, 2), path
        return np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(float) / 32768


# --- Short-time spectra ---------------------------------------------------------------------

def stft(x, size, hop):
    win = np.sin(np.pi * (np.arange(size) + 0.5) / size)
    pad = np.concatenate([np.zeros(size), x, np.zeros(2 * size)])
    count = (len(pad) - size) // hop + 1
    idx = np.arange(size)[None, :] + hop * np.arange(count)[:, None]
    return np.fft.rfft(pad[idx] * win, axis=1)


def istft(spec, size, hop, length):
    win = np.sin(np.pi * (np.arange(size) + 0.5) / size)
    frames = np.fft.irfft(spec, size, axis=1) * win
    out = np.zeros(hop * (len(frames) - 1) + size)
    norm = np.zeros_like(out)
    for i, fr in enumerate(frames):
        out[i * hop:i * hop + size] += fr
        norm[i * hop:i * hop + size] += win ** 2
    return (out / np.maximum(norm, 1e-3))[size:size + length]


def smooth(a, width, axis):
    """Moving average with edge values repeated."""
    if width < 2:
        return a
    half = width // 2
    pad = [(0, 0)] * a.ndim
    pad[axis] = (half + 1, half)
    c = np.cumsum(np.pad(a, pad, mode="edge"), axis=axis)
    n = c.shape[axis]
    span = 2 * half + 1
    return (np.take(c, range(span, n), axis) - np.take(c, range(0, n - span), axis)) / span


# --- Steps ------------------------------------------------------------------------------------

def declip(x, steps=120):
    """Rebuilds full-scale samples: the sparsest spectrum that agrees with every other sample."""
    hi, lo = x >= 0.999, x <= -0.999
    bad = hi | lo
    if not bad.any():
        return x
    y = x.copy()
    top = np.abs(stft(x, 512, 128)).max()
    for thr in np.geomspace(top * 0.3, top * 0.0005, steps):
        spec = stft(y, 512, 128)
        spec[np.abs(spec) < thr] = 0
        est = istft(spec, 512, 128, len(x))
        y[hi] = np.clip(est[hi], 1.0, REBUILT_PEAK)
        y[lo] = np.clip(est[lo], -REBUILT_PEAK, -1.0)
    return y


def reduce_hiss(x):
    """Lowers steady noise by up to HISS_MAX_DB, measured in the sound's own quietest moments."""
    size, hop = 512, 128
    spec = stft(x, size, hop)
    power = np.abs(spec) ** 2
    inside = slice(size // hop, max(size // hop + 1, len(spec) - 2 * size // hop - 3))
    level = power[inside].sum(axis=1)
    quiet = level <= np.percentile(level, 10)
    if 10 * np.log10(level[quiet].mean() / level.max() + 1e-12) > -25:
        return x  # never quiet: what is there belongs to the sound
    noise = smooth(power[inside][quiet].mean(axis=0), 9, 0)
    snr = smooth(power, 3, 0) / (noise * 2.0 + 1e-15)
    gain = np.clip(1 - 1 / np.maximum(snr, 1e-6), 10 ** (-HISS_MAX_DB / 20), 1)
    gain = smooth(smooth(gain, 5, 0), 5, 1)  # no "musical" twinkling
    return istft(spec * gain, size, hop, len(x))


def upsample2(x):
    pad = 1024
    y = np.pad(x, pad)
    if len(y) % 2:
        y = np.append(y, 0.0)
    spec = np.fft.rfft(y)
    out = np.fft.irfft(np.concatenate([spec, np.zeros(len(y) // 2)]), 2 * len(y)) * 2
    return out[2 * pad:2 * pad + 2 * len(x)]


def fill_treble(x):
    """`x` at 32 kHz. Adds only what is missing under a falling line drawn through the mids."""
    size, hop = 1024, 256
    f = np.fft.rfftfreq(size, 1 / SR)
    whole = np.fft.rfftfreq(len(x), 1 / SR)
    band = np.fft.irfft(np.fft.rfft(x) * ((whole > 1800) & (whole < 7400)), len(x))
    # Rectifying makes multiples of what is there, so voices and tones stay in tune.
    bright = np.abs(band) + 0.5 * band * np.abs(band) / (np.abs(band).max() + 1e-9)

    spec, extra = stft(x, size, hop), stft(bright, size, hop)
    mag = np.sqrt(smooth(np.abs(spec) ** 2, 13, 1)) + 1e-9
    white = extra / (np.sqrt(smooth(np.abs(extra) ** 2, 13, 1)) + 1e-9)

    fit = (f > 1500) & (f < 4500)
    octave = np.log2(np.maximum(f, 1) / 4500)
    db = 20 * np.log10(mag)
    o = octave[fit] - octave[fit].mean()
    slope = np.clip((db[:, fit] * o).sum(axis=1) / (o ** 2).sum(), -30, -9)
    level = db[:, (f > 3000) & (f < 4500)].mean(axis=1)
    line = level[:, None] + slope[:, None] * np.maximum(octave, 0)[None, :] + TREBLE_DB
    line -= 12 * np.maximum(np.log2(np.maximum(f, 1) / 9000), 0)[None, :]
    target = 10 ** (smooth(line, 3, 0) / 20)

    missing = np.sqrt(np.maximum(target ** 2 - mag ** 2, 0))
    missing *= np.clip((f - 4500) / 400, 0, 1) * np.clip((14500 - f) / 2500, 0, 1)
    return istft(spec + white * missing, size, hop, len(x))


def join_loop(x):
    """Folds the last moments into the first ones, so the end runs into the start."""
    n = int(LOOP_JOIN_SEC * SR)
    out = x[:-n].copy()
    ang = np.linspace(0, np.pi / 2, n)
    out[:n] = x[:n] * np.sin(ang) + x[-n:] * np.cos(ang)
    return out


def soften_ends(x):
    x = x.copy()
    for part, sec in ((x, 0.0005), (x[::-1], 0.006)):
        n = int(sec * SR)
        part[:n] *= 0.5 - 0.5 * np.cos(np.pi * np.arange(n) / n)
    return x


def ease_peaks(x, loop):
    """Fits rebuilt peaks under full scale without a rasp.

    A gain that follows single peaks shakes at the pitch of a voice, which a phone speaker
    turns into crackle. So the gain moves slowly, by EASE_MAX_DB at most, and the few peaks
    still too tall are rounded off.
    """
    half = int(0.04 * SR)
    if loop:  # the gain must meet itself at the join
        x = np.concatenate([x[-4 * half:], x, x[:4 * half]])
    need = np.clip(PEAK_KNEE / np.maximum(np.abs(x), 1e-9), 10 ** (-EASE_MAX_DB / 20), 1)
    lowest = np.lib.stride_tricks.sliding_window_view(np.pad(need, half, mode="edge"), 2 * half + 1).min(axis=1)
    y = x * smooth(smooth(lowest, half, 0), half, 0)
    over = np.maximum(np.abs(y) - PEAK_KNEE, 0)
    room = PEAK_TOP - PEAK_KNEE
    y = np.where(over > 0, np.sign(y) * (PEAK_KNEE + room * np.tanh(over / room)), y)
    return y[4 * half:-4 * half] if loop else y


def mid_rms(x, rate):
    """Level in the band both the original and the cleaned sound have."""
    spec = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / rate)
    spec[(f < 60) | (f > 4500)] = 0
    return np.sqrt(np.mean(np.fft.irfft(spec, len(x)) ** 2))


def clean(source, original, noisy, loop):
    x = declip(source)
    spec = np.fft.rfft(x)  # rumble and DC offset
    f = np.fft.rfftfreq(len(x), 1 / SR_IN)
    x = np.fft.irfft(spec * (f / 25) ** 2 / (1 + (f / 25) ** 2), len(x))
    if not noisy:
        x = reduce_hiss(x)
    x = fill_treble(upsample2(x))
    x = join_loop(x) if loop else soften_ends(x)
    return ease_peaks(x * mid_rms(original, SR_IN) / mid_rms(x, SR), loop)


# --- Files --------------------------------------------------------------------------------------

def write_flac(x, path):
    pcm = np.round(np.clip(x, -1, 1) * 32767).astype("<i2").tobytes()
    subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-f", "s16le", "-ar", str(SR), "-ac", "1", "-i", "-",
         "-map_metadata", "-1", "-fflags", "+bitexact", "-flags:a", "+bitexact",
         "-compression_level", "12", str(path)],
        input=pcm, check=True)


def game_sounds(game):
    base = ROOT / "extracted" / game / "assets"
    manifest = json.loads((base / "manifest.json").read_text())
    return {m["member"]: (base / m["file"], bool(m["sound"]["loop"]), m["name"])
            for m in manifest["members"] if m["type"] == 6 and m.get("file")}


def run(job):
    source, noisy, loop, out = job
    x = read_wav(source)
    y = clean(x, x, noisy, loop)
    write_flac(y, out)
    return f"{out.name}: {len(y) / SR:.2f} s, {(np.abs(x) >= 0.999).sum()} clipped samples rebuilt"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma separated member numbers")
    ap.add_argument("--out", type=Path, default=ROOT / "web/public/audio/clean")
    args = ap.parse_args()
    only = {int(n) for n in args.only.split(",")} if args.only else None
    args.out.mkdir(parents=True, exist_ok=True)

    games = {g: game_sounds(g) for g in ("rescueblade", "bermuda")}
    index, jobs, by_content = {"rescueblade": {}, "bermuda": {}}, {}, {}
    for game in ("bermuda", "rescueblade"):
        for member in sorted(games[game]):
            if member in SKIP:
                continue
            own = game == "bermuda" or member in RESCUEBLADE_ONLY
            source_game = game if own else "bermuda"
            source_member = member if own else SAME_AS.get(member, member)
            source, _, name = games[source_game][source_member]
            loop = games[game][member][1]
            key = (source.read_bytes(), loop)  # some members are copies of each other
            if key not in by_content:
                slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
                file = f"{source_game[0]}{source_member:03d}-{slug}.flac"
                noisy = source_member in NOISY | (NOISY_BERMUDA if source_game == "bermuda" else NOISY_RESCUEBLADE)
                by_content[key] = file
                if only is None or source_member in only:
                    jobs[file] = (source, noisy, loop, args.out / file)
            index[game][str(member)] = by_content[key]

    with ProcessPoolExecutor() as pool:
        for line in pool.map(run, jobs.values()):
            print(line)
    if only is None and args.out == ap.get_default("out"):
        for old in args.out.glob("*.flac"):
            if old.name not in jobs:
                old.unlink()
        INDEX.write_text(json.dumps(index, indent=1) + "\n")
    print(f"{len(jobs)} sounds")


if __name__ == "__main__":
    main()
