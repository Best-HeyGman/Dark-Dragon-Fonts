#!/usr/bin/env python3
"""
Dark Dragon Serif — polished TTF builder (v2)
=============================================

Builds a clean, production-quality pixelated TTF from the large serif
dialogue font of the GBA game "Shining Force: Resurrection of the Dark
Dragon" (font data at ROM offset 0x1765E0).

The font is renamed "Dark Dragon Serif" (after the game's subtitle
"Resurrection of the Dark Dragon") and licensed under the SIL Open Font
License, Version 1.1 (full text embedded in the name table, ID 13, and
shipped as OFL.txt).

Improvements over the v1 builder:
  * Outline tracing instead of one square contour per pixel: adjacent
    pixels are merged into clean polygonal contours (outer contours
    clockwise, counters counter-clockwise), with collinear points
    removed.  Diagonal (corner-touching) pixels are joined into single
    outlines.  Contour count drops from ~3200 to a few hundred.
  * Verified contour winding (auto-corrected per glyph).
  * Complete, consistent metrics: hhea/OS-2/head recalculated, typo
    metrics for a 14 px line pitch (as in the game), usWin* metrics that
    cover all glyph bounds, sxHeight/sCapHeight set.
  * 'gasp' table: no anti-aliasing, no gridfitting at any size, so the
    pixel grid stays crisp on Windows renderers that honour gasp.
  * Adobe Glyph List names for all glyphs (readable in font editors),
    stored in a format-2 'post' table.
  * Pixel-style .notdef glyph (traced hollow box on the same grid).
  * Full name table: copyright, license (OFL 1.1 full text, ID 13),
    license URL (ID 14), typographic family/subfamily (IDs 16/17).

Font data format (unchanged from v1):
  ROM 0x1765E0, 256 glyphs x 36 bytes, 2bpp, 12x12 px, row-major,
  MSB-first.  Values: 0=transparent, 1=fill, 2=drop shadow, 3=unused.
  glyph_index = (char_code + 0xF0) & 0xFF

Usage:
  python3 build_serif_ttf.py <rom> <out.ttf> [ofl.txt]
    ofl.txt : optional path to write the SIL OFL 1.1 license text to.
  The TTF contains the fill pixels (value 1) only; the pre-rendered
  drop-shadow pixels (value 2) in the ROM data are not included.

Builds are deterministic: head.created/modified are pinned (default
SOURCE_DATE_EPOCH = 2026-01-01T00:00:00Z, overridable via the
environment), so rebuilding the same ROM yields a byte-identical TTF.
"""

import os
import sys
from collections import defaultdict

import numpy as np
from fontTools import agl
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import newTable

# ----------------------------------------------------------------------
# Font data location and geometry
# ----------------------------------------------------------------------
FONT_BASE = 0x1765E0
GLYPH_SIZE = 36                 # bytes per glyph (2bpp, 12x12)
GRID = 12                       # glyph cell is 12x12 pixels
PX = 100                        # font units per pixel
UNITS_PER_EM = 1200
BASELINE_ROW = 10               # grid row that sits ON the baseline
ASCENT = 1000                   # 10 px above baseline
DESCENT = -200                  # 2 px below baseline (descender rows)
LINE_GAP = 200                  # -> 14 px line pitch, as in the game
X_HEIGHT = 700                  # 7 px
CAP_HEIGHT = 1000               # 10 px

FAMILY = 'Dark Dragon Serif'
VERSION = '1.000'
YEAR = '2026'
BUILD_EPOCH = '1767225600'  # 2026-01-01T00:00:00Z; default SOURCE_DATE_EPOCH for deterministic builds
VENDOR = 'DRGN'
LICENSE_URL = 'https://openfontlicense.org'

COPYRIGHT = (
    'Font software (c) %s Dark Dragon Serif contributors. '
    "Glyph shapes digitized from the dialogue font of the GBA game "
    "'Shining Force: Resurrection of the Dark Dragon' "
    '(source attribution only; no affiliation or endorsement). '
    'Licensed under the SIL Open Font License, Version 1.1.' % YEAR
)

