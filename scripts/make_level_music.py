"""Composes and renders the music of the levels: one looping track per group of levels.

Usage: python scripts/make_level_music.py [training coastal fire-ice bermuda] [--out DIR] [--stems DIR]
Default output: web/public/audio/<name>.mp3. Needs numpy, scipy, ffmpeg (libmp3lame), fluidsynth and the
Fluid R3 GM sound font (MIT licence; Debian/Ubuntu: apt install fluidsynth fluid-soundfont-gm).

Every track is built on the RescueBlade motif, the first notes of the menu theme (make_menu_theme.py):

    menu, D minor     D  F  A. G F   = degrees 1 3 5. 4 3 of the scale: a climb, then a step back

  training   D major, 108: the motif in the major, first three notes at a time, then whole
  coastal    E minor, 6/8: the motif as a sea tune for the horns, then twice as slow over the storm
  fire-ice   B minor, 126: slow and glassy on the celesta (ice), then low brass over drums (fire)
  bermuda    G minor, 104: on steel drums, then bent by a theremin through three keys a major
             third apart (G, E flat, B), which draw a triangle on the circle of fifths

The menu's synth lead plays the motif in all four, so they sound like one family. Acoustic
instruments come from the sound font, the synths from this file.
"""
import argparse
import re
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.ndimage import minimum_filter1d, uniform_filter1d
from scipy.signal import butter, fftconvolve, sosfilt

SR = 44100
REPO = Path(__file__).resolve().parent.parent
SOUND_FONT = "/usr/share/sounds/sf2/FluidR3_GM.sf2"
LOUDNESS = -16.0  # LUFS, as the menu theme
PEAK = 0.80       # leaves room for what MP3 adds to the peaks
# The file goes on past the loop point, so the loop is seamless wherever a decoder starts it.
OVERLAP_SEC = 0.3

# ---------------------------------------------------------------- score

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

    def __init__(self, bpm, bars, bar_beats, mix, reverb_sec):
        self.bpm, self.bars, self.bar_beats, self.mix, self.reverb_sec = bpm, bars, bar_beats, mix, reverb_sec
        self.parts = {name: [] for name in mix}
        self.chords = []

    @property
    def beats(self):
        return self.bars * self.bar_beats

    @property
    def seconds(self):
        return self.beats * 60 / self.bpm

    def note(self, part, beat, length, pitch, vel):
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
BONGO_HI, BONGO_LO, CONGA_MUTE, CONGA_HI, CONGA_LO, SHAKER, CLAVES = 60, 61, 62, 63, 64, 82, 75

# Mix of a part: sound, level (dB, after every part is brought to the same loudness), pan -1..1,
# reverb send 0..1, echo send 0..1. A number is a GM program, "kit" the GM drums, the rest synths below.


