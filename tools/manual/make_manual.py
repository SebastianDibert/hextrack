#!/usr/bin/env python3
"""Builds the Hextrak user manual PDF.

Usage: python3 tools/manual/make_manual.py <manual_data.json> <screenshot dir> <out.pdf>
manual_data.json comes from ManualDataTest (./gradlew :core:test), screenshots from HostTest/BounceTest/ImportTest.
"""
import json
import os
import sys

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, CondPageBreak, Frame, Image, KeepTogether, NextPageTemplate,
                                PageBreak, PageTemplate, Paragraph, Spacer, Table, TableStyle)
from reportlab.platypus.tableofcontents import TableOfContents

DATA, SHOTS, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
D = json.load(open(DATA))
VERSION = "1.2"

FONT_DIR = "/usr/share/fonts/truetype/dejavu"
pdfmetrics.registerFont(TTFont("Sans", f"{FONT_DIR}/DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("Sans-Bold", f"{FONT_DIR}/DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("Sans-Oblique", f"{FONT_DIR}/DejaVuSans.ttf"))  # no oblique installed
pdfmetrics.registerFont(TTFont("Mono", f"{FONT_DIR}/DejaVuSansMono.ttf"))
pdfmetrics.registerFont(TTFont("Mono-Bold", f"{FONT_DIR}/DejaVuSansMono-Bold.ttf"))
from reportlab.pdfbase.pdfmetrics import registerFontFamily
registerFontFamily("Sans", normal="Sans", bold="Sans-Bold", italic="Sans-Oblique", boldItalic="Sans-Bold")
registerFontFamily("Mono", normal="Mono", bold="Mono-Bold", italic="Mono", boldItalic="Mono-Bold")

INK = colors.HexColor("#1b1f2a")
ACCENT = colors.HexColor("#0f9a7e")
PINK = colors.HexColor("#d63a6c")
MUTED = colors.HexColor("#5a6172")
RULE = colors.HexColor("#d7dbe3")
HEAD_BG = colors.HexColor("#e9f6f2")
TIP_BG = colors.HexColor("#f3f6fa")
DARK = colors.HexColor("#0b0d14")

ss = {}
ss["body"] = ParagraphStyle("body", fontName="Sans", fontSize=9.6, leading=13.6, textColor=INK, spaceAfter=6)
ss["small"] = ParagraphStyle("small", parent=ss["body"], fontSize=8.4, leading=11.2, spaceAfter=0)
ss["cell"] = ParagraphStyle("cell", parent=ss["body"], fontSize=8.4, leading=10.8, spaceAfter=0)
ss["cellb"] = ParagraphStyle("cellb", parent=ss["cell"], fontName="Sans-Bold")
ss["cellmono"] = ParagraphStyle("cellmono", parent=ss["cell"], fontName="Mono", fontSize=8.2)
ss["h1"] = ParagraphStyle("h1", fontName="Sans-Bold", fontSize=20, leading=25, textColor=INK, spaceBefore=4, spaceAfter=10)
ss["h2"] = ParagraphStyle("h2", fontName="Sans-Bold", fontSize=13, leading=17, textColor=ACCENT, spaceBefore=12, spaceAfter=5)
ss["h3"] = ParagraphStyle("h3", fontName="Sans-Bold", fontSize=10.5, leading=14, textColor=INK, spaceBefore=8, spaceAfter=3)
ss["caption"] = ParagraphStyle("caption", parent=ss["small"], textColor=MUTED, alignment=TA_CENTER, spaceBefore=3, spaceAfter=10)
ss["bullet"] = ParagraphStyle("bullet", parent=ss["body"], leftIndent=14, bulletIndent=3, spaceAfter=3)
ss["step"] = ParagraphStyle("step", parent=ss["body"], leftIndent=18, bulletIndent=0, spaceAfter=4)
ss["toc1"] = ParagraphStyle("toc1", fontName="Sans-Bold", fontSize=10.5, leading=17, textColor=INK)
ss["toc2"] = ParagraphStyle("toc2", fontName="Sans", fontSize=9.2, leading=13, leftIndent=16, textColor=MUTED)


class Doc(BaseDocTemplate):
    def afterFlowable(self, f):
        if isinstance(f, Paragraph) and getattr(f, "_toc", None) is not None:
            level, text = f._toc
            key = "h%d-%d" % (level, id(f))
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(text, key, level=level, closed=level > 0)
            self.notify("TOCEntry", (level, text, self.page, key))


story = []
_sec = [0]


def H1(text):
    _sec[0] += 1
    t = f"{_sec[0]}. {text}"
    p = Paragraph(t, ss["h1"])
    p._toc = (0, t)
    story.append(CondPageBreak(9 * inch) if False else PageBreak())
    story.append(p)
    story.append(Rule())


def H2(text, toc=True):
    p = Paragraph(text, ss["h2"])
    if toc:
        p._toc = (1, text)
    story.append(CondPageBreak(1.3 * inch))
    story.append(p)


def H3(text):
    story.append(CondPageBreak(0.9 * inch))
    story.append(Paragraph(text, ss["h3"]))


def P(text):
    story.append(Paragraph(text, ss["body"]))


def bullets(items):
    for it in items:
        story.append(Paragraph(it, ss["bullet"], bulletText="•"))
    story.append(Spacer(1, 3))


def steps(items):
    for i, it in enumerate(items, 1):
        story.append(Paragraph(it, ss["step"], bulletText=f"{i}."))
    story.append(Spacer(1, 3))


def k(s):  # key / button label
    return f'<font name="Mono-Bold" color="#0f9a7e">{s}</font>'


def m(s):  # monospace value
    return f'<font name="Mono">{s}</font>'


class Rule(Table):
    def __init__(self):
        super().__init__([[""]], colWidths=[6.5 * inch], rowHeights=[2])
        self.setStyle(TableStyle([("LINEABOVE", (0, 0), (-1, -1), 1.2, ACCENT)]))


def table(rows, widths, header=True, mono_cols=(), zebra=True, fs=None):
    data = []
    for r_i, row in enumerate(rows):
        cells = []
        for c_i, c in enumerate(row):
            if isinstance(c, str):
                st = ss["cellb"] if (header and r_i == 0) else (ss["cellmono"] if c_i in mono_cols else ss["cell"])
                cells.append(Paragraph(c, st))
            else:
                cells.append(c)
        data.append(cells)
    t = Table(data, colWidths=[w * inch for w in widths], repeatRows=1 if header else 0, hAlign="LEFT")
    style = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, RULE),
    ]
    if header:
        style += [("BACKGROUND", (0, 0), (-1, 0), HEAD_BG), ("LINEBELOW", (0, 0), (-1, 0), 0.8, ACCENT)]
    if zebra:
        for i in range(1 if header else 0, len(data)):
            if i % 2 == 0:
                style.append(("BACKGROUND", (0, i), (-1, i), colors.HexColor("#fafbfc")))
    t.setStyle(TableStyle(style))
    story.append(t)
    story.append(Spacer(1, 8))


def tip(text, label="TIP"):
    color = ACCENT if label == "TIP" else PINK
    p = Paragraph(f'<font name="Sans-Bold" color="{color.hexval().replace("0x", "#")}">{label}</font>&nbsp;&nbsp;{text}', ss["body"])
    t = Table([[p]], colWidths=[6.5 * inch])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), TIP_BG), ("LINEBEFORE", (0, 0), (0, -1), 3, color),
                           ("LEFTPADDING", (0, 0), (-1, -1), 9), ("RIGHTPADDING", (0, 0), (-1, -1), 9),
                           ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    story.append(KeepTogether([t, Spacer(1, 8)]))


def shot(name, caption, width=5.2):
    path = os.path.join(SHOTS, f"screen_{name}.png")
    if not os.path.exists(path):
        return
    img = Image(path, width=width * inch, height=width * 0.75 * inch)
    frame = Table([[img]], colWidths=[width * inch + 4])
    frame.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 1, DARK), ("LEFTPADDING", (0, 0), (-1, -1), 1),
                               ("RIGHTPADDING", (0, 0), (-1, -1), 1), ("TOPPADDING", (0, 0), (-1, -1), 1),
                               ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))
    story.append(KeepTogether([frame, Paragraph(caption, ss["caption"])]))