# SIL Open Font License, Version 1.1 (26 February 2007), verbatim body
# from https://openfontlicense.org/open-font-license-official-text/
OFL_BODY = """-----------------------------------------------------------
SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007
-----------------------------------------------------------

PREAMBLE

The goals of the Open Font License (OFL) are to stimulate worldwide development of collaborative font projects, to support the font creation efforts of academic and linguistic communities, and to provide a free and open framework in which fonts may be shared and improved in partnership with others.

The OFL allows the licensed fonts to be used, studied, modified and redistributed freely as long as they are not sold by themselves. The fonts, including any derivative works, can be bundled, embedded, redistributed and/or sold with any software provided that any reserved names are not used by derivative works. The fonts and derivatives, however, cannot be released under any other type of license. The requirement for fonts to remain under this license does not apply to any document created using the fonts or their derivatives.

DEFINITIONS

\u201cFont Software\u201d refers to the set of files released by the Copyright Holder(s) under this license and clearly marked as such. This may include source files, build scripts and documentation.

\u201cReserved Font Name\u201d refers to any names specified as such after the copyright statement(s).

\u201cOriginal Version\u201d refers to the collection of Font Software components as distributed by the Copyright Holder(s).

\u201cModified Version\u201d refers to any derivative made by adding to, deleting, or substituting \u2013 in part or in whole \u2013 any of the components of the Original Version, by changing formats or by porting the Font Software to a new environment.

\u201cAuthor\u201d refers to any designer, engineer, programmer, technical writer or other person who contributed to the Font Software.

PERMISSION & CONDITIONS

Permission is hereby granted, free of charge, to any person obtaining a copy of the Font Software, to use, study, copy, merge, embed, modify, redistribute, and sell modified and unmodified copies of the Font Software, subject to the following conditions:

1) Neither the Font Software nor any of its individual components, in Original or Modified Versions, may be sold by itself.

2) Original or Modified Versions of the Font Software may be bundled, redistributed and/or sold with any software, provided that each copy contains the above copyright notice and this license. These can be included either as stand-alone text files, human-readable headers or in the appropriate machine-readable metadata fields within text or binary files as long as those fields can be easily viewed by the user.

3) No Modified Version of the Font Software may use the Reserved Font Name(s) unless explicit written permission is granted by the corresponding Copyright Holder. This restriction only applies to the primary font name as presented to the users.

4) The name(s) of the Copyright Holder(s) or the Author(s) of the Font Software shall not be used to promote, endorse or advertise any Modified Version, except to acknowledge the contribution(s) of the Copyright Holder(s) and the Author(s) or with their explicit written permission.

5) The Font Software, modified or unmodified, in part or in whole, must be distributed entirely under this license, and must not be distributed under any other license. The requirement for fonts to remain under this license does not apply to any document created using the Font Software.

TERMINATION

This license becomes null and void if any of the above conditions are not met.

DISCLAIMER

THE FONT SOFTWARE IS PROVIDED \u201cAS IS\u201d, WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO ANY WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT OF COPYRIGHT, PATENT, TRADEMARK, OR OTHER RIGHT. IN NO EVENT SHALL THE COPYRIGHT HOLDER BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, INCLUDING ANY GENERAL, SPECIAL, INDIRECT, INCIDENTAL, OR CONSEQUENTIAL DAMAGES, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF THE USE OR INABILITY TO USE THE FONT SOFTWARE OR FROM OTHER DEALINGS IN THE FONT SOFTWARE."""

LICENSE_HEADER = (
    '%s\n\n'
    'This Font Software is licensed under the SIL Open Font License, Version 1.1.\n'
    'This license is copied below, and is also available with a FAQ at:\n'
    '%s\n\n' % (COPYRIGHT, LICENSE_URL)
)
OFL_TEXT = LICENSE_HEADER + OFL_BODY + '\n'

# ----------------------------------------------------------------------
# Glyph extraction
# ----------------------------------------------------------------------

def extract_glyph(rom, glyph_index):
    """Extract a 12x12 2bpp glyph. Returns uint8 array of values 0-3."""
    off = FONT_BASE + glyph_index * GLYPH_SIZE
    data = rom[off:off + GLYPH_SIZE]
    g = np.zeros((GRID, GRID), dtype=np.uint8)
    for i, byte in enumerate(data):
        row = i // 3
        col = (i % 3) * 4
        g[row, col + 0] = (byte >> 6) & 3
        g[row, col + 1] = (byte >> 4) & 3
        g[row, col + 2] = (byte >> 2) & 3
        g[row, col + 3] = byte & 3
    return g