def training():
    t = Track(108, 40, 4, {
        "marimba": (12, -7, -0.35, 0.25, 0.1),
        "vibes": (11, -2, 0.25, 0.35, 0.2),
        "pizz": (45, -5, -0.2, 0.35, 0.0),
        "lead": ("lead", 0, 0.05, 0.2, 0.2),
        "horn": (60, -3, 0.2, 0.4, 0.0),
        "strings": (48, -10, 0.0, 0.4, 0.0),
        "glock": (9, -13, 0.4, 0.4, 0.2),
        "guitar": (28, -11, 0.45, 0.15, 0.1),
        "bass": ("bass", -6, 0.0, 0.0, 0.0),
        "kick": ("kick", -6, 0.0, 0.0, 0.0),
        "snare": ("snare", -4, 0.0, 0.2, 0.0),
        "perc": ("kit", -10, 0.15, 0.12, 0.0),
    }, reverb_sec=1.3)
    loop = ["D", "Bm", "G", "A"]
    t.chords = ["D", "D", "G", "A"] + loop * 4 + ["G", "A", "F#m", "Bm", "Em", "G", "A", "A"] + loop * 2 + ["D", "G", "D", "A"]
    climb = "D5/.5 F#5/.5 A5/.75 G5/.25 F#5/.5 D5/.5 C#5/.5 D5/.5 | F#5/.5 A5/.5 D6/.75 C#6/.25 B5/.5 A5/.5 F#5/1"
    answer = "B4/.5 D5/.5 G5/.75 F#5/.25 E5/.5 D5/.5 B4/.5 D5/.5 | C#5/.5 E5/.5 A5/.75 G5/.25 F#5/.5 E5/.5 C#5/1"
    close = "B4/.5 D5/.5 G5/.75 F#5/.25 E5/.5 D5/.5 B4/.5 D5/.5 | E5/.5 A5/.5 A5/1 B5/.5 C#6/1.5"

    t.arp("marimba", range(0, 20), 50, "02431324", 0.5, 0.55)
    t.arp("marimba", range(20, 28), 50, "0.2.3.2.", 0.5, 0.45)
    t.arp("marimba", range(28, 40), 50, "02431324", 0.5, 0.55)
    # First lesson: three notes, echoed; then five; then the whole theme.
    t.tune("vibes", 4, "D5/.5 F#5/.5 A5/2", 0.7)
    t.tune("pizz", 5, "D5/.5 F#5/.5 A5/.75 G5/.25 F#5/1", 0.7)
    t.tune("vibes", 6, "G4/.5 B4/.5 D5/2", 0.7)
    t.tune("pizz", 7, "A4/.5 C#5/.5 E5/.75 D5/.25 C#5/1", 0.7)
    t.tune("vibes", 8, f"{climb} | {answer}", 0.75)
    t.tune("lead", 12, f"{climb} | {answer} | {climb} | {close}", 0.8)
    t.tune("pizz", 12, f"{climb} | {answer} | {climb} | {close}", 0.55, shift=-12)
    # Middle part: the motif's climb in long notes.
    middle = ("B4/2 D5/1 G5/1 | F#5/1 E5/3 | A4/2 C#5/1 F#5/1 | E5/1 D5/3 | "
              "G4/1 B4/1 E5/1.5 D5/.5 | B4/1 D5/1 G5/1.5 F#5/.5 | E5/3 C#5/1 | E5/1 G5/1 F#5/1 E5/1")
    t.tune("horn", 20, middle, 0.75, shift=-12)
    t.tune("vibes", 24, "r/2 B5/.5 G5/.5 E5/1 | r/2 D6/.5 B5/.5 G5/1 | r/1 A5/.5 C#6/.5 E6/2", 0.45)
    t.tune("lead", 28, f"{climb} | {answer} | {climb} | {close}", 0.85)
    thirds = "F#4/.5 A4/.5 D5/.75 B4/.25 A4/.5 F#4/.5 E4/.5 F#4/.5 | D5/.5 F#5/.5 B5/.75 A5/.25 G5/.5 F#5/.5 D5/1"
    t.tune("horn", 28, f"{thirds} | r/8 | {thirds}", 0.6)
    t.tune("glock", 28, f"{climb} | {answer} | {climb} | {close}", 0.45, shift=12)
    t.tune("vibes", 36, "D5/.5 F#5/.5 A5/3 | r/4 | D5/.5 F#5/.5 A5/3 | r/2 E5/.5 G5/.5 C#5/1", 0.6)

    t.pads("strings", range(8, 36), 57, 0.55)
    t.arp("guitar", range(12, 20), 50, "..3..3.3", 0.5, 0.5, 0.4)
    t.arp("guitar", range(28, 36), 50, "..3..3.3", 0.5, 0.5, 0.4)
    bounce = [(0, 0.7, 0), (1.5, 0.4, 0), (2, 0.7, 7), (3, 0.4, 12), (3.5, 0.4, 7)]
    t.bassline("bass", range(4, 12), 33, [(0, 1.2, 0), (2, 0.8, 7), (3.5, 0.4, 0)], 0.65)
    t.bassline("bass", range(12, 20), 33, bounce, 0.75)
    t.bassline("bass", range(20, 28), 33, [(0, 1.8, 0), (2, 1.4, 0), (3.5, 0.4, 7)], 0.7)
    t.bassline("bass", range(28, 36), 33, bounce, 0.8)
    t.bassline("bass", range(36, 40), 33, [(0, 1.2, 0), (2, 0.8, 7)], 0.6)

    t.drum("perc", range(0, 40), SHAKER, "xoXoxoXo", 0.5, 0.5)
    t.drum("perc", range(2, 12), STICK, "..x...x.", 0.5, 0.5)
    t.drum("kick", range(4, 12), KICK, "x...x...", 0.5, 0.65)
    for full in (range(12, 20), range(28, 36)):
        t.drum("kick", full, KICK, "x..xx...", 0.5, 0.8)
        t.drum("snare", full, SNARE, "..x...x.", 0.5, 0.75)
        t.drum("perc", full, HAT, "x.xox.xo", 0.5, 0.6)
        t.drum("perc", full, TAMB, "..x...x.", 0.5, 0.4)
    t.drum("kick", range(20, 28), KICK, "x....x..", 0.5, 0.65)
    t.drum("snare", range(20, 28), SNARE, "....x...", 0.5, 0.55)
    for bar in (12, 28):
        t.note("perc", bar * 4, 1, CRASH, 0.7)
    for bar in (11, 19, 27):
        t.roll("snare", bar, 1, SNARE, 0.3, 0.75)
    return t