def param_table(params, extra_help=None):
    rows = [["Parameter", "Range", "Default", "What it does"]]
    for p in params:
        h = p["help"] or (extra_help or {}).get(p["name"], "")
        rows.append([m(p["name"]), p["range"], m(p["def"]), h])
    table(rows, [0.95, 1.6, 0.65, 3.3])


def engine(name):
    return next(e for e in D["engines"] if e["name"] == name)


# =====================================================================================================
# COVER
# =====================================================================================================
def cover(canv, doc):
    W, Hh = letter
    canv.saveState()
    canv.setFillColor(DARK)
    canv.rect(0, 0, W, Hh, fill=1, stroke=0)
    canv.setFillColor(colors.HexColor("#3be8c4"))
    canv.setFont("Mono-Bold", 54)
    canv.drawString(0.9 * inch, Hh - 2.0 * inch, "HEXTRAK")
    canv.setFillColor(colors.white)
    canv.setFont("Sans", 20)
    canv.drawString(0.92 * inch, Hh - 2.55 * inch, "User Manual")
    canv.setFillColor(colors.HexColor("#c9cedb"))
    canv.setFont("Sans", 11.5)
    canv.drawString(0.92 * inch, Hh - 2.9 * inch, "Gamepad music tracker for Android, made for the Anbernic RG477M")
    canv.setFillColor(colors.HexColor("#ff5c8a"))
    canv.setFont("Mono", 11)
    canv.drawString(0.92 * inch, Hh - 3.2 * inch, f"Version {VERSION}")
    img = os.path.join(SHOTS, "screen_phrase.png")
    if os.path.exists(img):
        w = 6.7 * inch
        canv.drawImage(img, (W - w) / 2, 1.3 * inch, width=w, height=w * 0.75)
    canv.setFillColor(colors.HexColor("#545b6e"))
    canv.setFont("Sans", 8.5)
    canv.drawString(0.92 * inch, 0.7 * inch, "Song · Chain · Phrase sequencing · 8 synth engines · per-track channel strips · sidechain · sampling and chopping")
    canv.restoreState()


def page(canv, doc):
    W, Hh = letter
    canv.saveState()
    canv.setFont("Sans", 7.8)
    canv.setFillColor(MUTED)
    canv.drawString(inch, 0.55 * inch, f"Hextrak {VERSION} User Manual")
    canv.drawRightString(W - inch, 0.55 * inch, str(doc.page))
    canv.setStrokeColor(RULE)
    canv.setLineWidth(0.5)
    canv.line(inch, 0.7 * inch, W - inch, 0.7 * inch)
    canv.restoreState()


# =====================================================================================================
# CONTENT
# =====================================================================================================
story.append(NextPageTemplate("body"))
story.append(PageBreak())
story.append(Paragraph("Contents", ss["h1"]))
story.append(Rule())
toc = TableOfContents()
toc.levelStyles = [ss["toc1"], ss["toc2"]]
toc.dotsMinLevel = 0
story.append(toc)

# ----------------------------------------------------------------------------------------- 1
H1("Introduction")
P("Hextrak is a music tracker for Android, built to be played entirely with a handheld's gamepad. It follows the "
  "tradition of LSDJ, LittleGPTracker, the M8 and the Polyend Tracker: you write music as columns of notes and "
  "hexadecimal values, chain short patterns together, and arrange those chains into a song. All sound comes from "
  "built-in synthesizers and samples, through a full mixer, without any extra hardware.")
P("The interface is a 40 × 30 character grid, the same 4:3 shape as the RG477M's 1280 × 960 screen, where every "
  "character cell is exactly 32 × 32 pixels. On other devices the grid is scaled to the largest whole-pixel size "
  "that fits and centred.")
H2("Feature overview")
bullets([
    "<b>Sequencer:</b> 8 tracks, 256 song rows, 255 chains, 255 phrases of 16 steps, 128 instruments. Each phrase "
    "step has a note, instrument, velocity and three effect columns (21 effect commands).",
    "<b>Synth engines:</b> FM4 (4-operator FM), ACID (303-style bass), DRUM (11 percussion models), VA (virtual "
    "analog with unison), WAVE (wavetable), PLUCK (plucked string), CHIP (game-console voice) and SAMPLE (sampler "
    "with slicing). 46 factory presets.",
    "<b>Mixer:</b> every track has an insert effect, 3-band EQ, compressor, sidechain ducker, stereo width, "
    "volume/pan, limiter and two sends. Master bus with tempo-synced delay, reverb, EQ, glue compressor and limiter.",
    "<b>Sidechain:</b> an 8 × 8 matrix lets any track duck, or key the compressor of, any other tracks.",
    "<b>Sampling:</b> bounce a track to audio in place to save CPU, import WAV/MP3/FLAC/OGG files, slice samples by "
    "hand or automatically, and turn slices into phrases for breakbeat chopping.",
    "<b>Output:</b> render the whole song to a WAV file in the device's Music folder.",
])
H2("How to read this manual")
P("Chapters 2 to 4 get you going and explain the ideas behind a tracker. Chapter 5 walks through every screen. "
  "Chapters 6 to 10 are reference material for effect commands, synth engines, the mixer, sidechaining and sampling. "
  "Chapter 11 has step-by-step tutorials, and the last chapters cover files, troubleshooting and a one-page quick "
  f"reference. Buttons are written like {k('A')} or {k('SELECT')}, and a plus sign means hold the first button and "
  f"press the second: {k('A + UP')} means hold A, then press up.")
P("Numbers shown in the app are usually hexadecimal (base 16): " + m("00") + " to " + m("FF") + " is 0 to 255, "
  "and " + m("80") + " (128) is the middle. Signed values such as transposition are shown in decimal with a sign, "
  "for example " + m("+03") + ".")

# ----------------------------------------------------------------------------------------- 2
H1("Getting started")
H2("Installing")
P("Hextrak is a single APK file. Copy it to the device and open it with a file manager, or install it from a "
  "computer with:")
story.append(Paragraph(m("adb install -r Hextrak-1.2.apk"), ss["body"]))
P("Installing a newer version over an older one keeps your projects and samples. The app needs no permissions to "
  "run. It asks for access to your audio files only when you first use the sample import browser.")
H2("First launch")
P("The first time Hextrak starts it loads a demo song: a 124 BPM track with kick, clap, hats, an acid bassline, a "
  "pad, a plucked arpeggio and an FM bell melody, with the kick ducking the bass and pads. Press " + k("START") +
  " to hear it and press it again to stop.")
P("Whenever the app is paused or closed, your current song is saved automatically as " + m("AUTOSAVE") +
  " and reloaded the next time you start, so you always return to where you left off.")
H2("The screen layout")
shot("song", "The SONG screen. Every screen shares the same frame.")
table([
    ["Area", "Rows", "What it shows"],
    ["Header", "row 0", "App name, current screen, PLAY/STOP state, tempo, and a beat indicator while playing."],
    ["Sub-header", "row 1", "Which chain/phrase/instrument/track you are editing and other context."],
    ["Content", "rows 2–24", "The screen itself: a grid of cells or a list of parameters."],
    ["Side panel", "columns 32–39", "On the sequencer and parameter screens: the note each track is playing with a level "
     "meter (orange underline = gain reduction from compressor or sidechain), an oscilloscope, master meters, "
     "a map of the screens with the current one highlighted, and CPU load."],
    ["Info lines", "rows 26–27", "An explanation of the cell or parameter under the cursor."],
    ["Status line", "row 28", "Messages in yellow, such as SAVED, or a request to press a button again to confirm."],
    ["Hint bar", "row 29", "The most useful buttons on this screen."],
], [1.0, 1.0, 4.5])
H2("A five-minute tour")
steps([
    f"With the demo loaded, press {k('START')} to play the song, then {k('START')} again to stop.",
    f"Hold {k('SELECT')} and press {k('RIGHT')}: you move from SONG to CHAIN, the list of phrases the song cell under "
    "the cursor plays. Press it again to reach PHRASE, where the actual notes live.",
    f"On the PHRASE screen move to a note with the D-pad. Hold {k('A')} and press {k('UP')} or {k('DOWN')}: the note "
    f"jumps by an octave and you hear it. {k('A + LEFT/RIGHT')} changes it by a semitone.",
    f"Press {k('START')} on the PHRASE screen: only this phrase loops, on its own track. Edit while it plays.",
    f"{k('SELECT + RIGHT')} again opens the INSTRUMENT the note uses. {k('A + LEFT/RIGHT')} on CUTOFF changes the sound. "
    f"Hold {k('Y')} to preview the instrument.",
    f"{k('SELECT + DOWN')} from any of these screens takes you to the mixer row (MIXER, EFFECTS, SIDECHAIN); "
    f"{k('SELECT + UP')} takes you to PROJECT, where you save.",
    f"{k('SELECT + Y')} opens the built-in help screen at any time.",
])

