"""The notation of the level music: chords, tunes as text, patterns."""
import re

PITCH = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
QUALITY = {"": (0, 4, 7), "m": (0, 3, 7), "m3": (0, 3), "7": (0, 4, 7, 10), "m7": (0, 3, 7, 10),
           "sus2": (0, 2, 7), "dim": (0, 3, 6)}


def pitch_class(name):
    return (PITCH[name[0]] + name.count("#") - name.count("b")) % 12


def midi(name):
    m = re.fullmatch(r"([A-G][#b]?)(\d)", name)
    if not m:
        raise ValueError(f"not a note: {name}")
    return PITCH[name[0]] + (1 if "#" in name else -1 if "b" in name else 0) + 12 * (int(m[2]) + 1)


class Chord:
    def __init__(self, text):
        m = re.fullmatch(r"([A-G][#b]?)([a-z0-9]*)", text)
        self.root = pitch_class(m[1])
        self.pcs = [(self.root + i) % 12 for i in QUALITY[m[2]]]

    def bass(self, low):
        """The root, at or just above `low`."""
        return low + (self.root - low) % 12

    def voicing(self, low):
        """All chord notes within the octave above `low`, so neighbouring chords move little."""
        return sorted(low + (pc - low) % 12 for pc in self.pcs)

    def ladder(self, low, count):
        """`count` chord notes climbing from the root at or above `low`."""
        base = self.bass(low)
        steps = [(pc - self.root) % 12 for pc in self.pcs]
        return [base + steps[i % len(steps)] + 12 * (i // len(steps)) for i in range(count)]


class Track:
    """Notes per part, in quarter-note beats: (start, length, midi note, velocity 0..1)."""

    def __init__(self, bpm, bars, bar_beats, mix, reverb_sec, swing=0.5):
        self.swing = swing  # where the off-beat eighth falls in the beat: 0.5 straight, 0.67 triplets
        self.bpm, self.bars, self.bar_beats, self.mix, self.reverb_sec = bpm, bars, bar_beats, mix, reverb_sec
        self.parts = {name: [] for name in mix}
        self.chords = []

    @property
    def beats(self):
        return self.bars * self.bar_beats

    @property
    def seconds(self):
        return self.beats * 60 / self.bpm

    def swung(self, beat):
        """`beat` with its off-beats moved to where the swing puts them."""
        whole, part = divmod(beat, 1)
        return whole + (part / 0.5 * self.swing if part < 0.5 else self.swing + (part - 0.5) / 0.5 * (1 - self.swing))

    def note(self, part, beat, length, pitch, vel):
        if self.swing != 0.5:
            beat, end = self.swung(beat), self.swung(beat + length)
            length = end - beat
        self.parts[part].append((beat, length, pitch, min(1.0, vel)))

    def tune(self, parts, bar, text, vel=0.8, shift=0, unit=1.0, legato=0.95):
        """Plays "D5/.5 r/1 ..." (note/length in `unit` beats) from `bar` on one or more parts."""
        beat = bar * self.bar_beats
        for token in text.replace("|", " ").split():
            name, length = token.split("/")
            length = float(length) * unit
            if name != "r":
                accent = 0.06 if abs(beat % self.bar_beats) < 1e-6 else 0
                for part in parts.split():
                    self.note(part, beat, length * legato, midi(name) + shift, vel + accent)
            beat += length
        return beat / self.bar_beats

    def pads(self, part, bars, low, vel=0.6):
        """Sustained chords; a chord that lasts several bars is held, not struck again."""
        bar = bars.start
        while bar < bars.stop:
            end = bar + 1
            while end < bars.stop and self.chords[end] == self.chords[bar]:
                end += 1
            for p in Chord(self.chords[bar]).voicing(low):
                self.note(part, bar * self.bar_beats, (end - bar) * self.bar_beats * 0.99, p, vel)
            bar = end

    def arp(self, part, bars, low, pattern, step, vel=0.6, length=0.9):
        """Broken chords: `pattern` indexes the chord's ladder, "." rests."""
        for bar in bars:
            ladder = Chord(self.chords[bar]).ladder(low, 10)
            for i, c in enumerate(pattern):
                if c != ".":
                    beat = i * step
                    accent = 0.1 if i == 0 else 0
                    self.note(part, bar * self.bar_beats + beat, step * length, ladder[int(c)], vel + accent)

    def bassline(self, part, bars, low, hits, vel=0.8):
        """`hits` = (beat, length, semitones above the root) in each bar."""
        for bar in bars:
            root = Chord(self.chords[bar]).bass(low)
            for beat, length, up in hits:
                self.note(part, bar * self.bar_beats + beat, length, root + up, vel + (0.08 if beat == 0 else 0))

    def drum(self, part, bars, pitch, pattern, step, vel=0.7):
        """`pattern`: x = hit, X = accent, o = soft, . = rest."""
        level = {"x": 0.0, "X": 0.18, "o": -0.25}
        for bar in bars:
            for i, c in enumerate(pattern):
                if c != ".":
                    self.note(part, bar * self.bar_beats + i * step, 0.2, pitch, max(0.08, vel + level[c]))

    def roll(self, part, bar, beats, pitch, start=0.15, end=0.9, step=0.25):
        """A roll that swells over the last `beats` beats of `bar`."""
        first = (bar + 1) * self.bar_beats - beats
        count = round(beats / step)
        for i in range(count):
            self.note(part, first + i * step, step, pitch, start + (end - start) * i / max(1, count - 1))


# Drum keys of the General MIDI kit
KICK, STICK, SNARE, CLAP, HAT, OPEN_HAT, CRASH, RIDE, TAMB = 36, 37, 38, 39, 42, 46, 49, 51, 54
TOM_LOW, TOM_MID, TOM_HIGH = 41, 45, 48
COWBELL, RIDE_BELL, BLOCK_HI, BLOCK_LO = 56, 53, 76, 77
BONGO_HI, BONGO_LO, CONGA_MUTE, CONGA_HI, CONGA_LO, SHAKER, CLAVES = 60, 61, 62, 63, 64, 82, 75