def coastal():
    # Lengths of the tunes are in eighths (unit=.5), a bar of 6/8 is 3 beats.
    t = Track(156, 80, 3, {
        "low": (43, -12, -0.15, 0.25, 0.0),
        "ostinato": (48, -7, -0.3, 0.25, 0.0),
        "pizz": (45, -9, 0.3, 0.35, 0.0),
        "horn": (60, 0, 0.15, 0.45, 0.0),
        "violins": (48, -2, -0.25, 0.4, 0.0),
        "flute": (72, -9, 0.35, 0.4, 0.1),
        "trombone": (57, -1, 0.25, 0.35, 0.0),
        "trumpet": (56, -2, -0.1, 0.4, 0.0),
        "lead": ("lead", 0, 0.05, 0.25, 0.2),
        "pads": (48, -11, 0.1, 0.45, 0.0),
        "bass": ("bass", -7, 0.0, 0.0, 0.0),
        "timpani": (47, -8, 0.0, 0.35, 0.0),
        "taiko": (116, -11, 0.0, 0.3, 0.0),
        "snare": ("kit", -8, 0.1, 0.25, 0.0),
        "cymbal": ("kit", -13, -0.2, 0.3, 0.0),
    }, reverb_sec=2.0)
    song = ["Em", "Em", "G", "D", "Em", "C", "D", "Em", "C", "G", "Am", "Em", "C", "D", "B", "Em"]
    storm = ["Em", "Em", "F", "F", "Em", "Em", "F", "F", "Am", "Am", "C", "C", "F#dim", "F#dim", "B", "B"]
    wide = ["Em", "Em", "C", "C", "G", "G", "D", "D", "Em", "Em", "C", "C", "D", "D", "Em", "B"]
    t.chords = ["Em"] * 8 + song * 2 + storm + wide + ["Em", "Em", "D", "D", "Em", "Em", "D", "B"]
    tune = ("E4/1 G4/1 B4/1.5 A4/.5 G4/1 E4/1 | D4/1 E4/4 E4/1 | G4/1 B4/1 D5/1.5 B4/.5 A4/1 G4/1 | F#4/1 A4/5 | "
            "E4/1 G4/1 B4/1.5 A4/.5 G4/1 E4/1 | E4/1 G4/2 C5/3 | C5/1 B4/1 A4/1 F#4/2 D4/1 | E4/6 | "
            "C5/1 E5/1 G5/1.5 F#5/.5 E5/1 C5/1 | B4/1 D5/5 | A4/1 C5/1 E5/1.5 D5/.5 C5/1 A4/1 | G4/1 B4/5 | "
            "C5/2 B4/1 A4/2 G4/1 | F#4/2 G4/1 A4/3 | B4/3 A4/1 G4/1 F#4/1 | E4/6")
    half = 0.5
    # The swell rises from nothing, then the horns bring the tune.
    t.arp("low", range(0, 80), 28, "0.....", half, 0.6, 5.5)
    t.arp("ostinato", range(2, 40), 52, "012321", half, 0.5, 0.7)
    t.arp("ostinato", range(40, 56), 52, "013213", half, 0.62, 0.7)
    t.arp("ostinato", range(56, 78), 52, "012321", half, 0.55, 0.7)
    t.arp("pizz", range(4, 40), 64, "0..2..", half, 0.5)
    t.arp("pizz", range(56, 80), 64, "0..2..", half, 0.5)
    t.tune("horn", 5, "r/3 E4/1 G4/1 B4/7", 0.5, unit=half)
    t.tune("horn", 8, tune, 0.75, unit=half)
    t.tune("violins", 24, tune, 0.78, shift=12, unit=half)
    t.tune("horn", 24, tune, 0.68, unit=half)
    # The flute answers in the long notes of the tune.
    t.tune("flute", 25, "r/2 B5/1 E6/1 D6/1 B5/1", 0.55, unit=half)
    t.tune("flute", 27, "r/2 D6/1 F#6/1 E6/1 D6/1", 0.55, unit=half)
    t.tune("flute", 31, "r/2 B5/1 E6/1 F#6/1 G6/1", 0.55, unit=half)
    t.tune("flute", 33, "r/2 B5/1 D6/1 G6/2", 0.55, unit=half)
    t.tune("flute", 35, "r/2 E6/1 D6/1 B5/2", 0.55, unit=half)
    # Storm: the motif in the low brass, pushed up a semitone and back.
    dark = "E3/2 G3/1 B3/3 | A3/1 G3/5 | F3/2 A3/1 C4/3 | B3/1 A3/5"
    t.tune("trombone", 40, f"{dark} | {dark}", 0.8, unit=half)
    t.tune("horn", 44, dark, 0.75, shift=12, unit=half)
    t.tune("trumpet trombone", 48, "A3/2 C4/1 E4/3 | D4/1 C4/5 | C4/2 E4/1 G4/3 | F#4/1 E4/5", 0.75, unit=half)
    t.tune("violins", 48, "A5/2 C6/1 E6/3 | D6/1 C6/5 | C6/2 E6/1 G6/3 | F#6/1 E6/5", 0.7, shift=-12, unit=half)
    t.tune("trumpet violins", 52, "F#5/3 E5/3 | C5/3 A4/3 | B4/6 | D#5/3 F#5/3", 0.8, unit=half)
    # Out of the storm: the motif at half speed, by the menu's lead.
    slow = ("E5/2 G5/2 B5/3 A5/1 G5/2 E5/2 | D5/2 E5/10 | G5/2 B5/2 D6/3 B5/1 A5/2 G5/2 | F#5/2 A5/10 | "
            "E5/2 G5/2 B5/3 A5/1 G5/2 E5/2 | E5/2 G5/2 C6/8 | B5/2 A5/2 F#5/2 D5/2 F#5/2 A5/2 | E5/6 | D#5/3 F#5/3")
    t.tune("lead", 56, slow, 0.85, unit=half)
    t.tune("horn", 56, slow, 0.75, shift=-12, unit=half)
    t.tune("violins", 56, slow, 0.55, unit=half)
    t.tune("horn", 73, "r/3 E4/1 G4/1 B4/7", 0.5, unit=half)

    t.pads("pads", range(0, 40), 55, 0.5)
    t.pads("pads", range(40, 80), 55, 0.6)
    t.bassline("bass", range(24, 40), 28, [(0, 1.3, 0), (1.5, 0.9, 0), (2.5, 0.4, 7)], 0.7)
    t.bassline("bass", range(40, 56), 28, [(0, 0.4, 0), (0.5, 0.4, 0), (1, 0.4, 0), (1.5, 0.4, 0), (2, 0.4, 0), (2.5, 0.4, 0)], 0.7)
    t.bassline("bass", range(56, 72), 28, [(0, 1.3, 0), (1.5, 0.9, 0), (2.5, 0.4, 7)], 0.75)
    t.drum("taiko", range(0, 8), 45, "x.....", half, 0.45)
    t.drum("taiko", range(8, 24), 45, "x..o..", half, 0.55)
    t.drum("taiko", range(24, 40), 45, "x..x.o", half, 0.65)
    t.drum("taiko", range(40, 56), 45, "Xoox.x", half, 0.7)
    t.drum("taiko", range(56, 72), 45, "X..x.o", half, 0.72)
    t.drum("taiko", range(72, 80), 45, "x.....", half, 0.5)
    t.drum("snare", range(16, 24), SNARE, "...x.o", half, 0.4)
    t.drum("snare", range(24, 40), SNARE, "o.oX.o", half, 0.55)
    t.drum("snare", range(40, 56), SNARE, "oooXoo", half, 0.55)
    t.drum("snare", range(56, 72), SNARE, "o.oX.o", half, 0.62)
    t.drum("cymbal", range(24, 40), HAT, "x.xx.x", half, 0.45)
    t.drum("cymbal", range(56, 72), RIDE, "x.xx.x", half, 0.5)
    for bar in (24, 40, 48, 56, 64):
        t.note("cymbal", bar * 3, 2, CRASH, 0.75)
    for bar, pitch in ((23, 47), (39, 40), (55, 47)):
        t.roll("timpani", bar, 3, pitch, 0.2, 0.85)
    for bar in (8, 16, 24, 32, 40, 42, 44, 46, 56, 64, 72):
        t.note("timpani", bar * 3, 1.5, Chord(t.chords[bar]).bass(40), 0.75)
    return t


