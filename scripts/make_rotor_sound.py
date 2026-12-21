"""Synthesises the player helicopters' engine/rotor loops and writes them as seamless WAVs.

The original game has one engine loop ("copterengine", cast member 7) for every helicopter.
Each helicopter gets its own sound, built here from the same parts:

- the main rotor: one thump per blade pass, with a once-per-revolution swell (one side of the
  disc is always louder to a listener);
- the tail: a conventional rotor's low buzz (AW139) or a fenestron's whine (HH-65);
- two turbines slightly out of tune with each other (a slow beat in the whine), quiet;
- rotor-wash noise, kept low in pitch.

  aw139: five blades, 4.5 turns a second (22.5 thumps), deep thump, four-blade tail rotor.
  hh65:  four blades, 4 turns a second (16 thumps, the original loop's beat), lighter thump,
         fenestron whine around 870 Hz (where the original loop has its own).
  seaking: the yellow helicopters to avoid; five slow blades (17.5 thumps), heavy whop,
         louder turbines. Played by the game at a volume and pan that follow its distance.

Every part repeats exactly over the loop: tones have a whole number of cycles in it, the
blade pulses wrap around its end and the noise is filtered in the frequency domain, so the
loop joins with no click. Only numpy is needed.

Usage: python scripts/make_rotor_sound.py aw139|hh65|seaking [out.wav]
Default output: web/public/audio/<copter>-rotor.wav.
"""
import sys
import wave
from pathlib import Path

import numpy as np

SR = 22050
LOOP_SEC = 2.0
N = int(SR * LOOP_SEC)
t = np.arange(N) / SR

# Per helicopter: main rotor, blade thump, tail, turbines (every frequency loops in LOOP_SEC).
COPTERS = {
    "aw139": dict(
        seed=139, rev_hz=4.5, blades=5, thump_hz=58, thump_decay=0.014, slap=0.45,
        # Matched to the HH-65 by loudness (EBU R128), full range and through a phone speaker.
        presence_db=10, level_db=0.1,
        tail=("rotor", 103.5),  # four-blade tail rotor, about 5.2 times the main rotor's speed
        turbines=(2980.0, 2986.5), gearbox=1137.5,
    ),
    "hh65": dict(
        seed=65, rev_hz=4.0, blades=4, thump_hz=72, thump_decay=0.011, slap=0.65,
        tail=("fenestron", 870.0),  # eleven-blade shrouded fan: a high, steady whine
        turbines=(3420.0, 3427.5), gearbox=1290.0,
    ),
    # The yellow helicopters to avoid (a Sea King): a big, slow five-blade rotor with a heavy
    # "whop", and loud turbines, so it is told apart from the player's own helicopter.
    "seaking": dict(
        seed=61, rev_hz=3.5, blades=5, thump_hz=48, thump_decay=0.02, slap=0.85,
        tail=("rotor", 80.0), turbines=(3650.0, 3658.5), gearbox=980.0, whine=0.03,
    ),
}

# Loudness of the original copterengine loop, so every helicopter sounds equally loud.
TARGET_RMS = 0.09
PRESENCE_BAND = (180.0, 900.0)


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