# ----------------------------------------------------------------------------------------- 3
H1("Controls")
H2("Gamepad reference")
table([
    ["Button", "Action"],
    [k("D-PAD") + " / left stick", "Move the cursor. Holding a direction repeats, getting faster."],
    [k("A"), "Insert a value into an empty cell (the last value you used), or run the action under the cursor."],
    [k("A + D-PAD"), "Edit the value under the cursor. LEFT/RIGHT make small steps, UP/DOWN big steps."],
    [k("A, A") + " (double tap)", "On an empty chain/phrase/instrument cell: create a new, unused one."],
    [k("B + A"), "Delete the cell (reset a parameter to its default). On an empty note cell it inserts a note OFF. "
     "Holding A and then pressing B does the same."],
    [k("X + A"), "Clone: copy the chain, phrase or instrument under the cursor to a new number and use that instead."],
    [k("B + D-PAD"), "Browse: change which chain, phrase or instrument the screen shows (UP/DOWN ±1, LEFT/RIGHT ±16). "
     "On SONG, B+UP/DOWN jumps 16 rows."],
    [k("SELECT + D-PAD"), "Change screen (see the map below)."],
    [k("SELECT + B"), "Start a selection. Move to grow it, then A copies or B cuts. SELECT cancels."],
    [k("SELECT + A"), "Paste the clipboard at the cursor (on the same kind of screen it was copied from)."],
    [k("START"), "Play / stop. On CHAIN or PHRASE it loops that chain or phrase on the current track; elsewhere it "
     "plays the song from the song cursor row."],
    [k("SELECT + START"), "Play the song from the song cursor row, from any screen."],
    [k("Y") + " (hold)", "Preview: plays the note, instrument, slice or file under the cursor until you let go."],
    [k("L1") + " / " + k("R1"), "Previous / next track."],
    [k("L2") + " / " + k("R2"), "Page up / down (16 song rows, 4 phrase steps). In the sample editor: zoom out / in."],
    ["Right stick", "Edit the value under the cursor without holding A: up/down for big steps, left/right for small."],
    [k("SELECT + Y"), "Open or close the help screen."],
    [k("BACK"), "Close an overlay (help, file browser, sample editor). On other screens press twice to save and quit."],
], [1.75, 4.75])
H2("Editing values")
P("Every editable cell knows its own step sizes. Small steps use A + LEFT/RIGHT, big steps A + UP/DOWN:")
table([
    ["Cell type", "Small step", "Big step", "Notes"],
    ["Note", "1 semitone", "1 octave (12)", "C-0 to B-9. A note OFF ends the previous note."],
    ["Chain, phrase, instrument number", "1", "16 (" + m("10") + " hex)", "Double tap A on an empty cell for a new one."],
    ["Velocity, effect value, hex parameter", "1", "16", m("00") + "–" + m("FF")],
    ["Chain transpose", "1", "12", "−96 to +96 semitones."],
    ["Effect command", "next/previous", "4 commands", "Cycles through the command list."],
    ["Signed / decimal parameter", "1", "10 (or 4 for small ranges)", "Shown with a sign, e.g. " + m("-12")],
    ["List parameter (waveform, mode…)", "next/previous", "next/previous", "Shown as a word, e.g. " + m("SAW")],
], [1.9, 0.9, 1.3, 2.4])
P("When you insert or edit a value, it becomes the value A inserts next time, so you can quickly drop the same "
  "note, instrument or command into many cells. Tapping A on a filled cell also makes its value the one A inserts.")
H2("Moving between screens")
P(f"Hold {k('SELECT')} and use the D-pad. The screens are arranged in three rows:")
mapt = Table([
    ["", "", "PROJECT", "", ""],
    ["SONG", "CHAIN", "PHRASE", "INSTRUMENT", "TRACK FX"],
    ["MIXER", "", "EFFECTS", "", "SIDECHAIN"],
], colWidths=[1.25 * inch] * 5, rowHeights=[0.36 * inch] * 3, hAlign="CENTER")
mapt.setStyle(TableStyle([
    ("FONT", (0, 0), (-1, -1), "Mono-Bold", 9), ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ("TEXTCOLOR", (0, 0), (-1, -1), colors.white),
    ("BACKGROUND", (2, 0), (2, 0), PINK), ("BACKGROUND", (0, 1), (-1, 1), ACCENT),
    ("BACKGROUND", (0, 2), (0, 2), colors.HexColor("#3a5f8f")), ("BACKGROUND", (2, 2), (2, 2), colors.HexColor("#3a5f8f")),
    ("BACKGROUND", (4, 2), (4, 2), colors.HexColor("#3a5f8f")),
    ("BOX", (2, 0), (2, 0), 2, colors.white), ("INNERGRID", (0, 1), (-1, 1), 2, colors.white),
]))
story.append(mapt)
story.append(Spacer(1, 8))
bullets([
    "LEFT/RIGHT moves along the middle row (the sequencer and sound screens) or along the bottom row.",
    "UP from any middle-row screen goes to PROJECT; DOWN from PROJECT returns to where you were.",
    "DOWN from SONG or CHAIN goes to MIXER, from PHRASE or INSTRUMENT to EFFECTS, from TRACK FX to SIDECHAIN. "
    "UP from the bottom row returns to the screen you came from.",
    "Moving right from SONG shows the chain under the song cursor, from CHAIN the phrase under the chain cursor, "
    "and from PHRASE the instrument used on the cursor row.",
    "HELP, LOAD, SAMPLE EDIT and IMPORT are overlays that open on top of the screen you were on. BACK closes any of "
    "them. B also closes HELP and LOAD; in IMPORT, B goes up a folder and closes the browser at the top level. "
    "SELECT + any direction closes SAMPLE EDIT.",
])
H2("Keyboard (for testing or emulators)")
table([
    ["Key", "Button", "Key", "Button"],
    ["Arrow keys", "D-pad", "Q / W", "L1 / R1"],
    ["X", "A", "1 / 2", "L2 / R2"],
    ["Z", "B", "Enter or Space", "START"],
    ["S", "X", "Shift", "SELECT"],
    ["A", "Y", "Esc", "BACK"],
], [1.4, 1.2, 1.6, 1.2])
tip("If A and B (or X and Y) are the wrong way round on your device, turn on PROJECT → SWAP AB or SWAP XY. "
    "The setting is remembered.")

# ----------------------------------------------------------------------------------------- 4
H1("How a song is built")
H2("Song, chains, phrases and instruments")
P("A tracker song is built in layers, and each layer refers to the one below by number:")
table([
    ["Layer", "Contains", "Count"],
    ["<b>Song</b>", "256 rows × 8 tracks. Each cell holds a chain number (or is empty).", "1 per project"],
    ["<b>Chain</b>", "Up to 16 steps, each a phrase number plus a transpose in semitones. Plays its phrases in order.",
     "255 (" + m("00") + "–" + m("FE") + ")"],
    ["<b>Phrase</b>", "16 steps. Each step: note, instrument, velocity and three effect commands with values.",
     "255 (" + m("00") + "–" + m("FE") + ")"],
    ["<b>Instrument</b>", "A synth engine and its settings: the sound a note makes.", "128 (" + m("00") + "–" + m("7F") + ")"],
], [1.1, 4.1, 1.3])
P("Because everything is referenced by number, the same phrase can be used by many chains, and the same chain in "
  "many song rows and tracks. Change it once and every use changes. When you want a variation, clone it with "
  + k("X + A") + " first.")