# ----------------------------------------------------------------------
# Character map: glyph index -> Unicode codepoint
# (verified by exact template matching against in-game rendered text,
#  script decoding, and shape analysis)
# ----------------------------------------------------------------------
GLYPH_TO_UNICODE = {
    0: 0x0020,  # space
    1: 0x0030, 2: 0x0031, 3: 0x0032, 4: 0x0033, 5: 0x0034,
    6: 0x0035, 7: 0x0036, 8: 0x0037, 9: 0x0038, 10: 0x0039,
    11: 0x0021,  # !
    12: 0x0023,  # #
    13: 0x0025,  # %
    14: 0x0026,  # &
    15: 0x0028,  # (
    16: 0x0029,  # )
    17: 0x002B,  # +
    18: 0x002D,  # -
    19: 0x002E,  # .
    20: 0x002F,  # /
    21: 0x003A,  # :
    22: 0x003C,  # <
    23: 0x003D,  # =
    24: 0x003E,  # >
    25: 0x003F,  # ?
    26: 0x0040,  # @
    **{27 + i: 0x0041 + i for i in range(26)},   # A-Z
    53: 0x005B,  # [
    54: 0x005D,  # ]
    55: 0x005F,  # _
    **{56 + i: 0x0061 + i for i in range(26)},   # a-z
    82: 0x007E,  # ~
    83: 0x2026,  # …
    84: 0x2190,  # ←
    85: 0x25CB,  # ○
    86: 0x2605,  # ★
    87: 0x002C,  # ,
    88: 0x2022,  # •
    89: 0x0027,  # '
    # 90-95 = CJK bracket pair set, identified by the font author via the
    # glyph identification sheet (round 1): corner brackets and lenticular
    # brackets, each as an opening/closing pair at adjacent indices.
    90: 0x300C,  # 「 left corner bracket
    91: 0x300D,  # 」 right corner bracket
    92: 0x300E,  # 『 left white corner bracket
    93: 0x300F,  # 』 right white corner bracket
    94: 0x3010,  # 【 left black lenticular bracket
    95: 0x3011,  # 】 right black lenticular bracket
    96: 0x00C0, 97: 0x00C1, 98: 0x00C2, 99: 0x00C3,
    100: 0x00C4, 101: 0x00C5, 102: 0x00C6, 103: 0x00C7,
    104: 0x00C8, 105: 0x00C9, 106: 0x00CA, 107: 0x00CB,
    108: 0x00CC, 109: 0x00CD, 110: 0x00CE, 111: 0x00CF,
    112: 0x00D1, 113: 0x00D2, 114: 0x00D3, 115: 0x00D4,
    116: 0x00D5, 117: 0x00D6, 118: 0x00D9, 119: 0x00DA,
    120: 0x00DB, 121: 0x00DC, 122: 0x00DF,        # ß
    123: 0x00E0, 124: 0x00E1, 125: 0x00E2, 126: 0x00E3,
    127: 0x00E4,  # ä (verified)
    128: 0x00E5, 129: 0x00E6, 130: 0x00E7, 131: 0x00E8,
    132: 0x00E9, 133: 0x00EA, 134: 0x00EB, 135: 0x00EC,
    136: 0x00ED, 137: 0x00EE, 138: 0x00EF, 139: 0x00F1,
    140: 0x00F2, 141: 0x00F3, 142: 0x00F4, 143: 0x00F5,
    # 143 = õ (tilde-shaped accent, matches ã/ñ) and 144 = ö (umlaut-shaped
    # accent, matches verified ä/ü).  The game's own charset table lists
    # them in Latin-1 order (ò ó ô õ ö ù) and German script uses byte 0xA0
    # (= glyph 144) in "können", "König" -- an earlier mapping had them
    # swapped.
    144: 0x00F6, 145: 0x00F9, 146: 0x00FA, 147: 0x00FB,
    148: 0x00FC,  # ü (verified)
    149: 0x00FD,
    # 150 = ¿ inverted question mark (dot on top + hook below; script uses
    # byte 0xA6 as "¿" in Spanish: "¿Qué?", "¿Eh?"; the game's charset table
    # lists it right after ¡).  It was previously mis-mapped as ÿ -- this
    # font has no ÿ glyph at all.
    150: 0x00BF,
    151: 0x0152,  # Œ
    152: 0x0153,  # œ
    153: 0x00A1,  # ¡ (inverted exclamation)
    154: 0x003B,  # ; (semicolon)
    155: 0x201C,  # “ left double quote
    156: 0x00B0,  # ° degree
    157: 0x002A,  # * asterisk
    158: 0x201D,  # ” right double quote (script: closes "Liga de Guerreros”)
    # 159 = ‘ left single quote: the script uses byte 0xAF as an OPENING
    # quote ("Tómalo como un ‘no pierdas la esperanza""), so the previous
    # mapping to ’ (a closing mark) was wrong.
    159: 0x2018,  # ‘ left single quote
    160: 0x00AA,  # ª feminine ordinal indicator (identified via glyph sheet, round 2)
    # 161 = ’ right single quote / apostrophe: the script uses byte 0xB1 as
    # the apostrophe in the German contraction "stimmt’s?".  (Previously
    # mapped to ´ acute accent; the slanted-tick shape reads as a curly
    # apostrophe at this pixel size, and ’ completes the quote set
    # ' ‘ ’ “ ” " together with glyphs 89/159/155/158/163.)
    161: 0x2019,  # ’ right single quote (apostrophe)
    162: 0x0024,  # $ dollar sign (identified via glyph sheet, round 1; pixels show S-body + vertical bar)
    163: 0x0022,  # " double quote (confirmed via script: "Protokoll")
}

