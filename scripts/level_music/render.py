"""Turns the scores of the level music into audio: synths, sound font, room, mix."""
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from scipy.io import wavfile
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from scipy.signal import butter, fftconvolve, sosfilt

SR = 44100
SOUND_FONT = "/usr/share/sounds/sf2/FluidR3_GM.sf2"
LOUDNESS = -16.0  # LUFS, as the menu theme
PEAK = 0.80       # leaves room for what MP3 adds to the peaks
# The file goes on past the loop point, so the loop is seamless wherever a decoder starts it.
OVERLAP_SEC = 0.3

# ---------------------------------------------------------------- synths: one note each, mono


def hz(pitch):
    return 440.0 * 2 ** ((pitch - 69) / 12)


def clock(seconds):
    return np.arange(int(seconds * SR)) / SR


def envelope(tt, attack, length, release):
    return np.clip(tt / attack, 0, 1) * np.clip((length + release - tt) / release, 0, 1)


def saw(freq, tt, brightness, phase=None):
    """Sawtooth without aliasing: harmonics up to 14 kHz, rolled off above `brightness` Hz."""
    phase = 2 * np.pi * freq * tt if phase is None else phase
    out = np.zeros(len(tt))
    for k in range(1, max(2, int(min(40, 14000 / freq)))):
        out += np.sin(k * phase) / (k * (1 + (k * freq / brightness) ** 2))
    return out * 0.6


def lead(pitch, length, vel):
    tt = clock(length + 0.12)
    f = hz(pitch)
    vibrato = 0.10 * np.clip((tt - 0.25) / 0.3, 0, 1) * np.sin(2 * np.pi * 5.4 * tt)  # radians
    out = 0.6 * saw(f, tt, 3600, 2 * np.pi * f * tt + vibrato) + 0.4 * saw(f, tt, 3600, 2 * np.pi * f * 1.003 * tt + vibrato)
    out += 0.12 * np.sin(4 * np.pi * f * tt)
    return out * envelope(tt, 0.012, length, 0.12) * vel


def bass(pitch, length, vel):
    tt = clock(length + 0.06)
    f = hz(pitch)
    tone = 0.75 * saw(f, tt, 700 + 500 * vel) + 0.45 * np.sin(2 * np.pi * f * tt)
    return tone * envelope(tt, 0.006, length, 0.05) * (0.65 + 0.35 * np.exp(-tt * 7)) * vel


def glass(pitch, length, vel):
    tt = clock(length + 1.0)
    f = hz(pitch)
    out = np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(2 * np.pi * f * 1.004 * tt) + 0.2 * np.sin(6 * np.pi * f * tt)
    out *= 1 + 0.15 * np.sin(2 * np.pi * 0.4 * tt + pitch)
    return out * envelope(tt, 0.8, length, 1.0) * vel * 0.5


def sonar(pitch, length, vel):
    tt = clock(1.4)
    return np.sin(2 * np.pi * hz(pitch) * tt) * np.exp(-tt * 4) * np.clip(tt / 0.004, 0, 1) * vel


def kick(pitch, length, vel):
    tt = clock(0.42)
    freq = 48 + 105 * np.exp(-tt * 19)
    return np.sin(2 * np.pi * np.cumsum(freq) / SR) * np.exp(-tt * 10) * np.clip((0.42 - tt) / 0.02, 0, 1) * vel


def snare(pitch, length, vel):
    tt = clock(0.24)
    noise = np.random.default_rng(int(vel * 1000)).standard_normal(len(tt))
    noise = sosfilt(butter(1, 7000, "low", fs=SR, output="sos"), noise)
    return (0.78 * noise + 0.3 * np.sin(2 * np.pi * 185 * tt)) * np.exp(-tt * 18) * vel


def siren(pitch, length, vel):
    """A distant alarm: a hollow tone that starts a little flat."""
    tt = clock(length + 0.15)
    phase = 2 * np.pi * np.cumsum(hz(pitch - 0.8 * np.exp(-tt * 9))) / SR
    tone = np.sin(phase) + 0.33 * np.sin(3 * phase) + 0.12 * np.sin(5 * phase)
    return tone * envelope(tt, 0.05, length, 0.15) * vel * 0.6


def wind(pitch, length, vel):
    """A gust: noise around `pitch` that swells and dies within `length`."""
    tt = clock(length)
    noise = np.random.default_rng(pitch).standard_normal(len(tt))
    f = hz(pitch)
    noise = sosfilt(butter(1, [f * 0.7, f * 1.4], "band", fs=SR, output="sos"), noise)
    return noise * np.sin(np.pi * tt / max(length, 0.01)) ** 2 * vel