def synth(p):
    rng = np.random.default_rng(p["seed"])
    blade_hz = p["rev_hz"] * p["blades"]
    mix = np.zeros(N)

    # --- Main rotor blade thumps -------------------------------------------------------------
    tau = np.arange(int(0.045 * SR)) / SR
    thump = np.sin(2 * np.pi * p["thump_hz"] * tau) * np.exp(-tau / p["thump_decay"]) * (1 - np.exp(-tau / 0.0015))
    slap_noise = circular_filter(rng.standard_normal(len(tau)), lo=90, hi=650)
    slap = slap_noise * np.exp(-tau / 0.007) * (1 - np.exp(-tau / 0.0008))
    slap /= np.abs(slap).max()
    blade = thump + p["slap"] * slap

    n_pulses = int(round(blade_hz * LOOP_SEC))
    per_blade = 1 + 0.08 * rng.standard_normal(p["blades"])  # each blade a little different, every turn
    gains = []
    for k in range(n_pulses):
        ang = 2 * np.pi * k / p["blades"]
        gains.append(per_blade[k % p["blades"]] * (1 + 0.32 * np.cos(ang)))  # advancing-side swell
    mix += pulse_train(blade_hz, blade, np.array(gains))

    # Steady rotor drone: harmonics of the blade rate, under the thumps.
    for n, a in [(2, 0.30), (3, 0.22), (4, 0.10), (5, 0.06)]:
        mix += tone(blade_hz * n, a * 0.5, phase=rng.uniform(0, 2 * np.pi))

    # --- Tail -----------------------------------------------------------------------------------
    kind, tail_hz = p["tail"]
    tail = np.zeros(N)
    if kind == "rotor":  # four blades: a low buzz
        for n, a in [(1, 1.0), (2, 0.55), (3, 0.3), (4, 0.18), (5, 0.1)]:
            tail += tone(tail_hz * n, a, phase=rng.uniform(0, 2 * np.pi))
        tail *= 1 + 0.25 * np.cos(2 * np.pi * p["rev_hz"] * t)
        mix += 0.06 * tail
    else:  # fenestron: the fan's blade-pass whine, a little rough, plus its airflow hiss
        for n, a in [(1, 1.0), (2, 0.35), (3, 0.12)]:
            tail += tone(tail_hz * n, a, phase=rng.uniform(0, 2 * np.pi))
            tail += tone(tail_hz * n + 6.0, 0.4 * a, phase=rng.uniform(0, 2 * np.pi))
        tail *= 1 + 0.2 * np.cos(2 * np.pi * p["rev_hz"] * t)
        hiss = circular_filter(rng.standard_normal(N), lo=600, hi=2400)
        mix += 0.05 * tail + 0.03 * hiss / hiss.std()

    # --- Turbines and gearbox ------------------------------------------------------------------
    f1, f2 = p["turbines"]
    whine = tone(f1, 1.0) + tone(f2, 0.8) + tone(f1 / 2, 0.35) + tone(f1 * 2, 0.15)
    mix += p.get("whine", 0.012) * whine
    mix += 0.008 * tone(p["gearbox"], 1.0)  # main gearbox

    # --- Rotor wash ----------------------------------------------------------------------------
    wash = circular_filter(rng.standard_normal(N), lo=40, hi=900)
    wash *= 1 + 0.4 * np.cos(2 * np.pi * blade_hz * t - 0.6)  # the air pulses with the blades
    mix += 0.12 * wash / wash.std()

    # --- Finish --------------------------------------------------------------------------------
    mix = circular_filter(mix, lo=30, hi=6500)
    # Upper-bass "presence": phone speakers barely play below ~250 Hz, so a sound whose
    # weight sits in the deep bass sounds quieter there; this lifts the thump's harmonics.
    presence_db = p.get("presence_db", 0.0)
    if presence_db:
        mix += (10 ** (presence_db / 20) - 1) * circular_filter(mix, lo=PRESENCE_BAND[0], hi=PRESENCE_BAND[1])
    mix *= TARGET_RMS / np.sqrt(np.mean(mix**2))
    mix *= 10 ** (p.get("level_db", 0.0) / 20)
    peak = np.abs(mix).max()
    if peak > 0.9:
        mix *= 0.9 / peak
    return mix


copter = sys.argv[1] if len(sys.argv) > 1 else ""
if copter not in COPTERS:
    sys.exit(f"usage: make_rotor_sound.py {'|'.join(COPTERS)} [out.wav]")
mix = synth(COPTERS[copter])
out = Path(sys.argv[2]) if len(sys.argv) > 2 else Path(__file__).resolve().parent.parent / f"web/public/audio/{copter}-rotor.wav"
out.parent.mkdir(parents=True, exist_ok=True)
with wave.open(str(out), "wb") as w:
    w.setnchannels(1)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((np.clip(mix, -1, 1) * 32767).astype("<i2").tobytes())
print(f"wrote {out} ({LOOP_SEC} s, rms {np.sqrt(np.mean(mix**2)):.3f}, peak {np.abs(mix).max():.3f})")