H2("Notes, steps and tempo")
bullets([
    "Notes are written " + m("C-4") + ", " + m("C#4") + " and so on, from " + m("C-0") + " to " + m("B-9") +
    ". " + m("A-4") + " is 440 Hz. " + m("OFF") + " releases the note that is playing.",
    "A phrase step is a 16th note: four steps make a beat. TEMPO (in PROJECT or EFFECTS) is in beats per minute, "
    "from 40 to 300.",
    "Each step is divided into 6 ticks. Effect commands such as retrigger, delay, cut and arpeggio work in ticks.",
    "SWING (0–80 %) lengthens every even step and shortens every odd step by the same amount.",
    "A note plays until the next note or an OFF on the same track, unless the instrument's LENGTH parameter ends it "
    "after a number of ticks.",
    "Each track plays one note at a time (like a classic tracker channel), but up to 4 voices can overlap, so a "
    "released note's tail keeps ringing under the next one.",
    "A step with an empty instrument column uses the last instrument that track played. An empty velocity means full "
    "volume (" + m("FF") + ").",
])
H2("How the song plays")
P("In song mode all eight tracks move down the song rows together:")
bullets([
    "A song row lasts as long as its longest chain. Shorter chains on the same row repeat until the row ends.",
    "A track with an empty cell is silent for that row, and starts again as soon as the song reaches a row where it "
    "has a chain. Tracks can enter and leave the arrangement freely.",
    "When the song reaches a row where every track is empty (or the last row), playback jumps back to the first row "
    "of that block, the run of filled rows it is in. Leave an empty row between sections to make separate loops.",
    "START on SONG plays from the cursor row. START on CHAIN loops the chain being viewed on the current track; "
    "START on PHRASE loops just that phrase. Other tracks are silent in chain and phrase mode.",
])
H2("Limits")
table([
    ["Item", "Limit", "Item", "Limit"],
    ["Tracks", "8", "Voices per track", "4"],
    ["Song rows", "256", "Ticks per step", "6"],
    ["Chains / phrases", "255 each", "Effect columns per step", "3"],
    ["Instruments", "128", "Sample slots", "32"],
    ["Phrase steps", "16", "Slice markers per instrument", "128"],
    ["Chain steps", "16", "Bounce length", "72 phrases (one block)"],
], [1.5, 1.2, 2.2, 1.6])

# ----------------------------------------------------------------------------------------- 5
H1("The screens")
H2("SONG")
P("The arrangement. Columns are the 8 tracks, rows " + m("00") + "–" + m("FF") + " are song rows, and each cell is a "
  "chain number. Rows that are playing are marked with " + m(">") + " and the playing cells are highlighted. "
  "The info line lists the phrases of the chain under the cursor. Muted tracks show " + m("M") + " in the header.")
bullets([
    f"{k('A')} on an empty cell inserts the last chain number; {k('A, A')} makes a new empty chain.",
    f"{k('X + A')} clones the chain under the cursor. {k('B + A')} clears the cell (the chain itself is kept).",
    f"{k('L1/R1')} or {k('LEFT/RIGHT')} change track; {k('L2/R2')} or {k('B + UP/DOWN')} jump 16 rows.",
])
H2("CHAIN")
shot("chain", "CHAIN: phrase numbers, transposes, and a dot preview of each phrase's notes.", 4.6)
P("Shows one chain: up to 16 rows of phrase number (PH) and transpose (TRN). The chain ends at the first empty "
  "phrase row. The preview on the right shows where each phrase has notes (" + m("o") + ") and OFFs (" + m("x") +
  "). " + m("(not at cursor)") + " means the chain shown is not the one in the song cell under the song cursor.")
bullets([
    f"{k('A, A')} on an empty phrase cell creates a new phrase; {k('X + A')} clones the phrase.",
    "Transpose shifts every note of that phrase step, which lets one phrase serve a whole chord progression.",
    f"{k('B + UP/DOWN')} shows the previous/next chain; {k('L1/R1')} jumps to the chain on the neighbouring track at "
    "the same song row.",
])
H2("PHRASE")
shot("phrase", "PHRASE: note, instrument, velocity and three effect columns per step. The playing step is highlighted.", 4.6)
P("The heart of the tracker. Columns: " + m("NOT") + " note, " + m("IN") + " instrument, " + m("VL") +
  " velocity, and three effect columns, each a command and a value. Rows 0, 4, 8 and C (the beats) are shaded.")
bullets([
    f"{k('A')} on an empty note inserts the last note (shown as NEXT NOTE) and fills in the last instrument. You hear "
    "every note you enter or change.",
    f"{k('A + UP/DOWN')} changes a note by an octave, {k('A + LEFT/RIGHT')} by a semitone.",
    f"{k('B + A')} on an empty note cell inserts {m('OFF')}.",
    f"On an effect command cell, {k('A')} inserts the last command and {k('A + D-PAD')} picks another; the info line "
    "explains the selected command. See chapter 6.",
    f"{k('A, A')} on an empty instrument cell creates a new instrument; {k('X + A')} on an instrument clones it.",
    f"{k('Y')} plays the note on the cursor row while held.",
])
H2("INSTRUMENT")
shot("instrument_acid", "INSTRUMENT: common settings on the left, then the engine's parameters in groups.", 4.6)
P("Edits the instrument shown in the sub-header (" + k("B + D-PAD") + " to browse). The first group is the same for "
  "every engine: NAME, TYPE (engine), PRESET, VOLUME, TRANSP, FINE and LENGTH. The groups after it depend on the "
  "engine; chapter 7 lists them all.")
bullets([
    f"NAME: {k('A + LEFT/RIGHT')} moves between letters, {k('A + UP/DOWN')} changes the letter.",
    "TYPE: changing the engine resets the sound to that engine's defaults.",
    f"PRESET: {k('A + LEFT/RIGHT')} chooses a factory sound, {k('A')} loads it (replacing the current settings).",
    f"{k('B + A')} resets the parameter under the cursor to its default. {k('Y')} plays the instrument.",
    "SAMPLE instruments get an AUDIO group with EDITOR (the sample editor), IMPORT (load a file), and the sample's "
    "file name and slice count.",
])
H2("TRACK FX")
shot("track_bounce", "TRACK FX: the channel strip of the current track, with BOUNCE at the bottom left.", 4.6)
P("The channel strip of the current track (" + k("L1/R1") + " to change track): mix settings, insert effect, "
  "limiter, EQ and compressor, and a summary of the track's sidechain key. The BOUNCE group renders the track to "
  "audio (chapter 10). All parameters are listed in chapter 8.")
H2("MIXER")
shot("mixer", "MIXER: meters (orange = gain reduction), faders, pans, sends, mute and solo.", 4.6)
P("All eight tracks and the master side by side. The meters show each track's level after its fader; an orange bar "
  "from the top shows how much the compressor or sidechain is reducing the gain. Rows: VOL, PAN, DLY (delay send), "
  "REV (reverb send), MUTE and SOLO; the MST column is the master volume. The bottom row shows the first letters of "
  "the instrument each track is playing.")
bullets([
    f"{k('A + D-PAD')} edits values; {k('A')} toggles MUTE or SOLO. When any track is soloed, all other tracks are muted.",
    f"{k('B + A')} resets the value. {k('L1/R1')} moves between tracks.",
])
H2("EFFECTS")
shot("effects", "EFFECTS: the send effects, master bus and groove settings.", 4.6)
P("Global settings: the delay and reverb send effects, the master bus (EQ, glue compressor, limiter, volume) and "
  "the groove (tempo and swing). See chapter 8.")
H2("SIDECHAIN")
shot("sidechain", "SIDECHAIN: rows are destination tracks, columns are source tracks.", 4.6)
P("A matrix that decides which tracks duck which. Each row is a destination track; an " + m("X") + " under a source "
  "track number means that source pushes this track down. To the right are the destination's MODE, DPT (depth), "
  "ATK and REL. The orange bar under each row shows how much the track is being ducked right now. Chapter 9 explains "
  "sidechaining in detail.")