# Advance width overrides in pixels (measured from in-game rendered text).
# Default: rightmost lit column (fill or shadow) + 1.
ADVANCE_OVERRIDES = {
    0: 4,    # space
    39: 11,  # M (measured 11 px in-game)
}

# ----------------------------------------------------------------------
# Outline tracing
# ----------------------------------------------------------------------

def trace_contours(grid):
    """Trace the outlines of an ink grid.

    grid: 2D bool array [row][col]; True = ink.
    Returns a list of contours; each contour is a list of (x, y) points in
    grid-corner coordinates (pixel (col,row) covers [col,col+1]x[row,row+1]).

    Every boundary edge is directed so that ink stays on the right while
    walking (grid coords, y down).  This yields outer contours clockwise
    and counters counter-clockwise once converted to y-up font space.
    At corner-touching (diagonal) junctions the walk prefers a LEFT turn,
    which joins diagonally touching pixels into a single outline
    (8-connectivity) — this font is full of diagonal strokes.
    """
    H, W = grid.shape

    def ink(x, y):
        return 0 <= x < W and 0 <= y < H and bool(grid[y, x])

    out = defaultdict(list)

    def add(p, q):
        out[p].append(q)

    for y in range(H):
        for x in range(W):
            if not grid[y, x]:
                continue
            if not ink(x, y - 1):
                add((x, y), (x + 1, y))            # north edge, eastward
            if not ink(x + 1, y):
                add((x + 1, y), (x + 1, y + 1))    # east edge, southward
            if not ink(x, y + 1):
                add((x + 1, y + 1), (x, y + 1))    # south edge, westward
            if not ink(x - 1, y):
                add((x, y + 1), (x, y))            # west edge, northward

    used = set()
    contours = []
    for start in list(out.keys()):
        for first in out[start]:
            if (start, first) in used:
                continue
            contour = [start]
            prev, cur = start, first
            while True:
                used.add((prev, cur))
                contour.append(cur)
                if cur == start:
                    break
                cands = [e for e in out.get(cur, []) if (cur, e) not in used]
                if not cands:
                    break  # open chain (should not happen for pixel regions)
                if len(cands) > 1:
                    in_dir = (cur[0] - prev[0], cur[1] - prev[1])

                    def turn_rank(e, in_dir=in_dir, cur=cur):
                        d = (e[0] - cur[0], e[1] - cur[1])
                        cross = in_dir[0] * d[1] - in_dir[1] * d[0]
                        dot = in_dir[0] * d[0] + in_dir[1] * d[1]
                        if cross < 0:
                            return 0    # left turn: join diagonals
                        if cross == 0 and dot > 0:
                            return 1    # straight
                        if cross > 0:
                            return 2    # right turn
                        return 3        # back
                    cands.sort(key=turn_rank)
                prev, cur = cur, cands[0]
            if len(contour) > 1 and contour[-1] == contour[0]:
                contour.pop()
            if len(contour) >= 3:
                contours.append(contour)
    return contours


