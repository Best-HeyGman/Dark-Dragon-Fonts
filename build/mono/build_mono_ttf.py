#!/usr/bin/env python3
"""
Dark Dragon Mono — polished TTF builder
=======================================

Builds a clean, production-quality pixelated TTF from the bold outlined
8x8 sans-serif menu font of the GBA game "Shining Force: Resurrection of
the Dark Dragon" (font data at ROM offset 0x77630C).

What this font is (see README.md for the full investigation):
  * The game's menu/status-screen font: character lists, class names
    ("Zauberer", "Ritter"), item menus, headers ("NAME", "RANG", "LV",
    "EF") — found via the mGBA savestate VRAM and confirmed against an
    in-game screenshot.
  * 4bpp tiles, 32 bytes per 8x8 tile, one byte = two pixels (low nibble
    first).  Palette indices: 9 = background green, 1 = white fill,
    3 = gray outline, 11 = red (highlighted rows, generated at runtime
    by remapping index 1 -> 11).
  * The TTF shape is the union of fill + outline (all non-background
    pixels), i.e. the exact silhouette seen in-game.
  * Monospace: one 8x8 tile per character, 8 px advance for every glyph
    (verified from the screen tilemap).
  * Encoding: the text byte IS the glyph index (verified by disassembling
    the renderer: default case computes font_base + code*32, and by
    decoding live EWRAM strings, e.g. "Schütze" = 2E 3B 40 95 4C 52 3D
    with 0x95 = 149 = ü).
  * The ROM block at 0x77630C holds 276 tiles; glyphs 0-159 are the text
    font (glyph 87 is a star icon), tiles 160-275 are menu graphics
    (frames, buttons) and are not part of this font.

The font is named "Dark Dragon Mono" — "Dark Dragon" after the game's
subtitle, "Mono" because the font is monospaced: one 8x8 tile per
character, 8 px advance for every glyph, and the game lays out its
menus and status panels in fixed columns.  Sibling of Dark Dragon
Serif and Dark Dragon Sans.  Licensed under the
SIL Open Font License, Version 1.1 (full text embedded in the name
table, ID 13, and shipped as OFL.txt).

Usage:
  python3 build_mono_ttf.py <rom> <out.ttf> [ofl.txt]
    ofl.txt : optional path to write the SIL OFL 1.1 license text to.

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
FONT_BASE = 0x77630C
TILE_SIZE = 32                  # bytes per tile (4bpp, 8 rows x 4 bytes)
NUM_GLYPHS = 276                # tiles in the ROM block (0-159 = text font)
GRID = 8                        # glyph cell is 8x8 pixels
PX = 100                        # font units per pixel
UNITS_PER_EM = 800
BASELINE_ROW = 7                # grid row whose TOP edge sits on the baseline
ASCENT = 700                    # 7 px above baseline (caps rows 0-6)
DESCENT = -100                  # 1 px below baseline (descender row 7)
LINE_GAP = 0                    # -> 8 px line pitch (1 tile per line)
X_HEIGHT = 500                  # 5 px (x-height rows 2-6)
CAP_HEIGHT = 700                # 7 px (caps rows 0-6)
ADVANCE = 800                   # monospace: every char = one 8 px tile

FAMILY = 'Dark Dragon Mono'
VERSION = '1.000'
YEAR = '2026'
BUILD_EPOCH = '1767225600'  # 2026-01-01T00:00:00Z; default SOURCE_DATE_EPOCH for deterministic builds
VENDOR = 'DDMO'
LICENSE_URL = 'https://openfontlicense.org'

COPYRIGHT = (
    'Font software (c) %s Dark Dragon Mono contributors. '
    'Glyph shapes digitized from the 8x8 menu font (ROM offset 0x77630C) '
    "of the GBA game 'Shining Force: Resurrection of the Dark Dragon' "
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

def extract_tile(rom, glyph_index):
    """Extract the 8x8 4bpp tile for a glyph index.

    Returns a bool array [row][col]; True = glyph ink.  The TTF glyph
    shapes are the tile's FILL pixels (palette index 1, the white letter
    strokes) — the same convention as the Dark Dragon Serif builder
    ("fill only: the glyph shapes in the TTF").  The gray outline
    (index 3) is a game-side rendering effect that makes the text
    readable on the green panels; it is not part of the letterform and
    is not included.  Tiles with no fill pixels at all fall back to
    their full visible silhouette (any palette index except the
    background indices 0 and 9): this covers the golden star icon
    (glyph 87), whose tile is drawn with its own icon palette
    (indices 7/8/D/E on background 9) instead of the text palette.
    The tile stores one byte per two pixels, low nibble
    first; indices 9/0 = background green.
    """
    off = FONT_BASE + glyph_index * TILE_SIZE
    data = rom[off:off + TILE_SIZE]
    fill = np.zeros((GRID, GRID), dtype=bool)
    silhouette = np.zeros((GRID, GRID), dtype=bool)
    for row in range(GRID):
        for col in range(GRID):
            byte = data[row * 4 + col // 2]
            nib = (byte >> ((col % 2) * 4)) & 0xF
            if nib == 1:
                fill[row, col] = True
            if nib not in (0, 9):
                silhouette[row, col] = True
    if fill.any():
        return fill
    return silhouette  # icon tiles without text-fill (star, glyph 87)

# ----------------------------------------------------------------------
# Character map: glyph index -> Unicode codepoint
#
# The game's text encoding for this font is: byte = glyph index
# (verified by disassembling the renderer — default case computes
# font_base + code*32 — and by decoding live EWRAM menu strings such as
# "Balbaroy" = 1D 39 44 3A 39 4A 47 51 and "Schütze" = 2E 3B 40 95 4C 52 3D
# with 0x95 = 149 = ü).
#
# Confidence notes:
#  * space, digits, '-', A-Z, a-z, ü are confirmed against the actual
#    game screen (savestate VRAM tilemap) and EWRAM strings.
#  * Punctuation 12-27, 88, 90, 158 was confirmed by EXACT 32-byte tile
#    matches against a second, ASCII-indexed font in the ROM (0x76D37C;
#    its tiles 32-58 are plain ASCII, e.g. menu glyph 26 = its tile 59
#    = '?', glyph 27 = tile 60 = '@', glyph 86 = tile 279 = '○').
#  * Accented letters 97-155 were identified by mask-view (fill+outline)
#    shape analysis of every glyph, with accent marks calibrated on the
#    confirmed anchors: grave = "\" slope, acute = "/" slope,
#    circumflex = tent, tilde = zigzag, umlaut = two dots, ring = circle.
#    Example: glyph 145 = o + two-dot umlaut (mark pixel-identical to the
#    confirmed ü=149) => ö = U+00F6.  The acute/grave ordering within
#    each group follows the stroke slope; no in-game text uses them.
#  * Symbolic glyphs that could not be identified with confidence are
#    mapped to the Private Use Area U+E000..U+E006 (documented in
#    README.md); plausible-but-unprovable ones are marked best-effort.
#  * Tiles 160-275 of the ROM block are menu graphics (frames, buttons,
#    icons in orange/white UI colors), not text glyphs; they are not
#    included.  Glyph 0 is an all-zero tile and is skipped.
# ----------------------------------------------------------------------

PUA = 0xE000  # Private Use Area base for the 5 glyphs that remain
              # unidentified after the author's glyph identification
              # sheets (rounds 1+2): g24, g55, g87, g89, g157 -> E000-E004

GLYPH_TO_UNICODE = {
    1: 0x0020,                                    # space
    **{2 + i: 0x0030 + i for i in range(10)},     # 0-9
    # punctuation — exact 32-byte tile matches against the second,
    # ASCII-indexed font in the ROM (base 0x76D37C, "ra" indices):
    12: 0x0021,  # !  (ra33)
    13: 0x0023,  # #  (ra35)
    14: 0x0025,  # %  (ra37)
    15: 0x0026,  # &  (ra38)
    16: 0x0028,  # (  (ra40)
    17: 0x0029,  # )  (ra41)
    18: 0x002B,  # +  (ra43)
    19: 0x002D,  # -  (ra45; also confirmed on screen: "AUSG-I")
    20: 0x002E,  # .  (ra46)
    21: 0x002F,  # /  (ra47)
    22: 0x003A,  # :  (ra58)
    23: 0x0024,  # $ dollar sign (glyph sheet round 1; pixels: S-body + vertical bar)
    24: PUA + 0,       # unidentified (round 1: ª, round 2: no idea -> PUA)
    25: 0x002A,  # *  (ra42)
    26: 0x003F,  # ?  (ra59)
    27: 0x0040,  # @  (ra60)
    **{28 + i: 0x0041 + i for i in range(26)},   # A-Z (confirmed on screen)
    54: 0x003D,  # =
    55: PUA + 1,       # tiny bottom-left mark, unidentified (glyph sheet rounds 1+2: no idea)
    56: 0x005F,  # _
    **{57 + i: 0x0061 + i for i in range(26)},   # a-z (confirmed on screen)
    83: 0x007E,  # ~  tilde (confirmed via glyph sheet round 1)
    84: 0x2605,  # ★ black star (glyph sheet round 2: 'This is the star')
    85: 0x2192,  # → rightwards arrow (glyph sheet rounds 1+2: 'definitely the arrow';
                # note: pixels read as a centered cross, but the author confirms
                # it is used as an arrow in-game)
    86: 0x25CB,  # ○ circle (exact tile match ra279)
    87: PUA + 2,       # star-shaped icon, unidentified (round 1: ★, round 2: no idea -> PUA)
    88: 0x002C,  # ,  (ra44)
    89: PUA + 3,       # diamond dot, lower half (center row 5), unidentified (rounds 1+2: no idea)
    90: 0x0027,  # '  (ra39)
    91: 0x300C,  # 「 left corner bracket (glyph sheet round 1; pixels: top bar + left vertical)
    92: 0x300D,  # 」 right corner bracket (glyph sheet round 1; pixels: right vertical + bottom bar)
    93: 0x251C,  # ├ box drawings light vertical and right (confirmed via glyph sheet round 1)
    94: 0x2500,  # ─ box drawings light horizontal (confirmed via glyph sheet round 1)
    95: 0x253C,  # ┼ box drawings light vertical and horizontal (confirmed via glyph sheet round 1)
    96: 0x0060,  # ` grave accent (isolated mark, upper half)
    # Accented letters — identified by mask-view (fill+outline) shape
    # analysis of every glyph.  Accent marks calibrated on confirmed
    # anchors (ü=149 from EWRAM "Schütze", the I-group 109-112, Ñ=113):
    #   grave  = "\" slope (top-left to bottom-right)
    #   acute  = "/" slope (bottom-left to top-right)
    #   circumflex = tent (narrow top, wide bottom)
    #   tilde  = zigzag,  umlaut = two dots,  ring = circle
    97: 0x00C0,  # À
    98: 0x00C1,  # Á
    99: 0x00C2,  # Â
    100: 0x00C3, # Ã
    101: 0x00C4, # Ä
    102: 0x00C5, # Å
    103: 0x00C6, # Æ
    104: 0x00C7, # Ç
    105: 0x00C9, # É
    106: 0x00C8, # È
    107: 0x00CA, # Ê
    108: 0x1EBC, # Ẽ (E + tilde mark, pixel-identical to Ñ/Ã/Õ marks; confirmed via glyph sheet round 1)
    109: 0x00CC, # Ì
    110: 0x00CD, # Í
    111: 0x00CE, # Î
    112: 0x00CF, # Ï
    113: 0x00D1, # Ñ
    114: 0x00D2, # Ò
    115: 0x00D3, # Ó
    116: 0x00D4, # Ô
    117: 0x00D5, # Õ
    118: 0x00D6, # Ö
    119: 0x00D8, # Ø (slash through O)
    120: 0x00DA, # Ú
    121: 0x00DB, # Û
    122: 0x00DC, # Ü
    123: 0x00DF,  # ß latin small letter sharp s (germandbls) — author correction after
                 # round 1: the German scharfes S belongs at U+00DF, not U+1E9E (capital ẞ).
                 # Pixels: left stem + two bowls, ascender height, differs from the font's B.
    124: 0x00E0, # à
    125: 0x00E1, # á
    126: 0x00E2, # â
    127: 0x00E3, # ã
    128: 0x00E4, # ä
    129: 0x00E5, # å
    130: 0x00E6, # æ
    131: 0x00E7, # ç
    132: 0x00E8, # è
    133: 0x00E9, # é
    134: 0x00EA, # ê
    135: 0x00EB, # ë
    136: 0x00EC, # ì
    137: 0x00ED, # í
    138: 0x00EE, # î
    139: 0x00EF, # ï
    140: 0x00F1, # ñ
    141: 0x00F3, # ó
    142: 0x00F2, # ò
    143: 0x00F4, # ô
    144: 0x00F5, # õ
    145: 0x00F6, # ö  (umlaut mark pixel-identical to confirmed ü=149)
    146: 0x00F8, # ø (slash through o)
    147: 0x00FA,  # ú latin small letter u with acute (glyph sheet round 1; pixels: U-body +
                 # acute-slope mark — an earlier slashed-o note was wrong)
    148: 0x00FB, # û
    149: 0x00FC, # ü (CONFIRMED in EWRAM string "Schütze" = 2E 3B 40 95 4C 52 3D)
    150: 0x00FD, # ý (y body + acute mark)
    151: 0x00BF,  # ¿ inverted question mark (glyph sheet round 1; PROVEN: byte-exact 180°
                 # rotation of the confirmed ? glyph 26)
    152: 0x0152,  # Œ latin capital ligature OE (glyph sheet round 1; pixels: O + E joined)
    153: 0x0153,  # œ latin small ligature oe (glyph sheet round 1; x-height pair of g152)
    154: 0x00A1,  # ¡ inverted exclamation mark (glyph sheet round 1: '¡ or i'; PROVEN: byte-exact
                 # 180° rotation of the confirmed ! glyph 12; differs from the font's i)
    155: 0x003B,  # ; semicolon (glyph sheet round 1; pixels: dot on top + comma tail below)
    156: 0x00A8, # ¨ diaeresis
    157: PUA + 4, # diamond dot, upper half (center row 2), unidentified (rounds 1+2: no idea)
    158: 0x0022, # " (ra34)
    159: 0x201C, # “ left double quotation mark (glyph sheet round 1; two slanted marks at top)
}

# ----------------------------------------------------------------------
# Outline tracing (same machinery as the Dark Dragon Serif builder)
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
    (8-connectivity).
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
    """Pixel-style hollow box for .notdef, on the same 8x8 grid
    (spans the cap rows 0-6 above the baseline)."""
    g = np.zeros((GRID, GRID), dtype=bool)
    g[0, 1:7] = True        # top wall
    g[6, 1:7] = True        # bottom wall
    g[1:6, 1] = True        # left wall
    g[1:6, 6] = True        # right wall
    return g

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
    ps_name = 'DarkDragonMono-Regular'

    # ---- extract glyphs -------------------------------------------------
    glyphs = {}   # cp -> (glyph_index, grid)
    skipped = []
    for gi, cp in sorted(GLYPH_TO_UNICODE.items()):
        if gi >= NUM_GLYPHS:
            raise SystemExit('glyph index %d outside ROM block' % gi)
        grid = extract_tile(rom, gi)
        if not grid.any() and cp != 0x0020:   # keep space despite empty tile
            skipped.append(gi)
            continue
        if cp in glyphs:
            raise SystemExit('duplicate codepoint U+%04X' % cp)
        glyphs[cp] = (gi, grid)

    codepoints = sorted(glyphs.keys())
    names = {cp: glyph_name(cp) for cp in codepoints}
    assert len(set(names.values())) == len(names), 'glyph name collision'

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
    metrics['.notdef'] = (ADVANCE, PX)

    total_contours = len(nd_contours)
    for cp in codepoints:
        code, grid = glyphs[cp]
        contours = glyph_contours(grid)
        total_contours += len(contours)
        name = names[cp]
        glyf[name] = build_glyph(contours)
        ink_cols = np.where(grid.any(axis=0))[0]
        lsb = int(ink_cols[0]) * PX if len(ink_cols) else 0
        metrics[name] = (ADVANCE, lsb)   # monospace: one tile per char

    fb.setupGlyf(glyf)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=ASCENT, descent=DESCENT, lineGap=LINE_GAP)

    # ---- OS/2 ------------------------------------------------------------
    fb.setupOS2(
        version=4,
        xAvgCharWidth=ADVANCE,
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
    records = [
        (0, COPYRIGHT),
        (1, family),
        (2, 'Regular'),
        (3, '%s;%s' % (ps_name, VERSION)),
        (4, family),
        (5, 'Version %s' % VERSION),
        (6, ps_name),
        (9, 'Dark Dragon Mono project'),
        (13, OFL_TEXT),          # full OFL 1.1 text (Windows record only)
        (14, LICENSE_URL),
        (16, FAMILY),            # typographic family
        (17, variant),           # typographic subfamily
    ]
    for nid, value in records:
        name.setName(value, nid, 3, 1, 0x409)   # Windows Unicode BMP
        if nid != 13:
            try:
                name.setName(value, nid, 1, 0, 0)   # Macintosh (ASCII-safe)
            except Exception:
                pass

    # ---- OS/2 finishing --------------------------------------------------
    os2 = font['OS/2']
    os2.usFirstCharIndex = min(codepoints)
    os2.usLastCharIndex = max(codepoints)
    try:
        os2.panose.bFamilyType = 2      # Latin Text
        os2.panose.bSerifStyle = 11     # normal sans (no serifs)
        os2.panose.bWeight = 7           # bold (2 px strokes at 8 px)
        os2.panose.bProportion = 9       # monospaced
    except Exception:
        pass
    for meth in ('recalcUnicodeRanges', 'recalcCodePageRanges'):
        try:
            getattr(os2, meth)(font)
        except Exception:
            pass

    # ---- gasp: crisp pixels, no anti-aliasing, no gridfitting ------------
    gasp = newTable('gasp')
    gasp.gaspRange = {0xFFFF: 0x0000}
    font['gasp'] = gasp

    # ---- prep: minimal no-op pre-program --------------------------------
    # FreeType falls back to its *auto-hinter* when a TrueType font has no
    # 'fpgm' table and a 'prep' table of 7 bytes or less.  The auto-hinter
    # grid-fits the outlines and can move points by whole pixels.  An
    # 8-byte 'prep' table marks the font as hinted so renderers use the
    # exact outline coordinates instead.  The program is a harmless no-op:
    # SVTCA[y] / SVTCA[x] only point the freedom/projection vectors along
    # the axes, which changes nothing.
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
    font['hhea'].ascent = ASCENT
    font['hhea'].descent = DESCENT
    font['hhea'].lineGap = LINE_GAP

    head = font['head']
    head.unitsPerEm = UNITS_PER_EM
    head.lowestRecPPEM = GRID
    head.flags = 0x0001          # baseline at y=0
    head.macStyle = 0
    from fontTools.misc.timeTools import timestampNow
    head.created = timestampNow()
    head.modified = timestampNow()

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
    print('  skipped (empty tiles): %s' % ' '.join(str(c) for c in skipped))
    print('  total contours: %d' % total_contours)
    print('  unitsPerEm: %d, pixel: %d units, ascent %d / descent %d / lineGap %d'
          % (UNITS_PER_EM, PX, ASCENT, DESCENT, LINE_GAP))
    print('  advance: %d units (monospace, one 8px tile per char)' % ADVANCE)
    return total_contours


def main():
    rom_path = sys.argv[1] if len(sys.argv) > 1 else \
        'Shining Force - Resurrection of the Dark Dragon (E) (M5).gba'
    out_path = sys.argv[2] if len(sys.argv) > 2 else 'DarkDragonMono-Regular.ttf'
    ofl_txt = sys.argv[3] if len(sys.argv) > 3 else None
    build(rom_path, out_path, ofl_txt)


if __name__ == '__main__':
    main()