bullets([
    f"{k('A')} on a source cell toggles it. {k('X + A')} on a source column makes that source duck every track at once "
    "(or removes it from all).",
    f"{k('A')} on MODE switches between DUCK and COMP; {k('A + D-PAD')} edits depth, attack and release.",
])
H2("PROJECT")
shot("project", "PROJECT: song name and groove, file actions, options and system information.", 4.6)
table([
    ["Item", "What it does"],
    ["NAME", "The song name (8 characters), also used as the file name when saving and rendering."],
    ["TEMPO / SWING", "Same as on the EFFECTS screen."],
    ["SAVE", "Save the project under its name."],
    ["LOAD", "Open the project browser: A loads, B+A deletes (press twice), B goes back."],
    ["NEW", "Start an empty project with a few starter instruments (press A twice). The current song is autosaved first."],
    ["DEMO", "Load the demo song (press A twice)."],
    ["IMPORT", "Import an audio file as a new SAMPLE instrument (chapter 10)."],
    ["RENDER", "Render the whole song to a WAV file (chapter 12)."],
    ["EXIT", "Save and quit (press A twice)."],
    ["SWAP AB / SWAP XY", "Swap the face buttons if your device labels them the other way round."],
    ["FOLLOW", "When ON, the CHAIN and PHRASE screens follow the chain and phrase the current track is playing in song mode."],
    ["HELP", "The built-in help screen."],
    ["PANIC", "Stop playback and immediately silence all voices and effect tails."],
    ["RATE / BUFFER / CPU", "Audio sample rate, output buffer size and latency, and audio engine CPU load."],
], [1.5, 5.0])
H2("HELP and LOAD")
P("HELP (" + k("SELECT + Y") + ") is a scrolling summary of the controls, screen map, playback rules and effect "
  "commands. LOAD lists your saved projects, including AUTOSAVE.")

# ----------------------------------------------------------------------------------------- 6
H1("Phrase effect commands")
P("Each phrase step has three effect columns. A command applies to the step it is on (some keep their effect "
  "until the instrument changes or playback stops, as noted). Values are hexadecimal. Where a value has two digits "
  "with separate meanings, they are called x (left digit) and y (right digit).")
fx_detail = {
    "ARP": ("xy", "Arpeggio: each tick the pitch cycles between the note, +x and +y semitones. " + m("ARP 37") +
            " gives a minor chord, " + m("ARP 47") + " a major chord. " + m("00") + " turns it off."),
    "SLD": ("xx", "Slide: glide from the previous note to this one without restarting the sound (legato). xx sets the "
            "glide time up to half a second; " + m("00") + " uses a quick default. On ACID this is the classic 303 slide."),
    "ACC": ("xx", "Accent. On ACID it boosts the filter envelope and level, shortens the decay and builds up the "
            "\"wow\" over repeated accents (strength set by the instrument's ACCENT). On other engines the note plays louder."),
    "PUP": ("xx", "Pitch up: raise the pitch by xx/64 of a semitone every tick (" + m("40") + " = one semitone per tick)."),
    "PDN": ("xx", "Pitch down, the same in the other direction."),
    "VIB": ("xy", "Vibrato: speed x (in Hz), depth y (" + m("8") + " = one semitone)."),
    "RTG": ("xx", "Retrigger: replay the note every xx ticks within the step. " + m("03") + " gives two hits per step, "
            + m("02") + " three, " + m("01") + " six. Great for rolls."),
    "KIL": ("xx", "Kill: release the note after xx ticks (0–5). " + m("KIL 00") + " cuts it immediately."),
    "DLY": ("xx", "Delay: start the note xx ticks (1–5) late, for flams, swing and humanised timing."),
    "CHA": ("xx", "Chance: the note plays with probability xx/FF. " + m("FF") + " always, " + m("80") + " half the time."),
    "CUT": ("xx", "Override the filter cutoff of the playing instrument. Stays until the track's instrument changes."),
    "RES": ("xx", "Override the filter resonance, the same way."),
    "PAN": ("xx", "Set the track's pan (" + m("80") + " = centre) until playback stops."),
    "TMP": ("xx", "Set the tempo to xx BPM, in hex (" + m("80") + " = 128 BPM). Values below " + m("14") + " are ignored."),
    "DSN": ("xx", "Set the track's delay send level until playback stops."),
    "RSN": ("xx", "Set the track's reverb send level until playback stops."),
    "TIM": ("xx", "Timbre macro, " + m("80") + " = neutral. FM: modulation depth. ACID: env-mod. VA: pulse width. "
            "WAVE: wavetable position. PLUCK: damping. CHIP: pulse duty."),
    "VSL": ("xy", "Volume slide: each tick the velocity rises by x % or falls by y %."),
    "HOP": ("xx", "After this step, jump to step xx of the phrase. Values of " + m("10") + " or more move on to the "
            "next chain step immediately. Use it to make shorter phrases or odd time signatures."),
    "OFS": ("xx", "SAMPLE only: start playback xx/256 of the way into the slice or sample (" + m("80") + " = halfway)."),
    "RVS": ("xx", "SAMPLE only: " + m("01") + " plays this note backwards (it flips the instrument's REVERSE setting)."),
}
rows = [["Command", "Value", "What it does"]]
for f in D["fx"]:
    v, txt = fx_detail.get(f["name"], ("xx", f["help"]))
    rows.append([m(f["name"]), m(v), txt])
table(rows, [0.85, 0.6, 5.05])
tip("Effect commands combine. For example " + m("RTG 02") + " with " + m("PDN 10") + " gives a falling triplet roll, "
    "and " + m("CHA 80") + " with " + m("DLY 02") + " gives loose, random ghost notes.")

# ----------------------------------------------------------------------------------------- 7
H1("Instruments and synth engines")
P("An instrument is one engine plus its settings. Every instrument has these common parameters:")
param_table(D["common"])
P("Envelope times run from 0.5 ms at " + m("00") + " to about 10 s at " + m("FF") + " on an exponential scale. "
  "Filter cutoffs run from 20 Hz to 20 kHz. Velocity (the phrase's VL column) affects level on a square curve, so "
  + m("80") + " is about −12 dB.")
engine_text = {
    "FM4": "Four sine-wave operators that modulate each other. The ALGO setting chooses how they are connected: in "
           "the display, " + m("a>b") + " means operator a modulates b, and the operators at the end of each chain "
           "are carriers you hear. A carrier's LEVEL is its volume; a modulator's LEVEL is how bright and harmonic "
           "the sound gets. RATIO sets each operator's frequency relative to the note. Operator 4 can feed back into "
           "itself (FDBK) for buzzier tones. Good for electric pianos, bells, basses, brass and metallic sounds.",
    "ACID": "A monophonic bass in the style of the TB-303: a sawtooth or square oscillator into a resonant 24 dB "
            "ladder filter with a decaying envelope. Use " + m("SLD") + " for slides and " + m("ACC") + " for accents "
            "in the phrase. A slide only happens if the previous note is still sounding, so the factory presets use "
            "a short LENGTH and Hextrak automatically holds a note when the next step slides into it.",
    "DRUM": "A percussion synthesizer with 11 models. Choose the model with MODEL; the six parameters below it "
            "change meaning per model (see the table). The note pitches the drum: " + m("C-4") + " is the normal "
            "pitch. An open hat is choked by the next drum hit on the same track.",
    "VA": "A virtual analog synth: two oscillators plus a sub oscillator one octave down, up to four unison voices "
          "per note with detune and stereo spread, a multimode filter with its own envelope, an amp envelope and an "
          "LFO. Covers pads, leads, basses, strings and supersaws. GLIDE slides between notes.",
    "WAVE": "A wavetable synth with 8 tables of 8 frames each (basic shapes, PWM, vocal formants, digital, organ, "
            "sync, bell and wavefold). POS morphs through the table; a decaying mod envelope and an LFO can move it. "
            "Two detuned oscillators (SPREAD) give stereo width. The tables are band-limited for clean high notes.",
    "PLUCK": "A Karplus-Strong plucked string: a burst of noise excites a tuned delay line. EXCITE sets how bright "
             "the pluck is, POSITN where on the string it is plucked, DAMP how fast the highs die away, BODY adds a "
             "resonant body. Guitars, harps, koto and muted plucks.",
    "CHIP": "A game-console style voice: pulse waves at 12.5, 25, 50 and 75 % duty, 4-bit stepped triangle and saw, "
            "long and short (metallic) noise, a stepped 16-level volume envelope, pitch sweep and vibrato.",
    "SAMPLE": "A sampler that plays bounced or imported audio. With SLICES OFF the note sets the pitch (" + m("C-4") +
              " = original pitch). In MARK or 2–64 mode the note picks a slice instead (" + m("C-4") + " = slice 0, "
              + m("C#4") + " = slice 1 and so on) and TUNE sets the pitch. Chapter 10 covers sampling in detail.",
}
for e in D["engines"]:
    H2(f"{e['name']} – {e['desc']}")
    P(engine_text.get(e["name"], ""))
    if e["name"] == "DRUM":
        rows = [["Model", "P1", "P2", "P3", "P4", "P5", "P6", "Presets"]]
        for dm in D["drums"]:
            rows.append([m(dm["name"])] + [l if l != "-" else "–" for l in dm["labels"]] + [", ".join(dm["presets"])])
        table(rows, [0.7, 0.6, 0.65, 0.65, 0.65, 0.55, 0.6, 2.1])
        rows = [["Label", "Meaning"]] + [[m(kk), vv] for kk, vv in D["drumHelp"].items()]
        table(rows, [1.0, 5.5])
        P("Every model's parameters default to " + m("80") + " for TUNE (no pitch change), and the first parameter "
          "of CLAP and SHAKER (TONE) sets their filter frequency instead of pitch.")
        continue
    for g in e["groups"]:
        H3(g["name"])
        param_table(g["params"])
    if e["presets"]:
        P("<b>Presets:</b> " + ", ".join(m(p) for p in e["presets"]))