def grid_to_font_points(contour):
    """Convert grid-corner points to font units (y up, baseline at y=0)."""
    return [(x * PX, (BASELINE_ROW - y) * PX) for (x, y) in contour]


def remove_collinear(pts):
    """Remove points that lie on a straight axis-aligned run."""
    pts = list(pts)
    changed = True
    while changed and len(pts) > 3:
        changed = False
        n = len(pts)
        for i in range(n):
            a, b, c = pts[(i - 1) % n], pts[i], pts[(i + 1) % n]
            if (a[0] == b[0] == c[0]) or (a[1] == b[1] == c[1]):
                pts.pop(i)
                changed = True
                break
    return pts


def signed_area(pts):
    s = 0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return s / 2.0


def glyph_contours(grid):
    """Trace a glyph grid and return font-space contours with correct
    winding (outer contours clockwise = negative signed area, counters
    counter-clockwise)."""
    contours = []
    for c in trace_contours(grid):
        pts = remove_collinear(grid_to_font_points(c))
        if len(pts) >= 3:
            contours.append(pts)
    if not contours:
        return []
    # Winding safeguard: the largest contour is always an outer boundary;
    # it must be clockwise (negative area) in y-up font space.  If it is
    # not, reverse every contour (relative winding stays consistent).
    largest = max(contours, key=lambda p: abs(signed_area(p)))
    if signed_area(largest) > 0:
        contours = [list(reversed(p)) for p in contours]
    return contours


def build_glyph(contours):
    pen = TTGlyphPen(None)
    for pts in contours:
        pen.moveTo(pts[0])
        for pt in pts[1:]:
            pen.lineTo(pt)
        pen.closePath()
    return pen.glyph()


def make_notdef_grid():
    """Pixel-style hollow box for .notdef, on the same 12x12 grid."""
    g = np.zeros((GRID, GRID), dtype=bool)
    g[0, 1:9] = True        # top wall
    g[9, 1:9] = True        # bottom wall
    g[1:9, 1] = True        # left wall
    g[1:9, 8] = True        # right wall
    return g

# ----------------------------------------------------------------------
# Metrics
# ----------------------------------------------------------------------

def compute_metrics(glyph_full, glyph_ink, glyph_index):
    """Return (advance, lsb) in font units.

    Advance keeps the game's layout: rightmost lit column of the FULL
    glyph (fill + shadow, as laid out in the game) + 1 px, with measured
    overrides.  LSB is the leftmost fill column.
    """
    cols = np.where(glyph_full.any(axis=0))[0]
    adv_px = int(cols[-1]) + 1 if len(cols) else 0
    if glyph_index in ADVANCE_OVERRIDES:
        adv_px = ADVANCE_OVERRIDES[glyph_index]
    ink_cols = np.where(glyph_ink.any(axis=0))[0]
    lsb_px = int(ink_cols[0]) if len(ink_cols) else 0
    return adv_px * PX, lsb_px * PX

# ----------------------------------------------------------------------
# Build
# ----------------------------------------------------------------------

def glyph_name(cp):
    """Adobe Glyph List name when available, else uniXXXX."""
    return agl.UV2AGL.get(cp, 'uni%04X' % cp)