SYNTHS = {"lead": lead, "bass": bass, "glass": glass, "sonar": sonar, "kick": kick, "snare": snare,
          "siren": siren, "wind": wind}


def theremin(notes, seconds, spb):
    """One continuous voice that glides from note to note; silent (at its last pitch) in the rests."""
    n = int(seconds * SR)
    notes = sorted(notes)
    pitch = np.full(n, float(notes[0][2]))
    level = np.zeros(n)
    for beat, length, p, vel in notes:
        i0 = int(beat * spb * SR)
        pitch[i0:] = p
        level[i0:min(n, int((beat + length / 0.95) * spb * SR))] = vel
    # Two moving averages: a smooth S-shaped glide of about 0.12 s.
    glide = uniform_filter1d(uniform_filter1d(pitch, int(0.07 * SR), mode="nearest"), int(0.05 * SR), mode="nearest")
    level = uniform_filter1d(uniform_filter1d(level, int(0.12 * SR), mode="constant"), int(0.08 * SR), mode="constant")
    tt = np.arange(n) / SR
    glide += 0.28 * np.sin(2 * np.pi * 5.8 * tt)
    phase = 2 * np.pi * np.cumsum(hz(glide)) / SR
    return (np.sin(phase) + 0.28 * np.sin(2 * phase) + 0.10 * np.sin(3 * phase)) * level


# ---------------------------------------------------------------- rendering

def humanized(name, notes):
    """Small, repeatable differences in time and strength, so nothing sounds typed in."""
    rng = np.random.default_rng(sum(map(ord, name)))
    return [(max(0.0, b + rng.normal(0, 0.008)), d, p, float(np.clip(v + rng.normal(0, 0.03), 0.05, 1)))
            for b, d, p, v in notes]


def write_midi(path, notes, bpm, sound, passes, loop_beats):
    ppq = 480
    drums = sound == "kit"
    ch = 9 if drums else 0
    events = []
    for k in range(passes):
        for b, d, p, v in notes:
            on = round((b + k * loop_beats) * ppq)
            events.append((on, 1, bytes([0x90 | ch, p, max(1, round(v * 127))])))
            events.append((on + max(1, round(d * ppq)), 0, bytes([0x80 | ch, p, 0])))
    events.sort(key=lambda e: (e[0], e[1]))

    def varlen(x):
        out = [x & 0x7F]
        while x := x >> 7:
            out.insert(0, (x & 0x7F) | 0x80)
        return bytes(out)

    body = b"\x00\xff\x51\x03" + round(60e6 / bpm).to_bytes(3, "big")
    body += b"\x00" + bytes([0xC0 | ch, 0 if drums else sound])
    now = 0
    for tick, _, msg in events:
        body += varlen(tick - now) + msg
        now = tick
    body += b"\x00\xff\x2f\x00"
    path.write_bytes(b"MThd" + (6).to_bytes(4, "big") + bytes([0, 0, 0, 1]) + ppq.to_bytes(2, "big")
                     + b"MTrk" + len(body).to_bytes(4, "big") + body)


def fit(x, n):
    return x[:n] if len(x) >= n else np.concatenate([x, np.zeros((n - len(x), 2))])


def render_part(name, track, tmp):
    """Two passes of the loop, stereo: the second one carries the tails of the first."""
    sound = track.mix[name][0]
    notes = humanized(name, track.parts[name])
    n = int(round(track.seconds * SR))
    spb = 60 / track.bpm
    if isinstance(sound, int) or sound == "kit":
        mid, wav = tmp / f"{name}.mid", tmp / f"{name}.wav"
        write_midi(mid, notes, track.bpm, sound, 2, track.beats)
        subprocess.run(["fluidsynth", "-ni", "-q", "-R", "0", "-C", "0", "-g", "0.4", "-r", str(SR), "-F", str(wav),
                        SOUND_FONT, str(mid)], check=True, stdout=subprocess.DEVNULL)
        return fit(wavfile.read(wav)[1] / 32768.0, 2 * n)
    if sound == "theremin":
        mono = theremin(notes, track.seconds, spb)
        mono = np.concatenate([mono, mono])
    else:
        mono = np.zeros(2 * n + 3 * SR)
        cache = {}
        for b, d, p, v in notes:
            key = (p, round(d * spb, 2), round(v, 2))
            if key not in cache:
                cache[key] = SYNTHS[sound](*key)
            for k in range(2):
                i = int(b * spb * SR) + k * n
                mono[i:i + len(cache[key])] += cache[key]
        mono = mono[:2 * n]
    return np.stack([mono, mono], axis=1)


