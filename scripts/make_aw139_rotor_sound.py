"""Synthesises the AW139's engine/rotor loop and writes it as a seamless WAV.

The original game has one engine loop ("copterengine", cast member 7) for the HH-65: a
four-blade Dolphin with a fenestron. The AW139 gets its own sound, built here:

- main rotor with five blades: a deeper, fuller thump at 5 x 4.5 = 22.5 per second, with a
  once-per-revolution swell (one side of the disc is always louder to a listener);
- a conventional four-blade tail rotor: a low buzz instead of the fenestron's whine;
- two turbines slightly out of tune with each other (a slow beat in the whine), quiet;
- rotor-wash noise, kept low in pitch.

Every part repeats exactly over the loop: tones have a whole number of cycles in it, the
blade pulses wrap around its end and the noise is filtered in the frequency domain, so the
loop joins with no click. Only numpy is needed.

Usage: python scripts/make_aw139_rotor_sound.py [out.wav]
Default output: web/public/audio/aw139-rotor.wav.
"""
import sys
import wave
from pathlib import Path

import numpy as np

SR = 22050
LOOP_SEC = 2.0
N = int(SR * LOOP_SEC)
t = np.arange(N) / SR
rng = np.random.default_rng(139)

REV_HZ = 4.5  # main rotor turns per second: 9 whole turns in the loop
BLADES = 5
BLADE_HZ = REV_HZ * BLADES  # 22.5 blade passes a second
TAIL_BLADE_HZ = 103.5  # four-blade tail rotor, about 5.2 times the main rotor's speed

# Loudness of the original copterengine loop, so the two helicopters sound equally loud.
TARGET_RMS = 0.09


def circular_filter(x, lo=None, hi=None, slope=1.0):
    """Band-limits a loop in the frequency domain; the result still repeats seamlessly."""
    spec = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    g = np.ones_like(f)
    if lo:
        g *= 1 / np.sqrt(1 + (lo / np.maximum(f, 1e-6)) ** (4 * slope))
    if hi:
        g *= 1 / np.sqrt(1 + (f / hi) ** (4 * slope))
    return np.fft.irfft(spec * g, len(x))


def tone(freq, amp, phase=0.0):
    assert abs(freq * LOOP_SEC - round(freq * LOOP_SEC)) < 1e-9, f"{freq} Hz does not loop"
    return amp * np.sin(2 * np.pi * freq * t + phase)


def pulse_train(rate_hz, shape, gains):
    """Adds `shape` at every pulse time, wrapping past the loop's end back to its start."""
    out = np.zeros(N)
    count = int(round(rate_hz * LOOP_SEC))
    for k in range(count):
        start = int(round(k * SR / rate_hz))
        idx = (start + np.arange(len(shape))) % N
        np.add.at(out, idx, gains[k] * shape)
    return out


mix = np.zeros(N)

# --- Main rotor blade thumps -------------------------------------------------------------
tau = np.arange(int(0.045 * SR)) / SR
thump = np.sin(2 * np.pi * 58 * tau) * np.exp(-tau / 0.014) * (1 - np.exp(-tau / 0.0015))
slap_noise = circular_filter(rng.standard_normal(len(tau)), lo=90, hi=650)
slap = slap_noise * np.exp(-tau / 0.007) * (1 - np.exp(-tau / 0.0008))
slap /= np.abs(slap).max()
blade = thump + 0.45 * slap

n_pulses = int(round(BLADE_HZ * LOOP_SEC))
per_blade = 1 + 0.08 * rng.standard_normal(BLADES)  # each blade a little different, every turn
gains = []
for k in range(n_pulses):
    ang = 2 * np.pi * k / BLADES
    gains.append(per_blade[k % BLADES] * (1 + 0.32 * np.cos(ang)))  # advancing-side swell
mix += pulse_train(BLADE_HZ, blade, np.array(gains))

# Steady rotor drone: harmonics of the blade rate, under the thumps.
for n, a in [(2, 0.30), (3, 0.22), (4, 0.10), (5, 0.06)]:
    mix += tone(BLADE_HZ * n, a * 0.5, phase=rng.uniform(0, 2 * np.pi))

# --- Tail rotor: four blades, a low buzz ---------------------------------------------------
tail = np.zeros(N)
for n, a in [(1, 1.0), (2, 0.55), (3, 0.3), (4, 0.18), (5, 0.1)]:
    tail += tone(TAIL_BLADE_HZ * n, a, phase=rng.uniform(0, 2 * np.pi))
tail *= 1 + 0.25 * np.cos(2 * np.pi * REV_HZ * t)
mix += 0.06 * tail

# --- Turbines and gearbox ------------------------------------------------------------------
whine = tone(2980.0, 1.0) + tone(2986.5, 0.8) + tone(1490.0, 0.35) + tone(5960.0, 0.15)
mix += 0.012 * whine
mix += 0.008 * tone(1137.5, 1.0)  # main gearbox

# --- Rotor wash ----------------------------------------------------------------------------
wash = circular_filter(rng.standard_normal(N), lo=40, hi=900)
wash *= 1 + 0.4 * np.cos(2 * np.pi * BLADE_HZ * t - 0.6)  # the air pulses with the blades
mix += 0.12 * wash / wash.std()

# --- Finish --------------------------------------------------------------------------------
mix = circular_filter(mix, lo=30, hi=6500)
mix *= TARGET_RMS / np.sqrt(np.mean(mix**2))
peak = np.abs(mix).max()
if peak > 0.9:
    mix *= 0.9 / peak

out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "web/public/audio/aw139-rotor.wav"
out.parent.mkdir(parents=True, exist_ok=True)
with wave.open(str(out), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((np.clip(mix, -1, 1) * 32767).astype("<i2").tobytes())
print(f"wrote {out} ({LOOP_SEC} s, rms {np.sqrt(np.mean(mix**2)):.3f}, peak {np.abs(mix).max():.3f})")