def build(rom_path, out_path, write_ofl_txt=None):
    with open(rom_path, 'rb') as f:
        rom = f.read()

    family = FAMILY
    variant = 'Regular'
    ps_name = 'DarkDragonSerif-Regular'

    # ---- extract glyphs -------------------------------------------------
    glyphs = {}   # cp -> (glyph_index, full_grid, ink_grid)
    for gi, cp in GLYPH_TO_UNICODE.items():
        g = extract_glyph(rom, gi)
        full = (g == 1) | (g == 2)   # fill + shadow: used for advance widths
        ink = (g == 1)               # fill only: the glyph shapes in the TTF
        glyphs[cp] = (gi, full, ink)

    codepoints = sorted(glyphs.keys())
    names = {cp: glyph_name(cp) for cp in codepoints}
    # ensure uniqueness (AGL names are unique per codepoint; fallbacks too)
    assert len(set(names.values())) == len(names)

    glyph_order = ['.notdef'] + [names[cp] for cp in codepoints]

    # Deterministic builds: pin the head timestamps unless the caller
    # set SOURCE_DATE_EPOCH (fontTools honours it in timestampNow()).
    os.environ.setdefault('SOURCE_DATE_EPOCH', BUILD_EPOCH)

    fb = FontBuilder(UNITS_PER_EM, isTTF=True)
    fb.setupGlyphOrder(glyph_order)
    fb.setupCharacterMap({cp: names[cp] for cp in codepoints})

    # ---- glyf + hmtx ----------------------------------------------------
    glyf = {}
    metrics = {}

    nd_contours = glyph_contours(make_notdef_grid())
    glyf['.notdef'] = build_glyph(nd_contours)
    metrics['.notdef'] = (1000, 100)

    total_contours = len(nd_contours)
    for cp in codepoints:
        gi, full, ink = glyphs[cp]
        contours = glyph_contours(ink)
        total_contours += len(contours)
        name = names[cp]
        glyf[name] = build_glyph(contours)
        metrics[name] = compute_metrics(full, ink, gi)

    fb.setupGlyf(glyf)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=ASCENT, descent=DESCENT, lineGap=LINE_GAP)

    # ---- OS/2 ------------------------------------------------------------
    fb.setupOS2(
        version=4,
        xAvgCharWidth=int(np.mean([m[0] for m in metrics.values()])),
        usWeightClass=400,
        usWidthClass=5,
        fsType=0,                       # installable embedding (OFL)
        ySubscriptXSize=700, ySubscriptYSize=700,
        ySubscriptXOffset=0, ySubscriptYOffset=100,
        ySuperscriptXSize=700, ySuperscriptYSize=700,
        ySuperscriptXOffset=0, ySuperscriptYOffset=350,
        yStrikeoutSize=50, yStrikeoutPosition=300,
        sFamilyClass=0,
        usWinAscent=ASCENT, usWinDescent=-DESCENT,
        sxHeight=X_HEIGHT, sCapHeight=CAP_HEIGHT,
        usBreakChar=0x20,
        usMaxContext=1,
        sTypoAscender=ASCENT, sTypoDescender=DESCENT, sTypoLineGap=LINE_GAP,
        fsSelection=0x40 | 0x80,        # REGULAR | USE_TYPO_METRICS
        achVendID=VENDOR,
    )

    fb.setupPost()
    fb.setupMaxp()
    if hasattr(fb, 'setupHead'):
        fb.setupHead(lowestRecPPEM=GRID, flags=0x0001, macStyle=0)

    font = fb.font

    # ---- name table ------------------------------------------------------
    fb.setupNameTable({})   # create empty name table
    name = font['name']
    full_name = family
    records = [
        (0, COPYRIGHT),
        (1, family),
        (2, 'Regular'),
        (3, '%s;%s' % (ps_name, VERSION)),
        (4, full_name),
        (5, 'Version %s' % VERSION),
        (6, ps_name),
        (9, 'Dark Dragon Serif project'),
        (13, OFL_TEXT),          # full OFL 1.1 text (Windows record only)
        (14, LICENSE_URL),
        (16, FAMILY),            # typographic family
        (17, variant),           # typographic subfamily
    ]
    for nid, value in records:
        # Windows Unicode BMP record
        name.setName(value, nid, 3, 1, 0x409)
        # Macintosh record for short ASCII-safe entries
        if nid != 13:
            try:
                name.setName(value, nid, 1, 0, 0)
            except Exception:
                pass

    # ---- OS/2 finishing --------------------------------------------------
    os2 = font['OS/2']
    os2.usFirstCharIndex = min(codepoints)
    os2.usLastCharIndex = max(codepoints)
    try:
        os2.panose.bFamilyType = 2      # Latin Text
    except Exception:
        pass
    for meth in ('recalcUnicodeRanges', 'recalcCodePageRanges'):
        try:
            getattr(os2, meth)(font)
        except Exception:
            pass

    # ---- gasp: crisp pixels, no anti-aliasing, no gridfitting ------------
    # Behavior 0x0000 = neither GASP_GRIDFIT nor GASP_DOGRAY.  fontTools
    # writes this as gasp version 0, which is valid for these two flags.
    gasp = newTable('gasp')
    gasp.gaspRange = {0xFFFF: 0x0000}
    font['gasp'] = gasp

    # ---- prep: minimal no-op pre-program --------------------------------
    # FreeType falls back to its *auto-hinter* when a TrueType font has no
    # 'fpgm' table and a 'prep' table of 7 bytes or less (ftobjs.c:
    # "font_program_size == 0 && cvt_program_size <= 7" => autohint).
    # The auto-hinter grid-fits the outlines and can move points by whole
    # pixels (it shifted the U+00D9 accent down by 1 px at 12 ppem).
    # An 8-byte 'prep' table marks the font as hinted so renderers use the
    # exact outline coordinates instead.  The program is a harmless no-op:
    # SVTCA[y] / SVTCA[x] only point the freedom/projection vectors along
    # the axes, which changes nothing (no stack, CVT or storage access).
    from fontTools.ttLib.tables import ttProgram
    prep = newTable('prep')
    prog = ttProgram.Program()
    prog.fromBytecode(bytes([0x00, 0x01] * 4))   # SVTCA[y], SVTCA[x] x4
    prep.program = prog
    font['prep'] = prep

    # ---- post: keep glyph names (format 2) --------------------------------
    try:
        font['post'].formatType = 2.0
    except Exception:
        pass

    # ---- recalculate derived metrics --------------------------------------
    for tag in ('hhea', 'maxp', 'head'):
        try:
            font[tag].recalc(font)
        except Exception:
            pass
    # keep our intended vertical metrics after recalc
    font['hhea'].ascent = ASCENT
    font['hhea'].descent = DESCENT
    font['hhea'].lineGap = LINE_GAP

    # setupHead/recalc can reset these — force our values
    head = font['head']
    head.unitsPerEm = UNITS_PER_EM
    head.lowestRecPPEM = GRID
    head.flags = 0x0001          # baseline at y=0
    head.macStyle = 0
    from fontTools.misc.timeTools import timestampNow
    head.created = timestampNow()
    head.modified = timestampNow()

    # unhinted font: no hinting resources
    maxp = font['maxp']
    maxp.maxZones = 1
    maxp.maxTwilightPoints = 0
    maxp.maxStorage = 0
    maxp.maxFunctionDefs = 0
    maxp.maxInstructionDefs = 0
    maxp.maxStackElements = 0
    maxp.maxSizeOfInstructions = 0

    fb.save(out_path)

    if write_ofl_txt:
        with open(write_ofl_txt, 'w', encoding='utf-8') as f:
            f.write(OFL_TEXT)

    print('Saved %s' % out_path)
    print('  family: %s / style: %s' % (family, variant))
    print('  glyphs: %d (+ .notdef), codepoints: %d' % (len(glyph_order), len(codepoints)))
    print('  total contours: %d' % total_contours)
    print('  unitsPerEm: %d, pixel: %d units, ascent %d / descent %d / lineGap %d'
          % (UNITS_PER_EM, PX, ASCENT, DESCENT, LINE_GAP))
    return total_contours


def main():
    rom_path = sys.argv[1] if len(sys.argv) > 1 else \
        'Shining Force - Resurrection of the Dark Dragon (E) (M5).gba'
    out_path = sys.argv[2] if len(sys.argv) > 2 else 'DarkDragonSerif-Regular.ttf'
    ofl_txt = sys.argv[3] if len(sys.argv) > 3 else None
    build(rom_path, out_path, ofl_txt)


if __name__ == '__main__':
    main()