def fire_ice():
    t = Track(126, 48, 4, {
        "celesta": (8, -2, 0.2, 0.5, 0.3),
        "musicbox": (10, -10, -0.4, 0.5, 0.35),
        "glass": ("glass", -8, 0.0, 0.5, 0.2),
        "choir": (52, -8, 0.0, 0.5, 0.0),
        "strings": (48, -6, -0.1, 0.45, 0.0),
        "tremolo": (44, -9, 0.2, 0.35, 0.0),
        "harp": (46, -9, -0.25, 0.45, 0.1),
        "trombone": (57, -1, 0.15, 0.3, 0.0),
        "horn": (60, -2, -0.2, 0.35, 0.0),
        "trumpet": (56, -5, -0.1, 0.35, 0.0),
        "lead": ("lead", 0, 0.05, 0.2, 0.2),
        "bass": ("bass", -6, 0.0, 0.0, 0.0),
        "sub": ("kick", -9, 0.0, 0.2, 0.0),
        "kick": ("kick", -5, 0.0, 0.0, 0.0),
        "snare": ("snare", -3, 0.0, 0.25, 0.0),
        "taiko": (116, -9, 0.0, 0.3, 0.0),
        "perc": ("kit", -15, 0.15, 0.2, 0.0),
    }, reverb_sec=2.4)
    t.chords = (["Bsus2"] * 4
                + ["Bm"] * 2 + ["G"] * 2 + ["D"] * 2 + ["Asus2"] * 2
                + ["Bm"] * 2 + ["G"] * 2 + ["Em7"] * 2 + ["F#7"] * 2
                + ["Bm", "Bm", "C", "F#"]
                + ["Bm", "Bm", "C", "Bm"]
                + ["Bm", "Bm", "C", "C", "Bm", "Bm", "G", "F#"]
                + ["Bm", "G", "D", "A", "Bm", "G", "C", "F#"]
                + ["Bm", "Bm", "Bsus2", "Bsus2"])
    # Ice: wide and still.
    t.arp("musicbox", range(0, 20), 71, "0.2.4.3.", 0.5, 0.45)
    t.arp("harp", range(12, 20), 47, "01234321", 0.5, 0.45)
    t.pads("glass", range(0, 22), 59, 0.6)
    t.pads("choir", range(12, 24), 54, 0.5)
    t.tune("celesta", 4, "B4/1 D5/1 F#5/1.5 E5/.5 D5/1 B4/1 A4/1 B4/1 | D5/1 F#5/1 A5/1.5 F#5/.5 E5/1 D5/1 B4/2 | "
                         "A5/3 F#5/1 D5/4 | E5/3 C#5/1 E5/4", 0.75)
    iced = ("B4/1 D5/1 F#5/1.5 E5/.5 D5/1 B4/1 A4/1 B4/1 | D5/1 F#5/1 A5/1.5 F#5/.5 E5/1 D5/1 B4/2 | "
            "E5/1 G5/1 B5/1.5 A5/.5 G5/1 E5/1 D5/1 E5/1 | C#5/2 F#5/2 E5/2 C#5/2")
    t.tune("strings", 12, iced, 0.65)
    t.tune("celesta", 12, iced, 0.65, shift=12)
    t.bassline("bass", range(12, 20), 35, [(0, 3.6, 0)], 0.45)
    t.drum("sub", range(4, 20), KICK, "x.......", 0.5, 0.5)
    t.drum("perc", range(8, 20), STICK, "....x...", 0.5, 0.4)
    t.drum("perc", range(12, 20), RIDE, "x.x.x.x.", 0.5, 0.35)
    # The ice cracks.
    t.pads("tremolo", range(20, 28), 59, 0.6)
    t.tune("trombone", 20, "B2/4 | r/1 B2/.5 D3/.5 F#3/2 | C3/4 | F#3/1 A#3/1 C#4/2", 0.65)
    t.drum("taiko", range(20, 23), 45, "x..x..x.", 0.5, 0.6)
    t.roll("taiko", 23, 4, 45, 0.3, 0.95)
    t.roll("snare", 23, 2, SNARE, 0.2, 0.8)
    # Fire: the motif at the menu's pace, low and heavy.
    pulse = [(i * 0.5, 0.4, up) for i, up in enumerate((0, 0, 12, 0, 0, 12, 0, 0))]
    t.bassline("bass", range(22, 24), 35, pulse, 0.6)
    t.bassline("bass", range(24, 44), 35, pulse, 0.8)
    fire = ("B3/.5 D4/.5 F#4/.75 E4/.25 D4/.5 B3/.5 A3/.5 B3/.5 | D4/.5 F#4/.5 B4/.75 A4/.25 F#4/2 | ")
    t.tune("trombone horn", 28, fire + "C4/.5 E4/.5 G4/.75 F#4/.25 E4/.5 C4/.5 B3/.5 C4/.5 | E4/.5 G4/.5 C5/.75 B4/.25 G4/2 | "
           + fire + "B4/1.5 A4/.5 G4/1 D4/1 | C#4/.5 F#4/.5 A#4/3", 0.85)
    t.arp("strings", range(24, 36), 59, "0010200102001020", 0.25, 0.5, 0.7)
    blaze = ("B4/.5 D5/.5 F#5/.75 E5/.25 D5/.5 B4/.5 A4/.5 B4/.5 | D5/.5 F#5/.5 B5/.75 A5/.25 G5/.5 F#5/.5 D5/1 | "
             "F#5/1 A5/1 D6/1.5 C#6/.5 | C#6/1 B5/.5 A5/.5 E5/2 | "
             "B4/.5 D5/.5 F#5/.75 E5/.25 D5/.5 B4/.5 A4/.5 B4/.5 | D5/.5 G5/.5 B5/3 | C6/1.5 B5/.5 G5/1 E5/1 | F#5/.5 A#5/.5 C#6/3")
    t.tune("lead", 36, blaze, 0.9)
    t.tune("trumpet", 36, blaze, 0.7, shift=-12)
    t.pads("choir", range(36, 44), 57, 0.65)
    t.pads("strings", range(36, 44), 59, 0.6)
    t.arp("musicbox", range(36, 44), 71, "0123432101234321", 0.25, 0.5)  # ice over fire
    t.drum("kick", range(24, 44), KICK, "x.x.x.x.", 0.5, 0.8)
    t.drum("snare", range(28, 44), SNARE, "..X...X.", 0.5, 0.65)
    t.drum("taiko", range(24, 44), 45, "X..x..x.X.x...x.", 0.25, 0.65)
    t.drum("perc", range(28, 44), HAT, "xoxoxoxo", 0.5, 0.6)
    for bar in (24, 28, 36, 40, 44):
        t.note("perc", bar * 4, 2, CRASH, 0.8)
    t.roll("snare", 35, 1, SNARE, 0.4, 0.85)
    # And freezes over again.
    t.note("sub", 44 * 4, 1, KICK, 0.9)
    t.pads("glass", range(44, 48), 59, 0.6)
    t.arp("musicbox", range(45, 48), 71, "0.2.4.3.", 0.5, 0.4)
    t.tune("celesta", 45, "B4/1 D5/1 F#5/6", 0.6)
    return t