def loudness(x):
    """Loudness of the busier moments (dB), roughly as the ear weighs them."""
    y = sosfilt(butter(1, 150, "high", fs=SR, output="sos"), x.mean(axis=1))
    y += 0.6 * sosfilt(butter(1, 1500, "high", fs=SR, output="sos"), y)
    block = int(0.4 * SR)
    power = (y[:len(y) // block * block].reshape(-1, block) ** 2).mean(axis=1)
    power = power[power > power.max() * 1e-3]
    return 10 * np.log10(np.percentile(power, 75))


def room(seconds):
    rng = np.random.default_rng(5)
    tt = clock(seconds)
    ir = rng.standard_normal((len(tt), 2)) * np.exp(-6.9 * tt / seconds)[:, None]
    ir = sosfilt(butter(1, [250, 4500], "band", fs=SR, output="sos"), ir, axis=0)
    ir = np.concatenate([np.zeros((int(0.02 * SR), 2)), ir])
    return ir / np.sqrt((ir ** 2).sum(axis=0))


def limit(x, ceiling):
    """Look-ahead limiter with a slow gain, so it never crackles."""
    need = np.minimum(1.0, ceiling / np.maximum(np.abs(x).max(axis=1), 1e-9))
    window = int(0.02 * SR) | 1
    gain = minimum_filter1d(need, 2 * window + 1, mode="wrap")
    gain = uniform_filter1d(uniform_filter1d(gain, window, mode="wrap"), window, mode="wrap")
    return x * gain[:, None]


def ride(x, share=0.75):
    """Evens out quiet and loud sections, as a hand on the fader would: a level starts on the quietest
    bars, and they must still be heard over the helicopter. `share` of each difference is removed."""
    y = sosfilt(butter(1, 150, "high", fs=SR, output="sos"), x, axis=0)
    power = uniform_filter1d((y ** 2).mean(axis=1), 3 * SR, mode="wrap")
    level = 10 * np.log10(np.maximum(power, 1e-9))
    gain = np.clip((np.percentile(level, 75) - level) * share, -3, 12)
    gain = uniform_filter1d(gain, 2 * SR, mode="wrap")
    return x * 10 ** (gain / 20)[:, None]


def integrated_lufs(x, tmp):
    wav = tmp / "measure.wav"
    wavfile.write(wav, SR, x.astype(np.float32))
    log = subprocess.run(["ffmpeg", "-nostats", "-i", str(wav), "-af", "ebur128", "-f", "null", "-"],
                         capture_output=True, text=True, check=True).stderr
    return float(re.findall(r"I:\s+(-?[\d.]+) LUFS", log)[-1])


def render(track, tmp, stems=None):
    n = int(round(track.seconds * SR))
    names = [p for p in track.mix if track.parts[p]]
    with ThreadPoolExecutor(4) as pool:
        audio = dict(zip(names, pool.map(lambda p: render_part(p, track, tmp), names)))
    dry, to_room, to_echo = (np.zeros((2 * n, 2)) for _ in range(3))
    for name in names:
        _, level, pan, reverb, echo = track.mix[name]
        x = audio[name] * 10 ** ((-20 + level - loudness(audio[name][n:])) / 20)
        x = x * [np.cos((pan + 1) * np.pi / 4) * 2 ** 0.5, np.sin((pan + 1) * np.pi / 4) * 2 ** 0.5]
        dry += x
        to_room += x * reverb
        to_echo += x * echo
        if stems:
            np.save(stems / f"{name}.npy", x[n:].astype(np.float32))
    step = int(0.75 * 60 / track.bpm * SR)  # a dotted eighth, crossing sides
    for k in range(1, 5):
        delayed = np.zeros_like(to_echo)
        delayed[k * step:] = to_echo[:-k * step, ::(-1) ** k]
        dry += delayed * 0.5 ** k
        to_room += delayed * 0.25 ** k
    ir = room(track.reverb_sec)
    wet = np.stack([fftconvolve(to_room[:, c], ir[:, c])[:2 * n] for c in range(2)], axis=1)
    mix = sosfilt(butter(2, 32, "high", fs=SR, output="sos"), dry + wet, axis=0)[n:]
    mix = ride(mix)
    for _ in range(3):  # limiting changes the loudness a little
        mix = limit(mix * 10 ** ((LOUDNESS - integrated_lufs(mix, tmp)) / 20), PEAK)
    return mix