tip("The common TRANSP parameter shifts the note before the engine sees it. On a SAMPLE instrument in slice mode "
    "this shifts which slice plays, which is a handy way to offset a whole chopped pattern.")

# ----------------------------------------------------------------------------------------- 8
H1("Mixer, effects and signal flow")
H2("Signal flow")
P("Each track's sound travels through its channel strip in this order, then into the master bus:")
flow = Table([
    ["Voices", "Insert", "EQ", "Comp", "Duck", "Width", "Vol / Pan", "Limiter", "→ Master"],
    ["", "", "", "", "", "", "Mute/Solo", "", "+ sends (post fader)"],
], colWidths=[0.62 * inch, 0.6 * inch, 0.5 * inch, 0.6 * inch, 0.6 * inch, 0.6 * inch, 0.8 * inch, 0.7 * inch, 1.48 * inch])
flow.setStyle(TableStyle([
    ("FONT", (0, 0), (-1, 0), "Sans-Bold", 8), ("FONT", (0, 1), (-1, 1), "Sans", 7.2),
    ("ALIGN", (0, 0), (-1, -1), "CENTER"), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
    ("BACKGROUND", (0, 0), (7, 0), HEAD_BG), ("BOX", (0, 0), (0, 0), 0.8, ACCENT), ("BOX", (1, 0), (1, 0), 0.8, ACCENT),
    ("BOX", (2, 0), (2, 0), 0.8, ACCENT), ("BOX", (3, 0), (3, 0), 0.8, ACCENT), ("BOX", (4, 0), (4, 0), 0.8, ACCENT),
    ("BOX", (5, 0), (5, 0), 0.8, ACCENT), ("BOX", (6, 0), (6, 0), 0.8, ACCENT), ("BOX", (7, 0), (7, 0), 0.8, ACCENT),
    ("TEXTCOLOR", (8, 0), (8, -1), PINK), ("TEXTCOLOR", (0, 1), (-1, 1), MUTED),
]))
story.append(flow)
story.append(Spacer(1, 8))
P("The compressor listens to the track itself, or to the sidechain sources when the track's sidechain MODE is "
  "COMP. The ducker works only in DUCK mode. Sends are taken after the fader, so muting a track also mutes its "
  "sends. On the master bus the delay return (which can also feed the reverb) and the reverb return are added to "
  "the track mix, then: DC blocker → EQ → glue compressor → master volume → limiter.")
P("Volume faders are scaled so that " + m("C0") + " is 0 dB (unity) and " + m("FF") + " is about +5 dB. All "
  "processing is in 32-bit floating point; the limiters (per track and on the master) look ahead 64 samples so they "
  "catch peaks without distortion.")
for g in D["track"]:
    H2("Track: " + g["name"].title() if g["name"] != "EQ" else "Track: EQ")
    if g["name"] == "INSERT":
        P("One insert effect per track. Its three parameters change meaning with the type:")
        rows = [["Type", "P1", "P2", "P3", "Notes"]]
        for ins in D["inserts"]:
            rows.append([m(ins["name"])] + [l if l != "-" else "–" for l in ins["labels"]] + [ins["help"]])
        table(rows, [0.8, 0.65, 0.65, 0.6, 3.8])
        P("Rates run from 0.05 to about 20 Hz. MIX blends the dry and processed sound (" + m("FF") + " = fully processed).")
        g = dict(g)
        g["params"] = [dict(pp) for pp in g["params"]]
        for i, pp in enumerate(g["params"][1:4], 1):
            pp["name"] = f"P{i}"
            pp["help"] = "Depends on TYPE: see the table above (the label on screen changes with the type)"
    elif g["name"] == "SIDECHAIN":
        P("Set on the SIDECHAIN screen together with the source tracks; see chapter 9.")
    param_table(g["params"])
for g in D["global"]:
    H2("Global: " + g["name"].title())
    param_table(g["params"])
P("Delay times follow the tempo: T = triplet, D = dotted. The delay holds up to 4 seconds. The reverb has a "
  "pre-delay of up to 250 ms, and its LOWCUT keeps low frequencies out of the reverb so it does not muddy the mix.")

# ----------------------------------------------------------------------------------------- 9
H1("Sidechaining")
P("Sidechaining lets one track control the level of others. The classic use is the pumping sound of dance "
  "music, where every kick pushes the bass and pads down for a moment so the kick cuts through.")
H2("Setting it up")
steps([
    f"Go to the SIDECHAIN screen ({k('SELECT + DOWN')} from TRACK FX).",
    "Find the row of the track you want to duck (the destination), for example T5 for a pad.",
    f"Move to the column of the source track, for example 1 for the kick, and press {k('A')}. An " + m("X") + " appears.",
    "Adjust DPT (how far it ducks), ATK (how fast it ducks) and REL (how fast it comes back). Shorter REL pumps "
    "faster; a release around one beat gives the classic breathing effect.",
    f"To duck everything with one source at once, put the cursor on that source's column and press {k('X + A')}.",
])
H2("DUCK and COMP modes")
table([
    ["Mode", "How it works", "Use it for"],
    [m("DUCK"), "Each hit on the source (detected from its attack) pushes the track down by DPT, then lets it "
     "recover over REL. Long kick tails don't keep the track pinned down.", "Pumping, making room for the kick."],
    [m("COMP"), "The sources become the trigger for this track's compressor on the TRACK FX screen. Set THRESH and "
     "RATIO there; nothing happens while RATIO is 1:1.", "Smoother, level-dependent ducking."],
], [0.8, 3.9, 1.8])
H2("Ghost triggers")
P("The sidechain listens to the source's raw synth output before its fader. So you can make a dedicated trigger "
  "track, for example a kick on every beat, then mute it on the MIXER. You won't hear it, but it still pumps the "
  "tracks it is assigned to. This lets the pumping rhythm differ from the drums you hear.")
tip("A track cannot duck itself, and several sources can feed the same track: they are added together.")

# ----------------------------------------------------------------------------------------- 10
H1("Sampling")
H2("The SAMPLE engine")
P("SAMPLE instruments play audio from one of 32 sample slots, which hold bounced tracks and imported files. "
  "Playback uses high-quality interpolation and adapts automatically to the file's sample rate.")
