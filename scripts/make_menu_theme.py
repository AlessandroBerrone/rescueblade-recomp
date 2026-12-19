"""Synthesises the main-menu theme (60 s loop, 120 BPM, D minor) and writes it as MP3.

Usage: python scripts/make_menu_theme.py [out.mp3]
Default output: web/public/audio/menu-theme.mp3. Needs numpy, scipy and ffmpeg (libmp3lame).
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from scipy.io import wavfile

sr = 44100
duration = 60.0
N = int(sr * duration)
t = np.arange(N) / sr
mix = np.zeros((N, 2), dtype=np.float64)


def midi_freq(n):
    return 440.0 * 2 ** ((n - 69) / 12)


def add_voice(start, dur, midi, amp=0.1, wave="saw", pan=0.0, attack=0.015, release=0.12, detune=0.0, cutoff=None):
    i0 = int(start * sr)
    i1 = min(N, int((start + dur) * sr))
    if i1 <= i0:
        return
    tt = np.arange(i1 - i0) / sr
    f = midi_freq(midi)
    ph = 2 * np.pi * f * tt
    if wave == "saw":
        x = 2 * ((f * tt) % 1) - 1
        if detune:
            x = 0.6 * x + 0.4 * (2 * ((f * (1 + detune) * tt) % 1) - 1)
    elif wave == "square":
        x = np.sign(np.sin(ph))
    elif wave == "triangle":
        x = 2 / np.pi * np.arcsin(np.sin(ph))
    else:
        x = np.sin(ph)
    a = min(int(attack * sr), len(x))
    r = min(int(release * sr), len(x))
    env = np.ones(len(x))
    if a > 0:
        env[:a] = np.linspace(0, 1, a)
    if r > 0:
        env[-r:] *= np.linspace(1, 0, r)
    x = x * env * amp
    # subtle stereo spread
    l = np.sqrt((1 - pan) / 2) * x
    rch = np.sqrt((1 + pan) / 2) * x
    mix[i0:i1, 0] += l
    mix[i0:i1, 1] += rch


def add_kick(start, amp=0.32):
    i0 = int(start * sr)
    length = int(0.42 * sr)
    i1 = min(N, i0 + length)
    tt = np.arange(i1 - i0) / sr
    freq = 48 + 105 * np.exp(-tt * 19)
    phase = 2 * np.pi * np.cumsum(freq) / sr
    env = np.exp(-tt * 10)
    x = np.sin(phase) * env * amp
    mix[i0:i1, 0] += x * 0.707
    mix[i0:i1, 1] += x * 0.707


def add_snare(start, amp=0.15):
    i0 = int(start * sr)
    length = int(0.24 * sr)
    i1 = min(N, i0 + length)
    tt = np.arange(i1 - i0) / sr
    rng = np.random.default_rng(int(start * 10000) + 42)
    noise = rng.standard_normal(len(tt))
    tone = np.sin(2 * np.pi * 185 * tt)
    x = (0.78 * noise + 0.22 * tone) * np.exp(-tt * 18) * amp
    mix[i0:i1, 0] += x * 0.707
    mix[i0:i1, 1] += x * 0.707


def add_hat(start, amp=0.055, dur=0.065, pan=0):
    i0 = int(start * sr)
    i1 = min(N, i0 + int(dur * sr))
    if i1 <= i0:
        return
    tt = np.arange(i1 - i0) / sr
    rng = np.random.default_rng(int(start * 100000) + 7)
    noise = rng.standard_normal(len(tt))
    # bright, short noise tick
    x = (noise - np.roll(noise, 1)) * np.exp(-tt * 48) * amp
    mix[i0:i1, 0] += x * np.sqrt((1 - pan) / 2)
    mix[i0:i1, 1] += x * np.sqrt((1 + pan) / 2)


# Arrangement: 120 BPM, 30 bars; harmonic cycle Dm - Bb - F - C
bpm = 120
beat = 60 / bpm
bar = 4 * beat
chords = [
    ([50, 57, 62, 65], 38),  # Dm
    ([46, 53, 58, 62], 34),  # Bb
    ([41, 48, 53, 57], 29),  # F
    ([48, 55, 60, 64], 36),  # C
]
# warm evolving chord pads, recurring every 4 bars
for bar_idx in range(30):
    chord, root = chords[bar_idx % 4]
    start = bar_idx * bar
    for j, note in enumerate(chord):
        add_voice(start, bar * 0.96, note + 12, amp=0.026, wave="triangle",
                  pan=(-0.45 + 0.3 * j), attack=0.35, release=0.35)
        add_voice(start, bar * 0.96, note + 24, amp=0.010, wave="sine",
                  pan=(0.4 - 0.2 * j), attack=0.45, release=0.3)
    # bass eighth-note pulse, with occasional octave lift
    for k in range(8):
        bt = start + k * beat / 2
        bass = root + (12 if k == 7 and bar_idx % 2 else 0)
        add_voice(bt, beat * 0.43, bass, amp=0.105, wave="saw", pan=-0.08,
                  attack=0.008, release=0.045)
    # drums: four-on-floor with snare/clap on 2 and 4
    for k in range(4):
        add_kick(start + k * beat, 0.24 if bar_idx % 4 else 0.27)
        if k in (1, 3):
            add_snare(start + k * beat, 0.12)
    for k in range(8):
        add_hat(start + k * beat / 2, 0.035 if k % 2 == 0 else 0.048, pan=(-0.2 if k % 2 == 0 else 0.2))
    # open hat lift at bar ends
    if bar_idx % 2 == 1:
        add_hat(start + 3.5 * beat, 0.075, dur=0.13, pan=0.25)

# Original melodic hook in D minor / F major colour, 2-bar phrase with variation
motif = [
    (0, 74, .5), (.5, 77, .5), (1, 81, .75), (1.75, 79, .25),
    (2, 77, .5), (2.5, 74, .5), (3, 72, .5), (3.5, 74, .5),
    (4, 77, .5), (4.5, 81, .5), (5, 84, .75), (5.75, 81, .25),
    (6, 79, .5), (6.5, 77, .5), (7, 74, 1.0),
]
# motif starts every 4 bars; varied octave/ending every other cycle
for phrase in range(7):
    base_bar = phrase * 4
    if base_bar >= 30:
        break
    base = base_bar * bar
    for step, note, beats in motif:
        st = base + step * beat
        if st >= duration:
            continue
        nn = note + (12 if phrase == 2 and step in (2, 5) else 0)
        add_voice(st, min(beats * beat * 0.88, duration - st), nn, amp=0.075,
                  wave="saw", pan=0.12, attack=0.012, release=0.10, detune=0.003)
        # quiet octave shimmer
        add_voice(st, min(beats * beat * 0.8, duration - st), nn + 12, amp=0.018,
                  wave="triangle", pan=-0.22, attack=0.02, release=0.12)

# Add a few syncopated response notes in the middle section
for phrase in (2, 3, 5, 6):
    base = phrase * 4 * bar
    for offset, note in [(1.25, 69), (2.75, 72), (5.25, 74), (6.75, 72)]:
        st = base + offset * beat
        if st < duration:
            add_voice(st, 0.22, note, amp=0.038, wave="triangle", pan=-0.35, attack=0.01, release=0.12)

# Soft stereo delay-like echo for synth ambience
dry = mix.copy()
delay = int(0.19 * sr)
mix[delay:, 0] += dry[:-delay, 1] * 0.11
mix[delay:, 1] += dry[:-delay, 0] * 0.11

# Gentle saturation and peak normalization
mix = np.tanh(mix * 1.35)
peak = np.max(np.abs(mix))
mix = mix / (peak * 1.03)
# Very short cyclic crossfade to ensure seamless join
xf = int(0.12 * sr)
tail = mix[-xf:].copy()
head = mix[:xf].copy()
fade = np.linspace(0, 1, xf)[:, None]
mix[-xf:] = tail * (1 - fade) + head * fade

repo = Path(__file__).resolve().parent.parent
out = Path(sys.argv[1]) if len(sys.argv) > 1 else repo / "web" / "public" / "audio" / "menu-theme.mp3"
out.parent.mkdir(parents=True, exist_ok=True)
with tempfile.TemporaryDirectory() as tmp:
    wav_path = Path(tmp) / "menu-theme.wav"
    wavfile.write(str(wav_path), sr, (np.clip(mix, -1, 1) * 32767).astype(np.int16))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(wav_path),
                    "-codec:a", "libmp3lame", "-b:a", "160k", str(out)], check=True)
print("Created:", out, f"({out.stat().st_size / 1024 / 1024:.1f} MB)")