def bermuda():
    t = Track(104, 40, 4, {
        "steel": (114, 0, 0.15, 0.3, 0.15),
        "marimba": (12, -8, -0.35, 0.25, 0.1),
        "theremin": ("theremin", -4, 0.1, 0.5, 0.25),
        "vibes": (11, -10, 0.4, 0.45, 0.35),
        "lead": ("lead", -2, -0.05, 0.2, 0.2),
        "sonar": ("sonar", -12, -0.3, 0.6, 0.6),
        "pads": (48, -11, 0.0, 0.45, 0.0),
        "choir": (52, -9, 0.0, 0.5, 0.0),
        "trombone": (57, -9, 0.3, 0.3, 0.0),
        "bass": ("bass", -6, 0.0, 0.0, 0.0),
        "kick": ("kick", -6, 0.0, 0.0, 0.0),
        "perc": ("kit", -8, 0.2, 0.15, 0.0),
        "shaker": ("kit", -13, -0.25, 0.1, 0.0),
    }, reverb_sec=1.8)
    beach = ["Gm", "Eb", "Cm", "D7"]
    t.chords = ["Gm3"] * 4 + beach * 4 + ["Gm", "Gm", "Ebm", "Ebm", "Bm", "Bm", "D7", "D7"] + beach * 2 + ["Gm3"] * 4
    # Something is out there: the motif with its fifth bent flat.
    t.tune("theremin", 0, "G4/1 Bb4/1 Db5/3 C5/1 Bb4/2 | G4/1 F4/1 G4/5 r/1", 0.7)
    t.tune("theremin", 36, "G4/1 Bb4/1 Db5/3 C5/1 Bb4/2 | G4/1 F4/1 G4/5 r/1", 0.6)
    for bar in (0, 2, 20, 22, 24, 26, 36, 38):
        t.note("sonar", bar * 4 + 2, 0.5, 86 if bar < 24 or bar > 34 else 83, 0.7)
    sway = ("G4/.75 Bb4/.75 D5/1 C5/.5 Bb4/.5 G4/.5 | Bb4/.75 D5/.75 G5/1 F5/.5 D5/.5 Bb4/.5 | "
            "C5/.75 Eb5/.75 G5/1 F5/.5 Eb5/.5 C5/.5 | D5/.75 C5/.75 A4/1 F#4/.5 A4/1 | "
            "G4/.75 Bb4/.75 D5/1 C5/.5 Bb4/.5 G4/.5 | Bb4/.75 D5/.75 G5/1 F5/.5 D5/.5 Bb4/.5 | "
            "Eb5/.75 D5/.75 C5/1 Bb4/.5 A4/.5 G4/.5 | A4/.75 F#4/.75 D5/2.5")
    t.tune("steel", 4, sway, 0.75)
    t.tune("steel", 12, sway, 0.78)
    t.tune("theremin", 12, "D5/4 | Bb4/4 | C5/2 Eb5/2 | C5/2 A4/2 | D5/4 | G5/4 | Eb5/2 C5/2 | D5/4", 0.5, shift=12)
    # The triangle: G minor, E flat minor, B minor.
    t.tune("theremin", 20, "G4/1 Bb4/1 D5/1.5 Db5/.5 Bb4/1 G4/3 | Eb5/1 Gb5/1 Bb5/1.5 A5/.5 Gb5/1 Eb5/3 | "
                           "B4/1 D5/1 F#5/1.5 F5/.5 D5/1 B4/3 | A4/1 C5/1 F#5/1.5 Eb5/.5 D5/4", 0.75)
    t.arp("vibes", range(20, 28), 67, "..0123..", 0.5, 0.5, 2)
    t.pads("choir", range(20, 28), 55, 0.55)
    t.tune("lead", 28, sway, 0.8)
    t.tune("steel", 28, sway, 0.75)
    t.arp("trombone", range(28, 36), 46, "...2..2.", 0.5, 0.6, 0.5)

    t.arp("marimba", range(2, 20), 55, "0.21.21.", 0.5, 0.5)
    t.arp("marimba", range(28, 38), 55, "0.21.21.", 0.5, 0.5)
    t.pads("pads", range(0, 40), 55, 0.5)
    tresillo = [(0, 1.2, 0), (1.5, 1.2, 0), (3, 0.8, 7)]
    t.bassline("bass", range(0, 4), 31, [(0, 3, 0)], 0.5)
    t.bassline("bass", range(4, 20), 31, tresillo, 0.75)
    t.bassline("bass", range(20, 28), 31, [(0, 1.2, 0), (1.5, 1.8, 0)], 0.65)
    t.bassline("bass", range(28, 36), 31, tresillo, 0.8)
    t.bassline("bass", range(36, 40), 31, [(0, 3, 0)], 0.5)
    for groove in (range(4, 20), range(28, 36)):
        t.drum("kick", groove, KICK, "x..xx..x", 0.5, 0.7)
        t.drum("perc", groove, CONGA_MUTE, "..x...x...x.....", 0.25, 0.55)
        t.drum("perc", groove, CONGA_HI, "......x.....x...", 0.25, 0.65)
        t.drum("perc", groove, CONGA_LO, "..............xx", 0.25, 0.65)
        t.drum("perc", groove, CLAVES, "x..x..x.", 0.5, 0.35)
    t.drum("shaker", range(2, 38), SHAKER, "xoXoxoXoxoXoxoXo", 0.25, 0.5)
    t.drum("perc", range(20, 28), BONGO_LO, "x..x..x.", 0.5, 0.5)
    t.drum("perc", range(20, 28), BONGO_HI, ".....x.x", 0.5, 0.4)
    t.drum("kick", range(20, 28), KICK, "x..x....", 0.5, 0.55)
    for bar in (12, 28):
        t.note("perc", bar * 4, 2, CRASH, 0.5)
    for bar in (11, 19, 27, 35):
        t.roll("perc", bar, 1, CONGA_HI, 0.35, 0.75)
    return t


TRACKS = {"training": training, "coastal": coastal, "fire-ice": fire_ice, "bermuda": bermuda}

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


SYNTHS = {"lead": lead, "bass": bass, "glass": glass, "sonar": sonar, "kick": kick, "snare": snare}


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