bullets([
    "<b>MODE:</b> ONESHOT plays the whole slice; a new note or an OFF on the track cuts it with a short fade, as in "
    "classic trackers. GATE plays while the note is held and fades out with RELEAS at note off. LOOP repeats the "
    "slice or region while the note is held.",
    "<b>SLICES:</b> OFF plays the region between START and END, and the note sets the pitch (" + m("C-4") +
    " = original). MARK uses the instrument's own slice markers, set in the sample editor. 2, 4, 8, 16, 32 and 64 "
    "split the sample into equal slices. In all slice modes the note picks the slice: " + m("C-4") + " is slice 0, "
    + m("C#4") + " slice 1, " + m("D-4") + " slice 2, and so on. Notes reach up to " + m("B-9") + ", so slices 0–71 "
    "can be played directly from the note column.",
    "<b>TUNE</b> transposes in every mode, REVERSE plays backwards, ATTACK and RELEAS add fades, and the low-pass "
    "filter works with " + m("CUT") + "/" + m("RES") + " commands.",
    "Phrase commands " + m("OFS") + " (start part-way in) and " + m("RVS") + " (reverse one note) work per step.",
])
H2("Importing audio files")
shot("import_browser", "The IMPORT browser: folders in brackets, files with their length.", 4.4)
steps([
    f"Choose PROJECT → IMPORT to create a new SAMPLE instrument, or INSTRUMENT → IMPORT on a SAMPLE instrument to "
    "replace its sound.",
    "The first time, select ALLOW ACCESS TO MUSIC / AUDIO FILES and accept Android's prompt. (If you declined "
    "earlier, allow audio access for Hextrak in Android's settings.)",
    f"Browse folders with the D-pad: {k('A')} opens a folder, {k('B')} goes up, {k('L2/R2')} pages. Hold {k('Y')} to "
    "preview a file.",
    f"Press {k('A')} on a file to import it. You land on the instrument, ready to play or slice.",
])
bullets([
    "Shown folders: the device's shared audio (Music, Download, SD-card folders and any other folder Android has "
    "indexed) plus the HEXTRAK IMPORT FOLDER, " + m("Android/data/com.hextrak.app/files/import/") + ", which needs no permission.",
    "WAV files (8/16/24/32-bit or 32/64-bit float, mono or stereo, any sample rate) are copied exactly as they are. "
    "MP3, FLAC, OGG, Opus, M4A/AAC and AIFF are decoded with Android's built-in decoders, up to 5 minutes per file.",
    "Every import is copied into the project's samples folder, so the project keeps working if the original moves.",
    "Re-importing into an instrument reuses its sample slot when no other instrument uses that slot.",
])
H2("Bounce in place")
P("Bouncing renders a track's instruments to audio and replaces them with sample playback. It sounds the same "
  "(tests show less than 0.5 % difference) but frees the CPU the synths were using, and it turns the track into "
  "audio you can slice and rearrange.")
steps([
    "On the SONG screen, put the cursor anywhere in the section (block of filled rows) you want to bounce.",
    f"Go to TRACK FX, select the track ({k('L1/R1')}), then BOUNCE → TRACK and press {k('A')} twice.",
    "Wait a moment while it renders (audio pauses briefly). The track's chains are replaced by new chains that "
    "trigger a slice per phrase, played by a new SAMPLE instrument called " + m("BNC T<n>") + ".",
])
bullets([
    "What is bounced is the track's raw instrument output. The channel strip (insert, EQ, compressor, sidechain, "
    "sends) stays live and keeps working on the audio.",
    "Playback starting from any row of the section still lines up, because each phrase-length slice is triggered "
    "separately. The tail of the section's last notes is folded onto the start so the loop is seamless.",
    "BOUNCE → UNDO puts the original chains back (the sample and instrument stay in case you want them). Only the "
    "most recent bounce can be undone.",
    "A section can be up to 72 phrases long. Split longer songs into sections with empty rows.",
])
H2("The sample editor")
shot("sample_editor", "SAMPLE EDIT: waveform with slice markers, the selected slice highlighted, and tools below.", 5.0)
P("Open it with INSTRUMENT → EDITOR on a SAMPLE instrument. The top half shows the waveform with numbered slice "
  "markers; the strip under it shows which part of the sample is in view. Below are the selected slice's position "
  "and length and a list of tools. Markers belong to the instrument, so two instruments can slice the same sample "
  "differently.")
table([
    ["On the waveform", "Action"],
    [k("LEFT/RIGHT"), "Select the previous/next slice."],
    [k("A"), "Split the selected slice in half (the new marker snaps to a zero crossing)."],
    [k("A + LEFT/RIGHT"), "Move the selected slice's start marker in small steps (A + UP/DOWN: big steps). "
     "Step size follows the zoom."],
    [k("B + A"), "Delete the selected marker, merging the slice with the previous one."],
    [k("L2/R2") + " or " + k("B + UP/DOWN"), "Zoom out / in around the selected slice."],
    [k("B + LEFT/RIGHT"), "Scroll the view."],
    [k("Y") + " (hold)", "Play the selected slice."],
    [k("DOWN"), "Move into the tool list (UP from the first tool returns to the waveform)."],
], [1.9, 4.6])
table([
    ["Tool", "What it does"],
    ["AUTO", "A + LEFT/RIGHT chooses 2, 4, 8, 16, 32 or 64 equal slices, or TRANS; A applies it (replacing the markers). "
     "TRANS detects the hits in the audio."],
    ["SENS", "Sensitivity of TRANS detection: higher finds more, quieter hits."],
    ["SNAP", "Snap moved markers to zero crossings to avoid clicks."],
    ["MODE", "The instrument's ONESHOT / GATE / LOOP mode."],
    ["TO PHRASE", "Write the slices, in time order and at their positions in time, into new phrases and a new chain. "
     "Place that chain on the SONG screen with A (its number is shown and ready to insert)."],
    ["NORMALIZE", "Raise the sample to full level (press A twice). This changes the sample file for every instrument that uses it."],
    ["CLEAR", "Remove all markers (press A twice)."],
], [1.2, 5.3])
P("Any marker edit switches the instrument's SLICES setting to MARK. TO PHRASE writes up to 72 slices "
  "(the notes C-4 to B-9) and up to 16 phrases. Close the editor with " + k("BACK") + " or "
  + k("SELECT") + " + any direction.")

# ----------------------------------------------------------------------------------------- 11
H1("Tutorials")
H2("Your first beat")
steps([
    "PROJECT → NEW (press A twice). The new project has KICK (" + m("00") + "), SNARE (" + m("01") + "), CLHAT ("
    + m("02") + "), ACID (" + m("03") + "), PAD (" + m("04") + ") and EPIANO (" + m("05") + ") ready.",
    f"On SONG, at row 00 track 1, double tap {k('A')} to create a new chain. {k('SELECT + RIGHT')} to the chain, "
    f"double tap {k('A')} on the first row to create a new phrase, then {k('SELECT + RIGHT')} into the phrase.",
    f"On step 0 press {k('A')}: a " + m("C-4") + " with instrument " + m("00") + " (the kick) appears. Move down to "
    f"steps 4, 8 and C and press {k('A')} on each. Press {k('START')}: four-on-the-floor.",
    f"Go back to SONG ({k('SELECT + LEFT')} twice), move to track 2, row 00, and make a new chain and phrase the same "
    "way. In this phrase enter notes on steps 4 and C, then move to the instrument column and change it to " + m("01")
    + f" with {k('A + RIGHT')} (the snare).",
    "Track 3: a phrase with a note on every step using instrument " + m("02") + " (hats). Lower the velocity of the "
    "off-beat steps in the VL column, for example " + m("60") + ", for groove.",
    f"On SONG press {k('START')}. Save with PROJECT → NAME (letters with A + D-pad) and SAVE.",
])
H2("An acid bassline")
steps([
    "On track 4 create a chain and phrase, and enter notes with instrument " + m("03") + " (ACID) on most steps. "
    "Use low notes (around " + m("A-2") + ") with a few octave jumps.",
    "In an effect column put " + m("ACC") + " on a few notes for accents and " + m("SLD") + " on notes that should "
    "glide from the previous one.",
    "Loop the phrase with START and open the instrument (SELECT + RIGHT). Turn CUTOFF, RESO, ENVMOD and DECAY while "
    "it plays.",
    "To play the line over different chords, use it several times in the chain with transposes such as "
    + m("+00") + ", " + m("-04") + ", " + m("+03") + ", " + m("-02") + ".",
    "On SIDECHAIN, put an " + m("X") + " in row T4 under source 1 so the kick ducks the bass.",
])
H2("Chopping a break (breakbeat / jungle)")
steps([
    "Get a drum loop: import a break with PROJECT → IMPORT, or bounce your own drum track (TRACK FX → BOUNCE → TRACK).",
    "If you bounced, clone the bounce instrument on the PHRASE screen with " + k("X + A") + " so you can chop the "
    "copy and keep the original playing in place.",
    "Open the instrument's EDITOR. Use AUTO → 16 for a one-bar loop, or AUTO → TRANS to cut at each hit. Fix any "
    "marker with A + LEFT/RIGHT and audition slices with Y.",
    "Choose TO PHRASE. A new chain appears with the slices playing in their original order. Place it on the SONG "
    "screen (A inserts it) and check it plays the break back as it was.",
    "Now rearrange: on the PHRASE screen change notes to pick other slices (" + m("C-4") + " = slice 0, " + m("C#4")
    + " = slice 1…), delete some, repeat others.",
    "Add character with " + m("RTG 03") + " for snare rolls, " + m("RVS 01") + " for reversed hits, " + m("PUP")
    + "/" + m("PDN") + " for pitch dives, " + m("OFS") + " for stutters, and a faster TEMPO for jungle tempos (160–175 BPM).",
])
tip("Equal slices assume the loop is an exact number of bars long. For loops with silence or a pickup, use TRANS "
    "and adjust the markers, or trim the start by moving marker 00.")

