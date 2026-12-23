"""The scores of the level music: one track per mission, after what happens in it.

Every track is built on the RescueBlade motif, the first notes of the menu theme (make_menu_theme.py):

    menu, D minor     D  F  A. G F   = degrees 1 3 5. 4 3 of the scale: a climb, then a step back

and the menu's synth lead plays it in all of them, so they sound like one family.

  1 helipads      D major, 100     calm        first flight, buoy bells; the motif learned bit by bit
  2 cable-guy     F major, 116     playful     swing; the tune slides down and up like the winch
  3 palm-fires    A minor, 126     hot         guitars and hand drums, a harp for the water
  4 oil-rig       C minor, 126     urgent      heroic brass over iron
  5 storm-force   E minor, 6/8     stormy      breakers, and a sea tune over them
  6 meltdown      C# minor, 138    very tense  a ticking clock, alarms, harmony that creeps up
  7 ice-station   B minor, 126     racing      an SOS in Morse code, then glass and celesta
  8 sub-zero      F minor, 112     menacing    a missile alarm, the terrorists' attack, a lament
  9 volcano       B minor, 152     frantic     a chase; Cable Guy's tune in the minor

Bermuda Triangle, where the steel drums always come back:

  1 tornado           G minor, 3/4     dizzy       a waltz that spins too fast, calm in the eye
  2 aliens            G minor, 112     eerie       a beach tune, then a theremin and an attack
  3 monsters          C minor, 120     huge, camp  footsteps, low brass, surf guitar
  4 sunken-treasure   A minor, 92      dreamy      a lazy swing, and a ghostly middle for the wrecks
"""
import numpy as np

from .score import (BLOCK_HI, BLOCK_LO, BONGO_HI, BONGO_LO, CLAP, CLAVES, CONGA_HI, CONGA_LO, CONGA_MUTE, COWBELL, CRASH,
                    HAT, KICK, RIDE, RIDE_BELL, SHAKER, SNARE, STICK, TAMB, TOM_LOW, Chord, Track)

# Mix of a part: sound, level (dB, after every part is brought to the same loudness), pan -1..1,
# reverb send 0..1, echo send 0..1. A number is a GM program, "kit" the GM drums, the rest synths of render.py.

# Three bars that belong to Cable Guy: the motif, then a slide down the cable. Mission 9 takes them into the minor.
CABLE_GUY = ("F4/.5 A4/.5 C5/.75 Bb4/.25 A4/.5 F4/.5 E4/.5 F4/.5 | A4/.5 D5/.5 F5/.75 E5/.25 D5/.5 C5/.5 A4/1 | "
             "Bb4/.5 D5/.5 G5/.5 F#5/.5 F5/.5 E5/.5 Eb5/.5 D5/.5 | ")