# ----------------------------------------------------------------------------------------- 12
H1("Saving, files and rendering")
H2("Projects")
bullets([
    "PROJECT → SAVE writes the project as " + m("NAME.htk") + ". LOAD lists all saved projects; " + m("B + A")
    + " deletes one (press twice).",
    "The current song is also saved as " + m("AUTOSAVE") + " whenever the app is paused or closed, before NEW, "
    "DEMO or EXIT, and it is loaded automatically at start-up.",
    "Project files are plain text: song rows, chains, phrases, instruments, slice markers, mixer settings and the "
    "names of the samples they use.",
])
H2("File locations")
table([
    ["What", "Where (internal storage)"],
    ["Projects", m("Android/data/com.hextrak.app/files/projects/*.htk")],
    ["Samples (bounces and imports)", m("Android/data/com.hextrak.app/files/samples/*.wav") + " (32-bit float or the original WAV)"],
    ["Import folder", m("Android/data/com.hextrak.app/files/import/")],
    ["Rendered songs", m("Music/Hextrak/NAME.wav")],
], [1.9, 4.6])
tip("A project needs its sample files. When backing up or moving projects to another device, copy both the "
    "projects and samples folders. A missing sample is reported as MISSING SAMPLE when the project loads.", "NOTE")
H2("Rendering a song to WAV")
P("PROJECT → RENDER plays the song offline from row 00 until it loops back to the start of its block, adds 2.5 "
  "seconds for reverb and delay tails, and saves a 16-bit stereo WAV at the device's sample rate in "
  + m("Music/Hextrak") + ". It runs faster than real time; the status line shows the result. Renders are always "
  "identical for the same song, but the " + m("CHA") + " command is random by design.")

# ----------------------------------------------------------------------------------------- 13
H1("Troubleshooting and FAQ")
faq = [
    ("A track is silent.", "Check MIXER for an " + m("M") + " (mute) on it, or an " + m("S") + " (solo) on another "
     "track. Check the track has a chain on the rows that are playing, and that its phrases' notes use an instrument "
     "with VOLUME above " + m("00") + ". If you started playback on CHAIN or PHRASE, only the current track plays."),
    ("A and B (or X and Y) feel the wrong way round.", "PROJECT → SWAP AB / SWAP XY."),
    ("The bass or pads are too quiet when everything plays.", "The sidechain may duck them too much. Lower DPT or "
     "REL on the SIDECHAIN screen for those rows, or remove the " + m("X") + "."),
    ("A slide doesn't glide.", "The previous note must still be sounding. Remove an OFF or KIL before it, or set the "
     "instrument's LENGTH to " + m("00") + ". Use the same instrument on both notes."),
    ("Crackles or dropouts.", "Watch CPU in the side panel. Bounce heavy tracks to audio, use fewer unison voices on "
     "VA instruments, and avoid very long release times on many tracks at once."),
    ("The import browser doesn't show my files.", "Allow audio access (first entry in the browser, or Android "
     "settings). Android may need a moment to index files copied over USB; alternatively put files in the Hextrak "
     "import folder. Files in other apps' private folders can't be seen."),
    ("MISSING SAMPLE when loading a project.", "The project's WAV files are not in the samples folder. Copy them "
     "back with their original names."),
    ("ALL 32 SAMPLE SLOTS USED.", "Each bounce and import uses a slot. Re-import into an existing SAMPLE instrument "
     "to reuse its slot, or start a new project."),
    ("BOUNCE says the block is too long.", "A bounce covers one block of filled song rows, up to 72 phrases. Insert "
     "an empty row to split the song into shorter sections and bounce each."),
    ("Everything is stuck sounding.", "PROJECT → PANIC stops playback and silences all voices and effect tails."),
]
for qq, aa in faq:
    story.append(KeepTogether([Paragraph(f"<b>{qq}</b>", ss["body"]), Paragraph(aa, ParagraphStyle("ans", parent=ss["body"], leftIndent=12))]))

# ----------------------------------------------------------------------------------------- 14
H1("Quick reference")
qr = [
    ["Buttons", ""],
    [k("A"), "insert / action"], [k("A+PAD"), "edit (L/R small, U/D big)"], [k("A, A"), "new chain/phrase/instrument"],
    [k("B+A"), "delete (empty note: OFF)"], [k("X+A"), "clone"], [k("B+PAD"), "browse numbers"],
    [k("SEL+PAD"), "change screen"], [k("SEL+B"), "select (A copy, B cut)"], [k("SEL+A"), "paste"],
    [k("START"), "play/stop (loops chain/phrase)"], [k("SEL+START"), "play song from cursor"], [k("Y"), "preview (hold)"],
    [k("L1/R1"), "track"], [k("L2/R2"), "page / zoom"], [k("SEL+Y"), "help"], [k("BACK"), "close / quit (x2)"],
]
fxq = [["Commands", ""]] + [[m(f["name"]), f["help"].split(":", 1)[-1].strip()[:46]] for f in D["fx"]]


def mini(rows):
    data = [[Paragraph(r[0] if i else f"<b>{r[0]}</b>", ss["small"]), Paragraph(r[1], ss["small"])] for i, r in enumerate(rows)]
    t = Table(data, colWidths=[0.8 * inch, 2.35 * inch])
    t.setStyle(TableStyle([("LINEBELOW", (0, 0), (-1, -1), 0.3, RULE), ("BACKGROUND", (0, 0), (-1, 0), HEAD_BG),
                           ("SPAN", (0, 0), (1, 0)), ("TOPPADDING", (0, 0), (-1, -1), 1.6),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 1.6), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return t


qt = Table([[mini(qr), mini(fxq)]], colWidths=[3.25 * inch, 3.25 * inch])
qt.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)]))
story.append(qt)
story.append(Spacer(1, 10))
story.append(Paragraph("<b>Screen map</b> (SELECT + D-pad): PROJECT on top; SONG, CHAIN, PHRASE, INSTRUMENT, TRACK FX "
                       "in the middle; MIXER, EFFECTS, SIDECHAIN at the bottom.", ss["small"]))
story.append(Spacer(1, 4))
story.append(Paragraph("<b>Notes:</b> C-4 = middle C. Slice mode: C-4 = slice 0. 4 steps per beat, 6 ticks per step. "
                       "Volume C0 = 0 dB. Hex 80 = 128 = centre.", ss["small"]))

# =====================================================================================================
doc = Doc(OUT, pagesize=letter, leftMargin=inch, rightMargin=inch, topMargin=0.9 * inch, bottomMargin=0.95 * inch,
          title="Hextrak User Manual", author="Hextrak", subject=f"User manual for Hextrak {VERSION}")
frame = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="f")
doc.addPageTemplates([PageTemplate(id="cover", frames=[frame], onPage=cover),
                      PageTemplate(id="body", frames=[frame], onPage=page)])
doc.multiBuild(story)
print("wrote", OUT)