def helipads():
    """Mission 1: a first flight over the islands. Unhurried; the bells are the buoys to ring."""
    t = Track(100, 40, 4, {
        "bell": (14, -4, -0.45, 0.6, 0.25),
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

    for bar in (0, 2, 6, 10, 14, 18, 22, 26, 30, 34, 36, 38):  # out on the water, off the beat
        t.note("bell", bar * 4 + 2.5, 1.5, 60 + Chord(t.chords[bar]).pcs[2], 0.6)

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
        t.drum("kick", full, KICK, "x..xx...", 0.5, 0.65)
        t.drum("snare", full, SNARE, "..x...x.", 0.5, 0.5)
        t.drum("perc", full, HAT, "x.xox.xo", 0.5, 0.6)
        t.drum("perc", full, TAMB, "..x...x.", 0.5, 0.4)
    t.drum("kick", range(20, 28), KICK, "x....x..", 0.5, 0.65)
    t.drum("snare", range(20, 28), SNARE, "....x...", 0.5, 0.55)
    for bar in (12, 28):
        t.note("perc", bar * 4, 1, CRASH, 0.7)
    for bar in (11, 19, 27):
        t.roll("snare", bar, 1, SNARE, 0.3, 0.75)
    return t


def cable_guy():
    """Mission 2: the winch. A caper: the tune slides down and climbs back up like the man on the cable."""
    t = Track(116, 40, 4, {
        "clarinet": (71, 0, 0.15, 0.3, 0.0),
        "bassoon": (70, -3, -0.25, 0.25, 0.0),
        "whistle": (78, -8, 0.3, 0.35, 0.1),
        "lead": ("lead", -1, 0.05, 0.2, 0.15),
        "strings": (48, -5, -0.1, 0.35, 0.0),
        "pizz": (45, -4, 0.25, 0.3, 0.0),
        "tuba": (58, -7, -0.1, 0.15, 0.0),
        "xylo": (13, -8, 0.4, 0.3, 0.1),
        "glock": (9, -11, -0.4, 0.4, 0.2),
        "bass": ("bass", -8, 0.0, 0.0, 0.0),
        "kick": ("kick", -7, 0.0, 0.0, 0.0),
        "perc": ("kit", -8, 0.1, 0.15, 0.0),
    }, reverb_sec=1.1, swing=0.62)
    song = ["F", "Dm", "Gm", "C7", "F", "Dm", "C7", "F"]
    t.chords = ["F", "F", "C7", "C7"] + song * 2 + ["Bb", "Bb", "F", "F", "G7", "G7", "C7", "C7"] + song + ["F", "Dm", "C7", "C7"]
    tune = (CABLE_GUY + "C5/1 E5/.5 G5/.5 C5/1 r/1 | "
            "F4/.5 A4/.5 C5/.75 Bb4/.25 A4/.5 F4/.5 E4/.5 F4/.5 | A4/.5 D5/.5 F5/.75 E5/.25 D5/.5 C5/.5 A4/1 | "
            "G4/.5 Bb4/.5 E5/.75 D5/.25 C5/.5 Bb4/.5 G4/.5 E4/.5 | F4/.5 A4/.5 C5/.5 F5/.5 F5/1 r/1")
    treasure = ("D5/1 F5/1 Bb5/1.5 A5/.5 | G5/.5 F5/.5 D5/1 Bb4/2 | C5/1 F5/1 A5/1.5 G5/.5 | F5/.5 E5/.5 C5/1 A4/2 | "
                "B4/.5 D5/.5 G5/.75 F5/.25 D5/.5 B4/.5 A4/.5 B4/.5 | D5/.5 F5/.5 B5/1 G5/2 | "
                "C5/.5 C#5/.5 D5/.5 D#5/.5 E5/.5 F5/.5 F#5/.5 G5/.5 | Bb5/1 G5/1 E5/1 C5/1")
    t.tune("bassoon", 0, "F2/.5 A2/.5 C3/.75 Bb2/.25 A2/1 r/1 | F3/.5 E3/.5 Eb3/.5 D3/.5 C3/1 r/1 | "
                         "C3/.5 C#3/.5 D3/.5 D#3/.5 E3/1 r/1 | G3/1 E3/1 C3/1 r/1", 0.8)
    t.tune("clarinet", 4, tune, 0.75)
    t.tune("whistle clarinet", 12, tune, 0.7)
    t.tune("bassoon", 12, tune, 0.65, shift=-12)
    t.tune("strings", 20, treasure, 0.7)
    t.tune("glock", 20, treasure, 0.5, shift=12)
    t.tune("bassoon", 20, "r/2 Bb2/.5 D3/.5 F3/1 | r/4 | r/2 A2/.5 C3/.5 F3/1 | r/4 | r/2 G2/.5 B2/.5 D3/1", 0.6)
    t.tune("lead", 28, tune, 0.8)
    t.tune("clarinet xylo", 28, tune, 0.65)
    t.tune("clarinet", 36, "F4/.5 A4/.5 C5/1 r/2 | r/2 D5/.5 C5/.5 A4/1", 0.6)
    t.tune("bassoon", 38, "C3/.5 C#3/.5 D3/.5 D#3/.5 E3/.5 F3/.5 F#3/.5 G3/.5 | Bb3/1 G3/1 E3/1 C3/1", 0.75)

    t.arp("pizz", range(0, 40), 60, ".3.4.3.4", 0.5, 0.55, 0.5)
    t.arp("xylo", range(12, 20), 72, "...2..3.", 0.5, 0.45, 0.4)
    t.bassline("tuba", range(0, 40), 29, [(0, 0.6, 0), (2, 0.6, 7)], 0.6)
    t.bassline("bass", range(12, 36), 29, [(0, 0.8, 0), (2, 0.8, 7), (3.5, 0.3, 0)], 0.65)
    t.pads("strings", range(28, 36), 57, 0.4)
    t.drum("perc", range(0, 40), SHAKER, "x.xox.xo", 0.5, 0.45)
    t.drum("perc", range(4, 40), STICK, "..x...x.", 0.5, 0.5)
    t.drum("perc", range(12, 36), BLOCK_HI, "...x..x.", 0.5, 0.4)
    t.drum("kick", range(12, 20), KICK, "x...x...", 0.5, 0.6)
    t.drum("kick", range(20, 28), KICK, "x.......", 0.5, 0.5)
    t.drum("kick", range(28, 36), KICK, "x..xx...", 0.5, 0.7)
    t.drum("perc", range(28, 36), CLAP, "..x...x.", 0.5, 0.5)
    for bar in (20, 28):
        t.note("perc", bar * 4, 1, CRASH, 0.5)
    return t


def palm_fires():
    """Mission 3: burning palms, put out with the hose. Hot guitars and hand drums at full tilt from the
    first bar; a cool harp for the water."""
    t = Track(126, 40, 4, {
        "guitar": (24, 0, -0.15, 0.25, 0.1),
        "strum": (24, -7, 0.4, 0.2, 0.0),
        "trumpet": (56, -4, 0.1, 0.35, 0.05),
        "lead": ("lead", -1, 0.05, 0.2, 0.2),
        "flute": (73, -1, 0.2, 0.4, 0.1),
        "strings": (48, -7, 0.0, 0.4, 0.0),
        "tremolo": (44, -7, -0.2, 0.35, 0.0),
        "trombone": (57, -3, 0.3, 0.3, 0.0),
        "harp": (46, -5, -0.3, 0.45, 0.15),
        "marimba": (12, -8, 0.35, 0.25, 0.0),
        "bass": ("bass", -6, 0.0, 0.0, 0.0),
        "kick": ("kick", -6, 0.0, 0.0, 0.0),
        "perc": ("kit", -6, 0.2, 0.15, 0.0),
        "shaker": ("kit", -14, -0.3, 0.1, 0.0),
    }, reverb_sec=1.4)
    fire = ["Am", "G", "F", "E"]
    t.chords = ["Am", "Am", "F", "E"] + fire * 4 + ["C", "G", "Am", "F", "C", "G", "F", "E"] + fire * 2 + ["Am", "Am", "F", "E"]
    tune = ("A4/.5 C5/.5 E5/.75 D5/.25 C5/.5 A4/.5 G4/.5 A4/.5 | B4/.5 D5/.5 G5/.75 F5/.25 D5/1 B4/1 | "
            "A4/.5 C5/.5 F5/.75 E5/.25 C5/.5 A4/.5 G4/.5 A4/.5 | G#4/.5 B4/.5 E5/1 F5/.25 E5/.25 D5/.5 B4/1 | "
            "A4/.5 C5/.5 E5/.75 D5/.25 C5/.5 A4/.5 G4/.5 A4/.5 | B4/1 D5/.5 G5/1.5 F5/.5 D5/.5 | "
            "C5/.5 F5/.5 A5/.75 G5/.25 F5/.5 E5/.5 C5/1 | B4/.5 E5/.5 G#5/3")
    water = ("E5/2 G5/1 C6/1 | B5/1 G5/3 | C6/1 A5/1 E5/1.5 D5/.5 | C5/1 A4/3 | "
             "E5/1 G5/1 C6/1.5 B5/.5 | D5/1 G5/1 B5/2 | A5/1 F5/1 C5/1 A4/1 | G#4/1 B4/1 E5/2")
    # Everything is on fire already: the motif as an alarm, answered by the low brass.
    t.tune("trumpet guitar", 0, "A4/.5 C5/.5 E5/.75 D5/.25 E5/2 | A4/.5 C5/.5 E5/.75 D5/.25 C5/.5 E5/1.5 | "
                                "A4/.5 C5/.5 F5/.75 E5/.25 F5/2 | G#4/.5 B4/.5 E5/.5 F5/.5 G#5/2", 0.85)
    t.tune("trombone", 0, "r/2 A3/.5 A3/.5 E3/1 | r/2 A3/.5 A3/.5 C4/1 | r/2 F3/.5 F3/.5 C4/1 | E3/1 G#3/1 B3/2", 0.85)
    t.pads("tremolo", range(0, 12), 57, 0.65)
    t.tune("guitar", 4, tune, 0.8)
    t.tune("trumpet guitar", 12, tune, 0.75)
    t.tune("flute", 20, water, 0.7)
    t.tune("strings", 20, water, 0.5, shift=-12)
    t.arp("harp", range(20, 28), 48, "0123456765432123", 0.25, 0.5)
    t.tune("lead", 28, tune, 0.85)
    t.tune("trumpet", 28, tune, 0.65)
    t.tune("guitar", 36, "A3/.5 C4/.5 E4/3 | r/1 A3/.5 C4/.5 E4/.75 D4/.25 C4/1 | A3/.5 C4/.5 F4/3 | G#3/.5 B3/.5 E4/3", 0.75)

    for bars, vel in ((range(0, 20), 0.55), (range(28, 40), 0.55)):
        for up in (1, 2, 3):  # strummed chords
            t.arp("strum", bars, 52, "".join(c if c == "." else str(up) for c in "x..x..x.xx.x..x."), 0.25, vel, 0.6)
    t.arp("marimba", range(12, 20), 57, "0.21.2.1", 0.5, 0.5)
    t.arp("marimba", range(28, 36), 57, "0.21.2.1", 0.5, 0.55)
    t.pads("strings", range(28, 36), 57, 0.5)
    heat = [(0, 1.2, 0), (1.5, 0.9, 0), (3, 0.8, 7)]
    t.bassline("bass", range(0, 20), 33, heat, 0.8)
    t.bassline("bass", range(20, 28), 33, [(0, 1.8, 0), (2, 1.8, 7)], 0.6)
    t.bassline("bass", range(28, 40), 33, heat, 0.8)
    for bars in (range(0, 20), range(28, 40)):
        t.drum("kick", bars, KICK, "x..xx.x.", 0.5, 0.75)
        t.drum("perc", bars, CLAP, "....x.......x.x.", 0.25, 0.5)
    t.drum("kick", range(20, 28), KICK, "x...x...", 0.5, 0.55)
    for bars in (range(0, 20), range(28, 40)):
        t.drum("perc", bars, BONGO_HI, "x.xx..x.x.xx..xx", 0.25, 0.5)
        t.drum("perc", bars, BONGO_LO, "....x.......x...", 0.25, 0.65)
        t.drum("perc", bars, CONGA_LO, "......x.......x.", 0.25, 0.6)
    t.drum("shaker", range(0, 40), SHAKER, "xoXoxoXoxoXoxoXo", 0.25, 0.5)
    for bar in (0, 4, 12, 20, 28):
        t.note("perc", bar * 4, 2, CRASH, 0.55)
    for bar in (3, 11, 27, 39):
        t.roll("perc", bar, 1, BONGO_HI, 0.35, 0.8)
    return t


def oil_rig():
    """Mission 4: the first real emergency. Heroic and pressing, with iron in the drums."""
    t = Track(126, 44, 4, {
        "horn": (60, 0, 0.15, 0.4, 0.0),
        "trumpet": (56, -2, -0.1, 0.35, 0.0),
        "lead": ("lead", -1, 0.05, 0.2, 0.2),
        "trombone": (57, -1, 0.25, 0.3, 0.0),
        "violins": (48, -1, -0.2, 0.4, 0.0),
        "ostinato": (48, -6, 0.3, 0.25, 0.0),
        "pads": (48, -11, 0.0, 0.45, 0.0),
        "bass": ("bass", -6, 0.0, 0.0, 0.0),
        "kick": ("kick", -6, 0.0, 0.0, 0.0),
        "snare": ("snare", -4, 0.0, 0.25, 0.0),
        "timpani": (47, -8, 0.0, 0.35, 0.0),
        "metal": ("kit", -10, 0.35, 0.35, 0.1),
        "perc": ("kit", -11, -0.2, 0.2, 0.0),
    }, reverb_sec=1.7)
    song = ["Cm", "Ab", "Eb", "Bb", "Cm", "Ab", "Bb", "Cm"]
    t.chords = (["Cm"] * 4 + song * 2 + ["Fm", "Fm", "Cm", "Cm", "Db", "Db", "G7", "G7"] + song
                + ["Ab", "Bb", "Cm", "Eb", "Ab", "Bb", "G7", "G7"])
    tune = ("C5/.5 Eb5/.5 G5/.75 F5/.25 Eb5/.5 C5/.5 Bb4/.5 C5/.5 | C5/.5 Eb5/.5 Ab5/.75 G5/.25 Eb5/1 C5/1 | "
            "Bb4/1 Eb5/1 G5/1.5 F5/.5 | F5/1 D5/1 Bb4/2 | "
            "C5/.5 Eb5/.5 G5/.75 F5/.25 Eb5/.5 C5/.5 Bb4/.5 C5/.5 | Eb5/.5 Ab5/.5 C6/2 Bb5/.5 Ab5/.5 | "
            "F5/.5 Bb5/.5 D6/1 C6/.5 Bb5/.5 F5/1 | G5/1 Eb5/.5 D5/.5 C5/2")
    danger = ("F3/1 Ab3/1 C4/1.5 Bb3/.5 | Ab3/1 F3/3 | G3/1 C4/1 Eb4/1.5 D4/.5 | C4/1 G3/3 | "
              "Ab3/1 Db4/1 F4/1.5 Eb4/.5 | Db4/1 Ab3/3 | B3/1 D4/1 G4/1.5 F4/.5 | D4/1 B3/1 G3/2")
    aboard = ("C5/2 Eb5/2 | D5/1 F5/1 Bb5/2 | G5/1.5 F5/.5 Eb5/1 C5/1 | Bb4/2 G4/1 Bb4/1 | "
              "C5/1 Eb5/1 Ab5/1.5 G5/.5 | F5/2 D5/2 | B4/1 D5/1 G5/2 | F5/1 D5/1 B4/2")
    t.tune("horn", 0, "r/2 C4/1 Eb4/1 | G4/4 | r/2 C4/1 Eb4/1 | G4/2 F4/2", 0.65)
    t.tune("horn", 4, tune, 0.8, shift=-12)
    t.tune("trumpet violins", 12, tune, 0.78)
    t.tune("trombone", 20, danger, 0.85)
    t.tune("horn", 20, danger, 0.7)
    t.tune("violins", 24, danger.split(" | ", 4)[4], 0.6, shift=12)
    t.tune("lead", 28, tune, 0.88)
    t.tune("trumpet", 28, tune, 0.72)
    t.tune("horn", 28, tune, 0.7, shift=-12)
    t.tune("violins", 36, aboard, 0.75)
    t.tune("horn", 36, aboard, 0.6, shift=-12)

    t.arp("ostinato", range(0, 36), 48, "0010201000102010", 0.25, 0.55, 0.6)
    t.arp("ostinato", range(36, 44), 48, "0.1.2.1.", 0.5, 0.5, 0.8)
    t.pads("pads", range(4, 44), 55, 0.55)
    drive = [(0, 0.45, 0), (0.5, 0.4, 0), (1.5, 0.4, 0), (2, 0.45, 0), (2.5, 0.4, 0), (3.5, 0.4, 7)]
    t.bassline("bass", range(0, 36), 36, drive, 0.75)
    t.bassline("bass", range(36, 44), 36, [(0, 1.8, 0), (2, 1.4, 0), (3.5, 0.4, 7)], 0.65)
    t.drum("kick", range(0, 4), KICK, "x...x...", 0.5, 0.6)
    for bars in (range(4, 20), range(28, 36)):
        t.drum("kick", bars, KICK, "x..xx.x.", 0.5, 0.78)
        t.drum("snare", bars, SNARE, "..x...x.", 0.5, 0.65)
        t.drum("perc", bars, HAT, "xoxoxoxo", 0.5, 0.55)
    t.drum("kick", range(20, 28), KICK, "x.xx..x.", 0.5, 0.75)
    t.drum("perc", range(20, 28), TOM_LOW, "x.x.x.xx", 0.5, 0.65)
    t.drum("kick", range(36, 44), KICK, "x...x...", 0.5, 0.6)
    t.drum("perc", range(36, 44), RIDE, "x.x.x.x.", 0.5, 0.45)
    t.drum("metal", range(0, 36), RIDE_BELL, "x.....x...x.....", 0.25, 0.55)
    t.drum("metal", range(0, 36), COWBELL, "............x...", 0.25, 0.4)
    for bar in (4, 12, 20, 28, 36):
        t.note("perc", bar * 4, 2, CRASH, 0.75)
        t.note("timpani", bar * 4, 1.5, Chord(t.chords[bar]).bass(41), 0.8)
    for bar in (3, 11, 27):
        t.roll("snare", bar, 1, SNARE, 0.35, 0.8)
    t.roll("timpani", 43, 3, 43, 0.2, 0.75)
    return t


def storm_force():
    """Mission 5: a ship on the rocks, in a storm. Huge waves in 6/8, and a sea tune that rides over them."""
    # Lengths of the tunes are in eighths (unit=.5), a bar of 6/8 is 3 beats.
    t = Track(156, 80, 3, {
        "wind": ("wind", -7, 0.2, 0.3, 0.0),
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
    t.chords = ["Em", "Em", "F", "F", "Em", "Em", "F", "B"] + storm + song + storm + wide + ["Em", "Em", "D", "D", "Em", "Em", "D", "B"]
    tune = ("E4/1 G4/1 B4/1.5 A4/.5 G4/1 E4/1 | D4/1 E4/4 E4/1 | G4/1 B4/1 D5/1.5 B4/.5 A4/1 G4/1 | F#4/1 A4/5 | "
            "E4/1 G4/1 B4/1.5 A4/.5 G4/1 E4/1 | E4/1 G4/2 C5/3 | C5/1 B4/1 A4/1 F#4/2 D4/1 | E4/6 | "
            "C5/1 E5/1 G5/1.5 F#5/.5 E5/1 C5/1 | B4/1 D5/5 | A4/1 C5/1 E5/1.5 D5/.5 C5/1 A4/1 | G4/1 B4/5 | "
            "C5/2 B4/1 A4/2 G4/1 | F#4/2 G4/1 A4/3 | B4/3 A4/1 G4/1 F#4/1 | E4/6")
    half = 0.5
    # Straight into the weather.
    for bar in range(0, 80, 4):
        t.note("wind", bar * 3, 11, 76 if bar % 8 else 80, 0.9 if bar < 24 or 40 <= bar < 56 else 0.5)
    t.arp("low", range(0, 80), 28, "0.....", half, 0.6, 5.5)
    t.arp("ostinato", range(0, 24), 52, "013213", half, 0.62, 0.7)
    t.arp("ostinato", range(24, 40), 52, "012321", half, 0.5, 0.7)
    t.arp("ostinato", range(40, 56), 52, "013213", half, 0.62, 0.7)
    t.arp("ostinato", range(56, 80), 52, "012321", half, 0.55, 0.7)
    t.arp("pizz", range(24, 40), 64, "0..2..", half, 0.5)
    t.arp("pizz", range(56, 80), 64, "0..2..", half, 0.5)
    t.tune("horn", 0, "E4/2 G4/1 B4/3 | r/6 | F4/2 A4/1 C5/3 | r/6 | E4/2 G4/1 B4/3 | r/6 | F4/2 A4/1 C5/3 | B4/3 D#4/3", 0.75, unit=half)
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
    for at in (8, 40):
        t.tune("trombone", at, f"{dark} | {dark}", 0.8, unit=half)
        t.tune("horn", at + 4, dark, 0.75, shift=12, unit=half)
        t.tune("trumpet trombone", at + 8, "A3/2 C4/1 E4/3 | D4/1 C4/5 | C4/2 E4/1 G4/3 | F#4/1 E4/5", 0.75, unit=half)
        t.tune("violins", at + 8, "A5/2 C6/1 E6/3 | D6/1 C6/5 | C6/2 E6/1 G6/3 | F#6/1 E6/5", 0.7, shift=-12, unit=half)
        t.tune("trumpet violins", at + 12, "F#5/3 E5/3 | C5/3 A4/3 | B4/6 | D#5/3 F#5/3", 0.8, unit=half)
    # Out of the storm: the motif at half speed, by the menu's lead.
    slow = ("E5/2 G5/2 B5/3 A5/1 G5/2 E5/2 | D5/2 E5/10 | G5/2 B5/2 D6/3 B5/1 A5/2 G5/2 | F#5/2 A5/10 | "
            "E5/2 G5/2 B5/3 A5/1 G5/2 E5/2 | E5/2 G5/2 C6/8 | B5/2 A5/2 F#5/2 D5/2 F#5/2 A5/2 | E5/6 | D#5/3 F#5/3")
    t.tune("lead", 56, slow, 0.85, unit=half)
    t.tune("horn", 56, slow, 0.75, shift=-12, unit=half)
    t.tune("violins", 56, slow, 0.55, unit=half)
    t.tune("horn", 73, "r/3 E4/1 G4/1 B4/7", 0.5, unit=half)

    t.pads("pads", range(0, 80), 55, 0.58)
    rolling = [(0, 1.3, 0), (1.5, 0.9, 0), (2.5, 0.4, 7)]
    pounding = [(i * 0.5, 0.4, 0) for i in range(6)]
    t.bassline("bass", range(24, 40), 28, rolling, 0.7)
    t.bassline("bass", range(56, 72), 28, rolling, 0.75)
    t.drum("taiko", range(0, 8), 45, "X..x..", half, 0.6)
    t.drum("taiko", range(24, 40), 45, "x..x.o", half, 0.65)
    t.drum("taiko", range(56, 72), 45, "X..x.o", half, 0.72)
    t.drum("taiko", range(72, 80), 45, "x..o..", half, 0.55)
    for storming in (range(8, 24), range(40, 56)):
        t.bassline("bass", storming, 28, pounding, 0.7)
        t.drum("taiko", storming, 45, "Xoox.x", half, 0.7)
        t.drum("snare", storming, SNARE, "oooXoo", half, 0.55)
    t.drum("snare", range(24, 40), SNARE, "o.oX.o", half, 0.55)
    t.drum("snare", range(56, 72), SNARE, "o.oX.o", half, 0.62)
    t.drum("cymbal", range(24, 40), HAT, "x.xx.x", half, 0.45)
    t.drum("cymbal", range(56, 72), RIDE, "x.xx.x", half, 0.5)
    for bar in (0, 4, 8, 16, 24, 40, 48, 56, 64):  # breakers
        t.note("cymbal", bar * 3, 2, CRASH, 0.75)
    for bar, pitch in ((7, 47), (23, 47), (39, 40), (55, 47), (79, 47)):
        t.roll("timpani", bar, 3, pitch, 0.2, 0.85)
    for bar in (0, 2, 4, 6, 8, 10, 12, 14, 24, 32, 40, 42, 44, 46, 56, 64, 72):
        t.note("timpani", bar * 3, 1.5, Chord(t.chords[bar]).bass(40), 0.75)
    return t


def meltdown():
    """Mission 6: a reactor about to melt. A clock that never stops, alarms, and harmony that creeps upwards."""
    t = Track(138, 48, 4, {
        "clock": ("kit", -5, 0.3, 0.25, 0.15),
        "geiger": ("kit", -15, -0.45, 0.2, 0.1),
        "siren": ("siren", -5, -0.2, 0.5, 0.2),
        "pulse": ("bass", -4, 0.0, 0.0, 0.0),
        "tremolo": (44, -7, 0.1, 0.35, 0.0),
        "strings": (48, -4, -0.15, 0.35, 0.0),
        "violin": (40, 0, -0.1, 0.45, 0.1),
        "trombone": (57, -1, 0.2, 0.3, 0.0),
        "trumpet": (56, -4, -0.1, 0.35, 0.0),
        "lead": ("lead", 0, 0.05, 0.2, 0.2),
        "piano": (0, -6, -0.3, 0.35, 0.15),
        "kick": ("kick", -6, 0.0, 0.0, 0.0),
        "snare": ("snare", -4, 0.0, 0.2, 0.0),
        "perc": ("kit", -12, 0.15, 0.2, 0.0),
    }, reverb_sec=1.6)
    song = ["C#m", "A", "B", "G#", "C#m", "A", "F#m", "G#"]
    t.chords = (["C#m"] * 4 + ["D", "D", "C#m", "C#m"] + ["C#m", "C#m", "D", "D"] * 2
                + ["C#m", "C#m", "Dm", "Dm", "D#m", "D#m", "G#", "G#"] + song
                + ["C#m", "A", "E", "B", "C#m", "F#m", "G#", "G#"] + song)
    # The motif will not come out whole at first: its fifth is flat, or it breaks off.
    t.tune("piano", 0, "C#3/.5 E3/.5 G3/3 | r/4 | C#3/.5 E3/.5 G3/.75 F#3/.25 E3/2 | r/4 | "
                       "D3/.5 F#3/.5 A3/3 | r/4 | C#3/.5 E3/.5 G3/.75 F#3/.25 E3/.5 C#3/1.5 | r/4", 0.8)
    creep = ("C#4/.5 E4/.5 G#4/.75 F#4/.25 E4/.5 C#4/.5 B3/.5 C#4/.5 | E4/1 C#4/3 | "
             "D4/.5 F#4/.5 A4/.75 G4/.25 F#4/.5 D4/.5 C#4/.5 D4/.5 | F#4/1 D4/3")
    t.tune("trombone", 8, f"{creep} | {creep}", 0.75)
    t.tune("strings", 12, creep, 0.6, shift=12)
    # Three fuel rods, each a semitone higher; then the coolant.
    rod = ["C#4/1 E4/1 G#4/1.5 F#4/.5 | E4/.5 G#4/.5 C#5/3", "D4/1 F4/1 A4/1.5 G4/.5 | F4/.5 A4/.5 D5/3",
           "D#4/1 F#4/1 A#4/1.5 G#4/.5 | F#4/.5 A#4/.5 D#5/3", "D#5/1 C5/1 G#4/2 | F#4/1 D#4/1 C4/2"]
    t.tune("trombone strings", 16, " | ".join(rod), 0.8)
    tune = ("C#5/.5 E5/.5 G#5/.75 F#5/.25 E5/.5 C#5/.5 B4/.5 C#5/.5 | E5/.5 C#5/.5 A4/1.5 A4/.5 C#5/.5 E5/.5 | "
            "D#5/.5 F#5/.5 B5/.75 A5/.25 F#5/.5 D#5/.5 B4/1 | C5/.5 D#5/.5 G#5/3 | "
            "C#5/.5 E5/.5 G#5/.75 F#5/.25 E5/.5 C#5/.5 B4/.5 C#5/.5 | E5/1 A5/1 G#5/1 E5/1 | "
            "F#5/.5 A5/.5 C#6/.75 B5/.25 A5/.5 F#5/.5 E5/.5 F#5/.5 | G#5/1 F#5/.5 D#5/.5 C5/2")
    t.tune("lead", 24, tune, 0.85)
    t.tune("violin", 32, "G#4/2 C#5/1 E5/1 | C#5/1 A4/3 | B4/1 E5/1 G#5/1.5 F#5/.5 | D#5/1 B4/3 | "
                         "E5/1 G#5/1 C#6/1.5 B5/.5 | A5/1 F#5/3 | G#5/2 D#5/2 | C5/4", 0.75)
    t.tune("lead", 40, tune, 0.9)
    t.tune("trumpet", 40, tune, 0.75)
    t.tune("trombone", 40, tune, 0.7, shift=-12)

    t.drum("clock", range(0, 48), BLOCK_HI, "x...x...", 0.5, 0.55)
    t.drum("clock", range(0, 48), BLOCK_LO, "..x...x.", 0.5, 0.5)
    clicks = np.random.default_rng(6)
    for bar in range(48):
        for step in np.flatnonzero(clicks.random(32) < (0.12 if bar < 16 else 0.22)):
            t.note("geiger", bar * 4 + step / 8, 0.05, STICK, 0.3 + 0.4 * clicks.random())
    for bar in (2, 6, 10, 14, 22, 23, 26, 30, 42, 46):
        t.note("siren", bar * 4, 0.9, 80, 0.6)
        t.note("siren", bar * 4 + 1, 0.9, 76 if t.chords[bar] in ("C#m", "A") else 75, 0.6)
    eighths = [(i * 0.5, 0.38, 0) for i in range(8)]
    t.bassline("pulse", range(0, 8), 37, eighths, 0.55)
    t.bassline("pulse", range(8, 32), 37, [(b, d, 12 if b in (1.5, 3) else 0) for b, d, _ in eighths], 0.75)
    t.bassline("pulse", range(32, 40), 37, [(0, 0.4, 0), (0.5, 0.4, 0), (2, 0.4, 0), (2.5, 0.4, 0)], 0.6)
    t.bassline("pulse", range(40, 48), 37, [(b, d, 12 if b in (1.5, 3) else 0) for b, d, _ in eighths], 0.8)
    t.pads("tremolo", range(4, 32), 56, 0.5)
    t.pads("strings", range(32, 40), 52, 0.45)
    t.arp("strings", range(24, 32), 61, "0121012101210121", 0.25, 0.5, 0.7)
    t.arp("strings", range(40, 48), 61, "0121012101210121", 0.25, 0.55, 0.7)
    t.arp("piano", range(32, 40), 49, "0.1.2.1.", 0.5, 0.5)
    t.drum("kick", range(4, 16), KICK, "x..x..x.", 0.5, 0.65)
    t.drum("kick", range(16, 24), KICK, "x.x.x.x.", 0.5, 0.7)
    for bars in (range(24, 32), range(40, 48)):
        t.drum("kick", bars, KICK, "x.x.x.x.", 0.5, 0.8)
        t.drum("snare", bars, SNARE, "..X...X.", 0.5, 0.65)
        t.drum("perc", bars, HAT, "xoXoxoXoxoXoxoXo", 0.25, 0.5)
    t.drum("kick", range(32, 40), KICK, "xx..xx..", 0.5, 0.6)
    for bar in (16, 24, 32, 40):
        t.note("perc", bar * 4, 2, CRASH, 0.75)
    for bar in (15, 23, 39):
        t.roll("snare", bar, 2, SNARE, 0.2, 0.8)
    return t


def ice_station():
    """Mission 7: a research station on fire in the ice, and little fuel. It opens as a race against the cold with
    an SOS blinking over it; only then does the wide, lonely landscape show."""
    t = Track(126, 48, 4, {
        "celesta": (8, 0, 0.2, 0.5, 0.3),
        "musicbox": (10, -9, -0.4, 0.5, 0.35),
        "glass": ("glass", -9, 0.0, 0.5, 0.2),
        "sos": ("sonar", -4, 0.35, 0.6, 0.35),
        "choir": (52, -7, 0.0, 0.5, 0.0),
        "strings": (48, -1, -0.1, 0.4, 0.0),
        "ostinato": (48, -5, 0.3, 0.25, 0.0),
        "harp": (46, -8, -0.25, 0.45, 0.1),
        "horn": (60, 0, -0.2, 0.4, 0.0),
        "trombone": (57, -2, 0.2, 0.35, 0.0),
        "lead": ("lead", -1, 0.05, 0.3, 0.25),
        "wind": ("wind", -13, -0.2, 0.4, 0.0),
        "bass": ("bass", -6, 0.0, 0.0, 0.0),
        "kick": ("kick", -6, 0.0, 0.1, 0.0),
        "taiko": (116, -9, 0.0, 0.35, 0.0),
        "snare": ("snare", -5, 0.0, 0.3, 0.0),
        "perc": ("kit", -11, 0.15, 0.3, 0.1),
    }, reverb_sec=2.3)
    race = ["Bm", "G", "D", "A", "Bm", "G", "Em", "F#"]
    calm = ["Bm", "Bm", "G", "G", "Em7", "Em7", "F#7", "F#7"]
    t.chords = (["Bm", "Bm", "G", "F#"] + race + calm + ["Bm", "Bm", "G", "G", "D", "D", "Asus2", "Asus2"]
                + calm + race + ["Bm", "Bm", "G", "F#"])
    iced = ("B4/1 D5/1 F#5/1.5 E5/.5 D5/1 B4/1 A4/1 B4/1 | D5/1 F#5/1 A5/1.5 F#5/.5 E5/1 D5/1 B4/2 | "
            "E5/1 G5/1 B5/1.5 A5/.5 G5/1 E5/1 D5/1 E5/1 | C#5/2 F#5/2 E5/2 C#5/2")
    against = ("B4/1 D5/1 F#5/1.5 E5/.5 | D5/1 B4/3 | F#4/1 A4/1 D5/1.5 C#5/.5 | C#5/1 A4/3 | "
               "B4/1 D5/1 F#5/1.5 E5/.5 | D5/1 B4/1 G4/2 | G4/1 B4/1 E5/1.5 D5/.5 | C#5/2 A#4/2")
    # Mayday: the motif at the menu's pace, straight away.
    alarm = "B3/.5 D4/.5 F#4/.75 E4/.25 F#4/2 | B3/.5 D4/.5 F#4/.75 E4/.25 D4/2 | G3/.5 B3/.5 D4/3 | F#3/.5 A#3/.5 C#4/3"
    for bar in (0, 44):
        t.tune("horn trombone", bar, alarm, 0.85)
    # Morse: three short, three long, three short, over two bars.
    for bar in (0, 2, 20, 24, 44, 46):
        beat = bar * 4
        for length in (0.5, 0.5, 1.0, 1, 1, 1.5, 0.5, 0.5, 0.5):
            fifth = {"Bm": 90, "F#": 85}.get(t.chords[int(beat // 4)], 86)
            t.note("sos", beat, length * 0.8, fifth, 0.8 if length >= 1 else 0.6)
            beat += length
    t.tune("strings", 4, against, 0.82)
    t.tune("horn", 4, against, 0.72, shift=-12)
    t.tune("lead", 12, iced, 0.82)
    t.tune("strings", 12, iced, 0.65)
    t.tune("celesta", 12, iced, 0.55, shift=12)
    # The wind drops: nothing but snow.
    t.tune("celesta", 20, "B4/1 D5/1 F#5/1.5 E5/.5 D5/1 B4/1 A4/1 B4/1 | D5/1 F#5/1 A5/1.5 F#5/.5 E5/1 D5/1 B4/2 | "
                          "A5/3 F#5/1 D5/4 | E5/3 C#5/1 E5/4", 0.75)
    t.tune("strings", 28, iced, 0.7)
    t.tune("celesta", 28, iced, 0.65, shift=12)
    # And back into the race.
    t.tune("lead strings", 36, against, 0.85)
    t.tune("horn", 36, against, 0.75, shift=-12)

    t.arp("musicbox", range(4, 48), 71, "0.2.4.3.", 0.5, 0.45)
    t.arp("harp", range(12, 36), 47, "01234321", 0.5, 0.45)
    for bars in (range(0, 12), range(36, 48)):
        t.arp("ostinato", bars, 47, "0010201000102010", 0.25, 0.6, 0.7)
        t.bassline("bass", bars, 35, [(0, 0.45, 0), (0.5, 0.4, 0), (1.5, 0.9, 0), (2.5, 0.4, 0), (3, 0.45, 7), (3.5, 0.4, 0)], 0.78)
        t.drum("taiko", bars, 45, "X..x..x.x.....x.", 0.25, 0.65)
        t.drum("kick", bars, KICK, "x..xx.x.", 0.5, 0.75)
        t.drum("snare", bars, SNARE, "..x...x.", 0.5, 0.55)
        t.drum("perc", bars, HAT, "xoxoxoxo", 0.5, 0.5)
    t.arp("ostinato", range(12, 20), 47, "01210121", 0.5, 0.55, 0.7)
    t.arp("ostinato", range(28, 36), 47, "01210121", 0.5, 0.5, 0.7)
    t.pads("glass", range(12, 36), 59, 0.6)
    t.pads("choir", range(0, 20), 54, 0.6)
    t.pads("choir", range(28, 48), 54, 0.6)
    for bar in range(0, 48, 4):
        t.note("wind", bar * 4 + (bar % 8) / 2, 12, 78 if bar % 8 else 74, 0.7)
    t.bassline("bass", range(12, 20), 35, [(0, 1.3, 0), (1.5, 0.9, 0), (3, 0.9, 7)], 0.7)
    t.bassline("bass", range(20, 28), 35, [(0, 3.6, 0)], 0.5)
    t.bassline("bass", range(28, 36), 35, [(0, 2.8, 0), (3, 0.9, 7)], 0.6)
    t.drum("kick", range(12, 20), KICK, "x..x..x.", 0.5, 0.7)
    t.drum("kick", range(20, 28), KICK, "x.......", 0.5, 0.5)
    t.drum("kick", range(28, 36), KICK, "x.....x.", 0.5, 0.6)
    t.drum("perc", range(12, 20), STICK, "....x...", 0.5, 0.6)
    t.drum("perc", range(20, 36), STICK, "....x...", 0.5, 0.4)
    t.drum("perc", range(12, 36), RIDE, "x.x.x.x.", 0.5, 0.35)
    for bar in (0, 4, 12, 36, 44):
        t.note("perc", bar * 4, 3, CRASH, 0.75)
    t.roll("taiko", 35, 4, 45, 0.15, 0.9)
    for bar in (3, 47):
        t.roll("snare", bar, 1, SNARE, 0.3, 0.75)
    return t


def sub_zero():
    """Mission 8: terrorists after the warheads of a stricken submarine.

    Under attack from the first beat: a missile alarm, shrieking strings, a heartbeat that races. The black
    helicopters strike; a lament for the sailors, with the clock still running under it; the enemy on the watch;
    and the lament again with the whole orchestra and all the drums."""
    t = Track(112, 40, 4, {
        "alarm": ("siren", -6, 0.3, 0.4, 0.15),
        "shriek": (48, -3, -0.25, 0.3, 0.0),
        "sonar": ("sonar", -4, -0.3, 0.7, 0.5),
        "heart": ("kick", -2, 0.0, 0.1, 0.0),
        "piano": (0, -2, -0.2, 0.35, 0.1),
        "tremolo": (44, -5, 0.2, 0.4, 0.0),
        "bassoon": (70, -2, 0.25, 0.35, 0.05),
        "spy": (45, -3, -0.25, 0.3, 0.0),
        "cello": (42, 1, -0.1, 0.5, 0.0),
        "choir": (52, -4, 0.0, 0.55, 0.0),
        "strings": (48, -2, -0.15, 0.45, 0.0),
        "low": (43, -9, 0.1, 0.3, 0.0),
        "trombone": (57, 1, 0.2, 0.35, 0.0),
        "horn": (60, -2, -0.2, 0.4, 0.0),
        "lead": ("lead", -3, 0.05, 0.3, 0.2),
        "bass": ("bass", -5, 0.0, 0.0, 0.0),
        "march": ("kit", -7, 0.1, 0.3, 0.0),
        "taiko": (116, -7, 0.0, 0.35, 0.0),
        "ticking": ("kit", -14, 0.35, 0.2, 0.0),
        "cymbal": ("kit", -17, -0.2, 0.35, 0.0),
    }, reverb_sec=2.0)
    grief = ["Fm", "Db", "Ab", "Eb", "Fm", "Bbm", "C", "C"]
    # The harmony of the attack leans a semitone up, again and again, and never settles.
    t.chords = (["Fm", "Gb", "Fm", "Gb", "Fm", "Gb", "G", "C"] + ["Fm", "Fm", "Gb", "Gb", "Fm", "Fm", "Gb", "C"] + grief
                + ["Fm", "Fm", "Db", "Db", "Bbm", "Bbm", "C", "C"] + grief)
    lament = ("C4/2 F4/1 Ab4/1 | F4/1 Db4/3 | Eb4/1 Ab4/1 C5/1.5 Bb4/.5 | G4/1 Eb4/3 | "
              "Ab4/1 C5/1 F5/1.5 Eb5/.5 | Db5/1 Bb4/3 | C5/2 G4/2 | E4/4")
    # No warning: the motif hammered out low, its fifth bent flat, with brass stabs that climb.
    t.tune("piano trombone", 0, "F2/.5 Ab2/.5 C3/.75 B2/.25 Ab2/.5 F2/1.5 | Gb2/.5 Bb2/.5 Db3/.75 C3/.25 Bb2/.5 Gb2/1.5 | "
                                "F2/.5 Ab2/.5 C3/.75 B2/.25 Ab2/.5 F2/1.5 | Gb2/.5 Bb2/.5 Db3/.75 C3/.25 Bb2/.5 Gb2/1.5 | "
                                "F3/.5 Ab3/.5 C4/.75 B3/.25 Ab3/.5 F3/1.5 | Gb3/.5 Bb3/.5 Db4/.75 C4/.25 Bb3/.5 Gb3/1.5 | "
                                "G3/.5 B3/.5 D4/.75 C4/.25 B3/.5 G3/1.5 | C4/.5 C4/.5 E4/1 G4/2", 0.92)
    t.tune("horn", 0, "r/3 C4/.5 C4/.5 | Db4/1 r/2 C4/.5 C4/.5 | C4/1 r/2 C4/.5 C4/.5 | Db4/1 r/2 Db4/.5 Db4/.5 | "
                      "F4/1 r/2 F4/.5 F4/.5 | Gb4/1 r/2 Gb4/.5 Gb4/.5 | G4/1 r/2 G4/.5 G4/.5 | G4/.5 G4/.5 G4/3", 0.88)
    # Shrieks: two notes a semitone apart, short, high, off the beat.
    for bar in range(0, 8):
        top = 72 + Chord(t.chords[bar]).pcs[-1]
        for beat in ((1.5, 2, 3.5) if bar < 4 else (0.5, 1.5, 2, 3, 3.5)):
            t.note("shriek", bar * 4 + beat, 0.22, top, 0.85)
            t.note("shriek", bar * 4 + beat, 0.22, top + 11, 0.75)
    # A missile locks on: the beeps come closer together.
    for bar, step in ((0, 1), (1, 1), (2, 1), (3, 0.5), (4, 0.5), (5, 0.5), (6, 0.25), (7, 0.25), (15, 0.25)):
        for i in range(int(4 / step)):
            t.note("alarm", bar * 4 + i * step, step * 0.45, 72 + Chord(t.chords[bar]).pcs[-1], 0.7)
    # The black helicopters.
    strike = "F3/.5 Ab3/.5 C4/.75 Bb3/.25 Ab3/.5 F3/.5 Eb3/.5 F3/.5 | Ab3/.5 C4/.5 F4/3"
    shift = "Gb3/.5 Bb3/.5 Db4/.75 C4/.25 Bb3/.5 Gb3/.5 F3/.5 Gb3/.5 | Bb3/.5 Db4/.5 Gb4/3"
    t.tune("trombone horn", 8, f"{strike} | {shift} | {strike} | Bb3/1 Db4/1 Gb4/1.5 F4/.5 | E4/1.5 C4/.5 G3/2", 0.92)
    t.arp("strings", range(0, 16), 65, "0121012101210121", 0.25, 0.58, 0.7)
    t.tune("cello", 16, lament, 0.8, shift=-12)
    # They are watching: the motif on tiptoe, its top note slipping down in semitones.
    t.tune("bassoon", 24, "r/1 F3/.5 Ab3/.5 C4/1 B3/1 | Bb3/.5 Ab3/.5 F3/3 | r/1 F3/.5 Ab3/.5 Db4/1 C4/1 | B3/.5 Bb3/.5 Ab3/3 | "
                          "r/1 Bb3/.5 Db4/.5 F4/1 E4/1 | Eb4/.5 Db4/.5 Bb3/3 | r/1 C4/.5 E4/.5 G4/1 Gb4/1 | F4/.5 E4/.5 C4/3", 0.8)
    t.tune("strings", 32, lament, 0.85, shift=12)
    t.tune("cello", 32, lament, 0.75)
    t.tune("lead", 32, lament, 0.65, shift=12)

    for bar in (0, 2, 4, 8, 12, 16, 20, 24, 26, 28, 30, 32, 36):
        t.note("sonar", bar * 4 + (2 if 16 <= bar < 24 or bar >= 32 else 0), 0.5, 84 if t.chords[bar] in ("Fm", "Db", "C") else 82, 0.7)
    t.drum("heart", range(0, 16), KICK, "x.xxx.x.x.xxx.x.", 0.25, 0.8)
    t.drum("heart", range(16, 32), KICK, "xo..xo..xo..xo..", 0.25, 0.72)
    t.drum("heart", range(32, 40), KICK, "x..x..x.x..x..x.", 0.25, 0.75)
    t.drum("ticking", range(0, 40), BLOCK_HI, "x.o.x.o.x.o.x.o.", 0.25, 0.6)
    t.arp("spy", range(16, 32), 41, "0.03.0.2", 0.5, 0.65, 0.6)
    t.pads("tremolo", range(0, 16), 53, 0.72)
    t.pads("tremolo", range(24, 32), 60, 0.55)
    t.pads("choir", range(0, 8), 53, 0.6)
    t.pads("choir", range(16, 24), 53, 0.6)
    t.pads("choir", range(32, 40), 57, 0.75)
    t.bassline("low", range(0, 40), 29, [(0, 3.8, 0)], 0.6)
    gallop = [(b + d, 0.2, 0) for b in range(4) for d in (0, 0.5, 0.75)]
    t.bassline("bass", range(0, 16), 29, gallop, 0.8)
    t.bassline("bass", range(16, 24), 29, [(0, 1.4, 0), (1.5, 0.4, 0), (2, 1.4, 0), (3.5, 0.4, 0)], 0.6)
    t.bassline("bass", range(24, 32), 29, [(0, 0.4, 0), (0.5, 0.4, 0), (1.5, 0.4, 0), (2.5, 0.4, 0), (3.5, 0.4, 7)], 0.6)
    t.bassline("bass", range(32, 40), 29, [(i * 0.5, 0.4, 12 if i in (3, 6) else 0) for i in range(8)], 0.78)
    t.drum("march", range(0, 16), SNARE, "x..oX.oox.ooX.xx", 0.25, 0.62)
    t.drum("march", range(24, 32), SNARE, "x..ox.oox..oxxoo", 0.25, 0.38)
    t.drum("march", range(32, 40), SNARE, "x..oX.oox..oX.oo", 0.25, 0.5)
    t.drum("taiko", range(0, 16), 45, "X..x..x.X.xx..xx", 0.25, 0.72)
    t.drum("taiko", range(16, 24), 45, "x.......", 0.5, 0.45)
    t.drum("taiko", range(32, 40), 45, "X.....x.x.......", 0.25, 0.65)
    for bars in (range(0, 16), range(32, 40)):
        t.drum("cymbal", bars, HAT, "x.x.x.x.", 0.5, 0.5)
    t.drum("cymbal", range(24, 32), HAT, "..x...x.", 0.5, 0.4)
    for bar in (0, 4, 8, 12, 32, 36):
        t.note("cymbal", bar * 4, 3, CRASH, 0.85)
    t.roll("taiko", 31, 3, 45, 0.15, 0.9)
    for bar in (7, 31, 39):
        t.roll("march", bar, 1.5, SNARE, 0.3, 0.9)
    return t


def volcano():
    """Mission 9: Cable Guy has been kidnapped. A chase from the first bar; his own tune returns, in the minor."""
    t = Track(152, 56, 4, {
        "trombone": (57, 0, 0.15, 0.3, 0.0),
        "horn": (60, -2, -0.2, 0.35, 0.0),
        "trumpet": (56, -4, -0.1, 0.35, 0.0),
        "lead": ("lead", 0, 0.05, 0.2, 0.15),
        "clarinet": (71, 0, 0.1, 0.45, 0.1),
        "strings": (48, -5, -0.1, 0.35, 0.0),
        "tremolo": (44, -8, 0.2, 0.35, 0.0),
        "choir": (52, -8, 0.0, 0.5, 0.0),
        "bass": ("bass", -5, 0.0, 0.0, 0.0),
        "kick": ("kick", -5, 0.0, 0.0, 0.0),
        "snare": ("snare", -3, 0.0, 0.2, 0.0),
        "taiko": (116, -9, 0.0, 0.3, 0.0),
        "perc": ("kit", -11, 0.15, 0.2, 0.0),
    }, reverb_sec=1.5)
    low, high = ["Bm", "Bm", "C", "C", "Bm", "Bm", "G", "F#"], ["Bm", "G", "D", "A", "Bm", "G", "C", "F#"]
    t.chords = (["Bm", "Bm", "C", "Bm"] + low + high + ["Bm", "C", "Bm", "C", "Em", "F", "F#", "F#"]
                + ["Bm", "G", "Em", "F#"] * 2 + high + low + ["Bm", "C", "F#", "F#"])
    lit = "B3/.5 D4/.5 F#4/.75 E4/.25 D4/.5 B3/.5 A3/.5 B3/.5 | D4/.5 F#4/.5 B4/.75 A4/.25 F#4/2 | "
    fire = (lit + "C4/.5 E4/.5 G4/.75 F#4/.25 E4/.5 C4/.5 B3/.5 C4/.5 | E4/.5 G4/.5 C5/.75 B4/.25 G4/2 | "
            + lit + "B4/1.5 A4/.5 G4/1 D4/1 | C#4/.5 F#4/.5 A#4/3")
    blaze = ("B4/.5 D5/.5 F#5/.75 E5/.25 D5/.5 B4/.5 A4/.5 B4/.5 | D5/.5 G5/.5 B5/.75 A5/.25 G5/.5 D5/.5 B4/1 | "
             "F#5/1 A5/1 D6/1.5 C#6/.5 | C#6/1 B5/.5 A5/.5 E5/2 | "
             "B4/.5 D5/.5 F#5/.75 E5/.25 D5/.5 B4/.5 A4/.5 B4/.5 | D5/.5 G5/.5 B5/3 | C6/1.5 B5/.5 G5/1 E5/1 | F#5/.5 A#5/.5 C#6/3")
    # CABLE_GUY, note for note, but in B minor.
    taken = ("B4/.5 D5/.5 F#5/.75 E5/.25 D5/.5 B4/.5 A#4/.5 B4/.5 | D5/.5 G5/.5 B5/.75 A5/.25 G5/.5 F#5/.5 D5/1 | "
             "G4/.5 B4/.5 E5/.5 D#5/.5 D5/.5 C#5/.5 C5/.5 B4/.5 | A#4/1 C#5/.5 E5/.5 F#5/2")
    t.tune("trombone", 0, "B2/.5 D3/.5 F#3/3 | r/4 | C3/.5 E3/.5 G3/3 | F#3/1 D3/1 B2/2", 0.85)
    t.tune("trombone horn", 4, fire, 0.88)
    t.tune("lead", 12, blaze, 0.88)
    t.tune("trumpet", 12, blaze, 0.7, shift=-12)
    # Missiles: dodge up, dodge down.
    t.tune("strings trumpet", 20, "B4/.5 D5/.5 F#5/.5 B5/.5 r/2 | C5/.5 E5/.5 G5/.5 C6/.5 r/2 | B5/.5 F#5/.5 D5/.5 B4/.5 r/2 | "
                                  "C6/.5 G5/.5 E5/.5 C5/.5 r/2 | E5/.5 G5/.5 B5/1 r/2 | F5/.5 A5/.5 C6/1 r/2 | "
                                  "F#5/1 A#5/1 C#6/2 | A#5/1 F#5/1 C#5/2", 0.8)
    t.tune("trombone horn", 20, "r/2 B3/.5 B3/.5 D4/1 | r/2 C4/.5 C4/.5 E4/1 | r/2 B3/.5 B3/.5 D4/1 | r/2 C4/.5 C4/.5 G3/1 | "
                                "r/2 E3/.5 G3/.5 B3/1 | r/2 F3/.5 A3/.5 C4/1 | F#3/1 A#3/1 C#4/2 | A#3/1 F#3/1 C#3/2", 0.88)
    t.tune("clarinet", 28, taken, 0.8)
    t.tune("clarinet", 32, taken, 0.8)
    t.tune("strings", 32, taken, 0.65)
    t.tune("lead", 36, blaze, 0.9)
    t.tune("trumpet strings", 36, blaze, 0.72)
    t.tune("trombone horn", 44, fire, 0.9)
    t.tune("lead", 44, fire, 0.75, shift=12)
    t.tune("trombone", 52, "B2/.5 D3/.5 F#3/3 | C3/.5 E3/.5 G3/3 | F#3/1 A#3/1 C#4/2 | F#3/.5 F#3/.5 F#3/.5 F#3/.5 F#3/2", 0.85)

    pulse = [(i * 0.5, 0.4, up) for i, up in enumerate((0, 0, 12, 0, 0, 12, 0, 0))]
    t.bassline("bass", range(0, 28), 35, pulse, 0.8)
    t.bassline("bass", range(28, 36), 35, [(0, 0.8, 0), (1.5, 0.4, 0), (2, 0.8, 0), (3.5, 0.4, 7)], 0.65)
    t.bassline("bass", range(36, 56), 35, pulse, 0.82)
    t.arp("strings", range(0, 12), 59, "0010200102001020", 0.25, 0.5, 0.7)
    t.arp("strings", range(44, 56), 59, "0010200102001020", 0.25, 0.5, 0.7)
    t.pads("tremolo", range(20, 36), 57, 0.55)
    t.pads("choir", range(12, 20), 57, 0.6)
    t.pads("choir", range(28, 52), 57, 0.6)
    for bars in (range(0, 28), range(36, 56)):
        t.drum("kick", bars, KICK, "x.x.x.x.", 0.5, 0.78)
        t.drum("taiko", bars, 45, "X..x..x.X.x...x.", 0.25, 0.6)
    for bars in (range(4, 28), range(36, 54)):
        t.drum("snare", bars, SNARE, "..X...X.", 0.5, 0.65)
        t.drum("perc", bars, HAT, "xoxoxoxo", 0.5, 0.6)
    t.drum("kick", range(28, 36), KICK, "x..xx...", 0.5, 0.65)
    t.drum("perc", range(28, 36), RIDE, "x.x.x.x.", 0.5, 0.5)
    for bar in (0, 4, 12, 20, 28, 36, 40, 44, 52):
        t.note("perc", bar * 4, 2, CRASH, 0.75)
    for bar in (3, 19, 27, 35, 55):
        t.roll("snare", bar, 2, SNARE, 0.3, 0.85)
    return t


def tornado():
    """Bermuda, day 1: holiday guests in mid-air inside a tornado. A waltz that spins too fast; the eye is calm."""
    # Lengths of the tunes are in eighths (unit=.5), six to a bar.
    t = Track(176, 80, 3, {
        "wind": ("wind", -6, 0.0, 0.35, 0.0),
        "whirl": (48, -5, -0.35, 0.3, 0.0),
        "whirl2": (48, -7, 0.35, 0.3, 0.0),
        "violins": (48, -1, -0.1, 0.4, 0.0),
        "steel": (114, 0, 0.15, 0.35, 0.15),
        "trombone": (57, 0, 0.2, 0.35, 0.0),
        "horn": (60, -2, -0.2, 0.4, 0.0),
        "lead": ("lead", 0, 0.05, 0.25, 0.2),
        "choir": (52, -8, 0.0, 0.5, 0.0),
        "glass": ("glass", -9, 0.0, 0.5, 0.2),
        "bass": ("bass", -6, 0.0, 0.0, 0.0),
        "timpani": (47, -8, 0.0, 0.35, 0.0),
        "kick": ("kick", -6, 0.0, 0.0, 0.0),
        "perc": ("kit", -10, 0.15, 0.2, 0.0),
    }, reverb_sec=1.8)
    song = ["Gm", "Gm", "Eb", "Eb", "Cm", "Cm", "D7", "D7"]
    # Sucked down a semitone at a time.
    spiral = ["Gm", "Gm", "F#m", "F#m", "Fm", "Fm", "Em", "Em", "Ebm", "Ebm", "Dm", "Dm", "D7", "D7", "D7", "D7"]
    t.chords = (["Gm"] * 8 + song * 2 + spiral + ["Eb", "Eb", "F", "F", "Gm", "Gm", "Dm", "Dm"]
                + ["Eb", "Eb", "F", "F", "Bb", "Bb", "D7", "D7"] + song * 2 + ["Gm", "Gm", "F#m", "F#m", "Fm", "Fm", "D7", "D7"])
    half = 0.5
    tune = ("G4/1 Bb4/1 D5/2 C5/1 Bb4/1 | G4/6 | Bb4/1 Eb5/1 G5/2 F5/1 Eb5/1 | Bb4/6 | "
            "C5/1 Eb5/1 G5/2 F5/1 Eb5/1 | C5/6 | A4/2 C5/2 F#5/2 | D5/6 | "
            "G4/1 Bb4/1 D5/2 C5/1 Bb4/1 | D5/2 G5/4 | G5/2 F5/2 Eb5/2 | Bb4/6 | "
            "Eb5/2 D5/2 C5/2 | G4/6 | F#4/2 A4/2 C5/2 | D5/6")
    t.tune("trombone horn", 4, "G3/1 Bb3/1 D4/2 C4/1 Bb3/1 | G3/6", 0.8, unit=half)
    t.tune("violins", 8, tune, 0.78, unit=half)
    t.tune("horn", 8, tune, 0.6, shift=-12, unit=half)
    for i, name in enumerate(("G3 Bb3 D4 C4", "F#3 A3 C#4 B3", "F3 Ab3 C4 Bb3", "E3 G3 B3 A3", "Eb3 Gb3 Bb3 Ab3", "D3 F3 A3 G3")):
        one, three, five, four = name.split()
        t.tune("trombone", 24 + 2 * i, f"{one}/1 {three}/1 {five}/2 {four}/1 {three}/1 | {one}/6", 0.85, unit=half)
        if i < 3:
            t.tune("trombone", 72 + 2 * i, f"{one}/1 {three}/1 {five}/2 {four}/1 {three}/1 | {one}/6", 0.8, unit=half)
    t.tune("trombone horn", 36, "D4/2 F#4/2 A4/2 | C5/6 | A4/2 F#4/2 D4/2 | A3/6", 0.8, unit=half)
    t.tune("trombone", 78, "F#3/2 A3/2 C4/2 | D4/5 r/1", 0.8, unit=half)
    # The eye: for a moment the beach is back.
    t.tune("steel", 40, "G4/1 Bb4/1 Eb5/4 | D5/2 Bb4/4 | A4/1 C5/1 F5/4 | Eb5/2 C5/4 | "
                        "Bb4/1 D5/1 G5/3 F5/1 | D5/6 | A4/2 F4/2 A4/2 | D5/6 | "
                        "G4/1 Bb4/1 Eb5/4 | D5/2 Bb4/4 | A4/1 C5/1 F5/4 | G5/2 F5/4 | "
                        "D5/1 F5/1 Bb5/3 A5/1 | F5/6 | F#5/2 A5/2 C6/2 | A5/6", 0.7, unit=half)
    t.tune("lead", 56, tune, 0.88, unit=half)
    t.tune("violins", 56, tune, 0.68, shift=12, unit=half)
    t.tune("horn", 56, tune, 0.65, shift=-12, unit=half)

    for bar in range(0, 80, 2):
        t.note("wind", bar * 3, 5.8, (74, 79, 83, 78)[bar // 2 % 4], 0.35 if 40 <= bar < 54 else 0.85)
    for bars in (range(0, 40), range(56, 80)):  # two circles, one a step behind the other
        t.arp("whirl", bars, 55, "012345432123", 0.25, 0.55, 0.8)
        t.arp("whirl2", bars, 55, "543212345432", 0.25, 0.5, 0.8)
    t.arp("whirl", range(40, 56), 55, "0.1.2.", 0.5, 0.4, 1)
    t.pads("glass", range(40, 56), 58, 0.6)
    t.pads("choir", range(24, 80), 55, 0.55)
    waltz = [(0, 0.9, 0), (1, 0.4, 12), (2, 0.4, 7)]
    t.bassline("bass", range(0, 40), 31, waltz, 0.75)
    t.bassline("bass", range(40, 56), 31, [(0, 2.6, 0)], 0.5)
    t.bassline("bass", range(56, 80), 31, waltz, 0.8)
    for bars in (range(0, 40), range(56, 80)):
        t.drum("kick", bars, KICK, "x.....", half, 0.8)
        t.drum("perc", bars, TOM_LOW, "x..x.x", half, 0.55)
        t.drum("perc", bars, HAT, "..x.x.", half, 0.55)
    t.drum("perc", range(40, 56), SHAKER, "xoxoxo", half, 0.5)
    for bar in (0, 8, 16, 24, 28, 32, 36, 56, 64, 72):
        t.note("perc", bar * 3, 2, CRASH, 0.7)
        t.note("timpani", bar * 3, 1.5, Chord(t.chords[bar]).bass(38), 0.8)
    for bar in (7, 23, 55, 79):
        t.roll("timpani", bar, 3, 50, 0.2, 0.85)
    return t


def aliens():
    """Bermuda, day 2: a sunbath, and then flying saucers. Steel drums, until a theremin beams them up."""
    t = Track(112, 44, 4, {
        "steel": (114, 0, 0.15, 0.3, 0.15),
        "marimba": (12, -8, -0.35, 0.25, 0.1),
        "theremin": ("theremin", -4, 0.1, 0.5, 0.25),
        "vibes": (11, -10, 0.4, 0.45, 0.35),
        "lead": ("lead", -2, -0.05, 0.2, 0.2),
        "sonar": ("sonar", -12, -0.3, 0.6, 0.6),
        "pads": (48, -11, 0.0, 0.45, 0.0),
        "gun": ("siren", -7, 0.35, 0.35, 0.25),
        "strings": (48, -7, -0.2, 0.35, 0.0),
        "snare": ("snare", -5, 0.0, 0.2, 0.0),
        "choir": (52, -9, 0.0, 0.5, 0.0),
        "trombone": (57, -3, 0.3, 0.3, 0.0),
        "bass": ("bass", -6, 0.0, 0.0, 0.0),
        "kick": ("kick", -6, 0.0, 0.0, 0.0),
        "perc": ("kit", -8, 0.2, 0.15, 0.0),
        "shaker": ("kit", -13, -0.25, 0.1, 0.0),
    }, reverb_sec=1.8)
    beach = ["Gm", "Eb", "Cm", "D7"]
    triangle = ["Gm", "Gm", "Ebm", "Ebm", "Bm", "Bm", "D7", "D7"]
    t.chords = ["Gm3"] * 4 + beach * 2 + triangle * 2 + beach * 4
    # Something is out there: the motif with its fifth bent flat.
    t.tune("theremin", 0, "G4/1 Bb4/1 Db5/3 C5/1 Bb4/2 | G4/1 F4/1 G4/5 r/1", 0.7)
    for bar in (0, 2, 12, 14, 16, 18):
        t.note("sonar", bar * 4 + 2, 0.5, 86 if bar < 16 else 83, 0.7)
    sway = ("G4/.75 Bb4/.75 D5/1 C5/.5 Bb4/.5 G4/.5 | Bb4/.75 D5/.75 G5/1 F5/.5 D5/.5 Bb4/.5 | "
            "C5/.75 Eb5/.75 G5/1 F5/.5 Eb5/.5 C5/.5 | D5/.75 C5/.75 A4/1 F#4/.5 A4/1 | "
            "G4/.75 Bb4/.75 D5/1 C5/.5 Bb4/.5 G4/.5 | Bb4/.75 D5/.75 G5/1 F5/.5 D5/.5 Bb4/.5 | "
            "Eb5/.75 D5/.75 C5/1 Bb4/.5 A4/.5 G4/.5 | A4/.75 F#4/.75 D5/2.5")
    t.tune("steel", 4, sway, 0.75)
    # They circle: G minor, E flat minor, B minor, three keys a major third apart, a triangle.
    beam = ("G4/1 Bb4/1 D5/1.5 Db5/.5 Bb4/1 G4/3 | Eb5/1 Gb5/1 Bb5/1.5 A5/.5 Gb5/1 Eb5/3 | "
            "B4/1 D5/1 F#5/1.5 F5/.5 D5/1 B4/3 | A4/1 C5/1 F#5/1.5 Eb5/.5 D5/4")
    t.tune("theremin", 12, beam, 0.75)
    t.arp("vibes", range(12, 20), 67, "..0123..", 0.5, 0.5, 2)
    # And attack: the same circle, with the guns firing.
    t.tune("theremin", 20, beam, 0.8)
    t.tune("trombone", 20, beam, 0.85, shift=-12)
    t.arp("strings", range(20, 28), 62, "0121012101210121", 0.25, 0.55, 0.7)
    for bar in range(20, 28):
        fifth = 72 + Chord(t.chords[bar]).pcs[2]
        for i, up in enumerate((12, 8, 4, 0)):
            t.note("gun", bar * 4 + 2 + i / 4, 0.2, fifth + up - 12, 0.7)
    # Fighting back: the beach tune, on the menu's lead, with the saucers still overhead.
    t.tune("lead", 28, sway, 0.85)
    t.tune("steel", 28, sway, 0.75)
    t.tune("theremin", 28, "D5/4 | Bb4/4 | C5/2 Eb5/2 | C5/2 A4/2 | D5/4 | G5/4 | Eb5/2 C5/2 | D5/4", 0.5, shift=12)
    t.tune("steel", 36, sway, 0.78)
    t.arp("trombone", range(28, 36), 46, "...2..2.", 0.5, 0.4, 0.5)

    t.arp("marimba", range(2, 12), 55, "0.21.21.", 0.5, 0.5)
    t.arp("marimba", range(28, 44), 55, "0.21.21.", 0.5, 0.5)
    t.pads("pads", range(0, 44), 55, 0.5)
    t.pads("choir", range(12, 28), 55, 0.6)
    tresillo = [(0, 1.2, 0), (1.5, 1.2, 0), (3, 0.8, 7)]
    t.bassline("bass", range(0, 4), 31, [(0, 3, 0)], 0.5)
    t.bassline("bass", range(4, 12), 31, tresillo, 0.75)
    t.bassline("bass", range(12, 20), 31, [(0, 1.2, 0), (1.5, 1.8, 0)], 0.65)
    t.bassline("bass", range(20, 28), 31, [(i * 0.5, 0.4, 12 if i in (3, 6) else 0) for i in range(8)], 0.78)
    t.bassline("bass", range(28, 44), 31, tresillo, 0.8)
    for groove in (range(4, 12), range(28, 44)):
        t.drum("kick", groove, KICK, "x..xx..x", 0.5, 0.7)
        t.drum("perc", groove, CONGA_MUTE, "..x...x...x.....", 0.25, 0.55)
        t.drum("perc", groove, CONGA_HI, "......x.....x...", 0.25, 0.65)
        t.drum("perc", groove, CONGA_LO, "..............xx", 0.25, 0.65)
        t.drum("perc", groove, CLAVES, "x..x..x.", 0.5, 0.35)
    t.drum("shaker", range(2, 44), SHAKER, "xoXoxoXoxoXoxoXo", 0.25, 0.5)
    t.drum("perc", range(12, 20), BONGO_LO, "x..x..x.", 0.5, 0.5)
    t.drum("perc", range(12, 20), BONGO_HI, ".....x.x", 0.5, 0.4)
    t.drum("kick", range(12, 20), KICK, "x..x....", 0.5, 0.55)
    t.drum("kick", range(20, 28), KICK, "x.x.x.x.", 0.5, 0.78)
    t.drum("snare", range(20, 28), SNARE, "..X...X.", 0.5, 0.6)
    for bar in (20, 24, 28, 36):
        t.note("perc", bar * 4, 2, CRASH, 0.5)
    for bar in (11, 27, 35, 43):
        t.roll("perc", bar, 1, CONGA_HI, 0.35, 0.75)
    t.roll("snare", 19, 2, SNARE, 0.2, 0.8)
    return t


def monsters():
    """Bermuda, day 3: fire-breathing Bodzillas. An old monster film: footsteps, low brass, and a surf guitar."""
    t = Track(120, 44, 4, {
        "steps": ("kick", -3, 0.0, 0.35, 0.0),
        "taiko": (116, -7, 0.0, 0.4, 0.0),
        "trombone": (57, 1, 0.2, 0.3, 0.0),
        "tuba": (58, -2, -0.2, 0.25, 0.0),
        "low": (43, -8, 0.1, 0.25, 0.0),
        "trumpet": (56, -3, -0.1, 0.35, 0.0),
        "guitar": (27, 1, -0.1, 0.45, 0.2),
        "lead": ("lead", -1, 0.05, 0.2, 0.2),
        "strings": (48, -2, -0.15, 0.4, 0.0),
        "steel": (114, -4, 0.3, 0.35, 0.15),
        "tremolo": (44, -8, 0.2, 0.35, 0.0),
        "bass": ("bass", -6, 0.0, 0.0, 0.0),
        "kick": ("kick", -6, 0.0, 0.0, 0.0),
        "snare": ("snare", -4, 0.0, 0.25, 0.0),
        "perc": ("kit", -11, 0.15, 0.2, 0.0),
    }, reverb_sec=1.7)
    monster = ["Cm", "Cm", "Db", "Db", "Cm", "Cm", "Ab", "G"]
    surf = ["Cm", "Cm", "Fm", "Fm", "Ab", "G7", "Cm", "Cm"]
    t.chords = ["Cm"] * 4 + monster + surf + monster + ["Ab", "Bb", "Cm", "Eb", "Fm", "Db", "G7", "G7"] + surf
    stomp = ("C3/1 Eb3/1 G3/1.5 F3/.5 | Eb3/1 C3/1 Bb2/1 C3/1 | Db3/1 F3/1 Ab3/1.5 G3/.5 | F3/1 Db3/1 C3/1 Db3/1 | "
             "C3/1 Eb3/1 G3/1.5 F3/.5 | Eb3/1 G3/1 C4/2 | Ab3/1 C4/1 Eb4/1.5 C4/.5 | B3/2 G3/2")
    ride = ("C4/.5 Eb4/.5 G4/.75 F4/.25 Eb4/.5 C4/.5 Bb3/.5 C4/.5 | Eb4/.5 G4/.5 C5/.75 Bb4/.25 G4/2 | "
            "F4/.5 Ab4/.5 C5/.75 Bb4/.25 Ab4/.5 F4/.5 Eb4/.5 F4/.5 | Ab4/.5 C5/.5 F5/.75 Eb5/.25 C5/2 | "
            "Eb5/1 C5/.5 Ab4/.5 Eb5/1 C5/1 | D5/.5 B4/.5 G4/.5 B4/.5 D5/2 | "
            "G5/1 Eb5/.5 D5/.5 C5/2 | C4/.5 Eb4/.5 G4/1 C5/2")
    crews = ("Eb5/1 C5/1 Ab4/1 C5/1 | D5/1.5 Eb5/.5 F5/2 | Eb5/1 D5/1 C5/1 G4/1 | Bb4/4 | "
             "Ab4/1 C5/1 F5/1.5 Eb5/.5 | Db5/1 Ab4/3 | B4/1 D5/1 G5/2 | F5/1 D5/1 B4/2")
    t.tune("tuba", 0, "C2/3 r/1 | C2/2 B1/1 C2/1 | C2/3 r/1 | Eb2/1 D2/1 Db2/1 B1/1", 0.85)
    t.tune("trombone", 4, stomp, 0.88)
    t.tune("tuba", 4, stomp, 0.8, shift=-12)
    t.tune("guitar", 12, ride, 0.85)
    t.tune("trombone tuba", 20, stomp, 0.88)
    t.tune("trumpet", 20, stomp, 0.75, shift=12)
    t.tune("strings", 28, crews, 0.75)
    t.tune("steel", 28, crews, 0.65)
    t.tune("guitar", 36, ride, 0.8)
    t.tune("lead", 36, ride, 0.85, shift=12)
    t.tune("trumpet", 42, "r/2 G4/.5 G4/.5 C5/1 | r/2 G4/.5 G4/.5 C5/1", 0.7)

    for bars in (range(0, 12), range(20, 28)):  # something heavy is walking
        t.drum("steps", bars, KICK, "X...x...", 0.5, 0.8)
        t.drum("taiko", bars, 41, "X...x...", 0.5, 0.75)
    t.drum("taiko", range(20, 28), 48, "..xx..x.", 0.5, 0.5)
    t.drum("taiko", range(28, 44), 45, "x.......", 0.5, 0.55)
    t.bassline("low", range(0, 44), 28, [(0, 3.8, 0)], 0.6)
    t.pads("tremolo", range(2, 12), 60, 0.5)
    t.pads("tremolo", range(20, 28), 60, 0.65)
    t.pads("strings", range(36, 44), 55, 0.45)
    twang = [(0, 0.45, 0), (0.5, 0.4, 0), (1, 0.45, 7), (1.5, 0.4, 0), (2, 0.45, 0), (2.5, 0.4, 0), (3, 0.45, 7), (3.5, 0.4, 12)]
    for bars in (range(12, 20), range(36, 44)):
        t.bassline("bass", bars, 36, twang, 0.75)
        t.drum("kick", bars, KICK, "x..xx...", 0.5, 0.78)
        t.drum("snare", bars, SNARE, "..x..xx.", 0.5, 0.65)
        t.drum("perc", bars, RIDE, "x.xxx.xx", 0.5, 0.5)
    t.bassline("bass", range(4, 12), 36, [(0, 0.9, 0), (2, 0.9, 0)], 0.65)
    t.bassline("bass", range(20, 28), 36, [(i * 0.5, 0.4, 0) for i in range(8)], 0.72)
    t.bassline("bass", range(28, 36), 36, [(0, 1.4, 0), (1.5, 0.4, 0), (2, 1.4, 7)], 0.65)
    t.drum("snare", range(20, 28), SNARE, "..X...X.", 0.5, 0.6)
    t.drum("kick", range(28, 36), KICK, "x..xx...", 0.5, 0.65)
    t.drum("perc", range(28, 36), HAT, "x.x.x.x.", 0.5, 0.5)
    for bar in (0, 4, 8, 12, 20, 24, 28, 36):
        t.note("perc", bar * 4, 3, CRASH, 0.75)
    for bar in (11, 35):
        t.roll("snare", bar, 2, SNARE, 0.25, 0.85)
    return t


def sunken_treasure():
    """Bermuda, day 4: diving for treasure among the lost planes of Flight 19. A lazy swing under water, and a
    slow, ghostly middle for the wrecks."""
    t = Track(92, 36, 4, {
        "vibes": (11, 0, 0.2, 0.45, 0.25),
        "steel": (114, 0, -0.15, 0.4, 0.2),
        "clarinet": (71, -3, 0.25, 0.4, 0.05),
        "lead": ("lead", -2, 0.05, 0.3, 0.25),
        "harp": (46, -6, -0.3, 0.5, 0.2),
        "glock": (9, -10, 0.45, 0.5, 0.3),
        "sonar": ("sonar", -7, -0.35, 0.7, 0.5),
        "horn": (60, -1, -0.1, 0.55, 0.1),
        "choir": (52, -5, 0.0, 0.6, 0.0),
        "glass": ("glass", -10, 0.0, 0.5, 0.2),
        "pads": (48, -12, 0.0, 0.5, 0.0),
        "acoustic": (32, -4, 0.0, 0.1, 0.0),
        "kick": ("kick", -8, 0.0, 0.0, 0.0),
        "perc": ("kit", -10, 0.15, 0.25, 0.05),
    }, reverb_sec=2.4, swing=0.62)
    song = ["Am7", "D", "Am7", "D", "F", "G", "Em7", "E"]
    t.chords = ["Am7", "D", "Am7", "E"] + song * 2 + ["F", "Fm", "C", "C", "Dm", "Dm", "E", "E"] + song
    tune = ("A4/.5 C5/.5 E5/.75 D5/.25 C5/1 A4/1 | F#4/.5 A4/.5 D5/3 | "
            "A4/.5 C5/.5 E5/.75 D5/.25 C5/.5 E5/.5 G5/1 | F#5/1.5 D5/.5 A4/2 | "
            "A4/.5 C5/.5 F5/1.5 E5/.5 C5/1 | B4/.5 D5/.5 G5/1.5 F5/.5 D5/1 | E5/1 D5/.5 B4/.5 G4/2 | G#4/1 B4/1 E5/2")
    lost = ("C5/2 A4/1 F4/1 | Ab4/1 C5/3 | E5/2 D5/1 C5/1 | G4/4 | "
            "A4/1 D5/1 F5/1.5 E5/.5 | D5/1 A4/3 | G#4/1 B4/1 E5/2 | D5/1 B4/1 G#4/2")
    t.tune("clarinet", 0, "r/2 A3/.5 C4/.5 E4/1 | r/4 | r/2 A3/.5 C4/.5 E4/.75 D4/.25 | B3/3 r/1", 0.65)
    t.tune("vibes", 4, tune, 0.75)
    t.tune("steel", 12, tune, 0.75)
    t.tune("clarinet", 12, tune, 0.6, shift=-12)
    t.tune("horn", 20, lost, 0.7, shift=-12)
    t.tune("vibes", 20, "r/2 F5/.5 C6/1.5 | r/4 | r/2 G5/.5 C6/1.5 | r/4 | r/2 A5/.5 D6/1.5 | r/4 | r/2 G#5/.5 B5/1.5 | r/4", 0.5)
    t.tune("lead", 28, tune, 0.8)
    t.tune("vibes steel", 28, tune, 0.6)
    # A coin winks here and there.
    for bar in (5, 7, 9, 13, 15, 17, 29, 31, 33):
        ladder = Chord(t.chords[bar]).ladder(84, 4)
        for i in range(4):
            t.note("glock", bar * 4 + 3 + i / 4, 0.25, ladder[i], 0.45 + 0.08 * i)

    t.arp("harp", range(0, 20), 45, "01234565", 0.5, 0.5, 1.5)
    t.arp("harp", range(20, 28), 41, "0.2.4.5.", 0.5, 0.45, 2)
    t.arp("harp", range(28, 36), 45, "01234565", 0.5, 0.5, 1.5)
    for bar in list(range(0, 4, 2)) + list(range(20, 28, 2)):
        t.note("sonar", bar * 4, 0.5, 60 + Chord(t.chords[bar]).pcs[2] + 12, 0.7)
    t.pads("glass", range(0, 36), 57, 0.55)
    t.pads("choir", range(20, 28), 57, 0.65)
    t.pads("pads", range(4, 20), 57, 0.5)
    t.pads("pads", range(28, 36), 57, 0.5)
    walk = [(0, 0.9, 0), (1, 0.9, 7), (2, 0.9, 12), (3, 0.9, 7)]
    t.bassline("acoustic", range(0, 4), 33, [(0, 2.8, 0)], 0.65)
    t.bassline("acoustic", range(4, 20), 33, walk, 0.7)
    t.bassline("acoustic", range(20, 28), 33, [(0, 3.6, 0)], 0.65)
    t.bassline("acoustic", range(28, 36), 33, walk, 0.75)
    for bars in (range(4, 20), range(28, 36)):
        t.drum("perc", bars, RIDE, "x.xxx.xx", 0.5, 0.45)
        t.drum("perc", bars, STICK, "..x...x.", 0.5, 0.5)
        t.drum("kick", bars, KICK, "x...x...", 0.5, 0.55)
    t.drum("perc", range(12, 20), SHAKER, "xoxoxoxo", 0.5, 0.5)
    t.drum("perc", range(28, 36), CONGA_HI, "...x..xx", 0.5, 0.5)
    t.drum("kick", range(20, 28), KICK, "x.......", 0.5, 0.5)
    for bar in (20, 28):
        t.note("perc", bar * 4, 4, CRASH, 0.4)
    return t


TRACKS = {
    "helipads": helipads,
    "cable-guy": cable_guy,
    "palm-fires": palm_fires,
    "oil-rig": oil_rig,
    "storm-force": storm_force,
    "meltdown": meltdown,
    "ice-station": ice_station,
    "sub-zero": sub_zero,
    "volcano": volcano,
    "tornado": tornado,
    "aliens": aliens,
    "monsters": monsters,
    "sunken-treasure": sunken_treasure,
}
