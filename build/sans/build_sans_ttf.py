#!/usr/bin/env python3
"""
Dark Dragon Sans — polished TTF builder
=======================================

Builds a clean, production-quality pixelated TTF from the small 8x8
monospaced sans-serif font of the GBA game "Shining Force: Resurrection
of the Dark Dragon" (font data at ROM offset 0x7A438).

What this font is (see README.md for the full investigation):
  * NOT a GBA BIOS/system font — the GBA BIOS contains no font at all.
  * It is the game's own UI font for plain-byte text: the debug/"Proc"
    menu, the credits/staff roll and demo text.  The game's dialogue uses
    a different, custom-encoded serif font.
  * Standard GBA tile format: 1bpp, 8 bytes per 8x8 tile, LSB-first
    (bit 0 = leftmost pixel), tile_index = char_code - 0x20.
  * The charset is JIS X 0201 (the Japanese 8-bit standard):
      - 0x5C is a YEN SIGN glyph (not a backslash),
      - 0x7E is an OVERLINE glyph (not a tilde),
      - 0xA5-0xDF are halfwidth katakana in gojuon order.
  * Monospace: the game positions text in tile coordinates and every
    character occupies exactly one 8x8 tile cell, so all advances are
    8 px (verified from the credits renderer's call sites).
  * Faithful quirk: capital I (0x49) and lowercase l (0x6C) have
    byte-identical tiles in the ROM — the game itself cannot
    distinguish them; the TTF keeps both mappings as-is.

The font is named "Dark Dragon Sans" — "Dark Dragon" after the game's
subtitle (same naming family as the Dark Dragon Serif dialogue font),
"Sans" because it is the game's sans-serif UI font: bold Gothic-style
8x8 letterforms without serifs, used for the debug menu, credits and
plain-text UI.  It is also monospaced in metrics: one 8x8 tile per
character, 8 px advance for every glyph.  Its charset is JIS X 0201
(yen sign, overline, halfwidth katakana).  Licensed under the SIL Open
Font License, Version 1.1 (full text embedded in the name table, ID 13,
and shipped as OFL.txt).

Font data format:
  ROM 0x7A438, 192 tiles x 8 bytes, 1bpp, 8x8 px, one byte per row,
  LSB-first.  tile_index = char_code - 0x20.
  Empty tiles: 0x20 (space), 0x60, 0x7F, 0x80-0xA4 (skipped, except
  space which keeps its advance).

Usage:
  python3 build_sans_ttf.py <rom> <out.ttf> [ofl.txt]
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
FONT_BASE = 0x7A438
TILE_SIZE = 8                   # bytes per tile (1bpp, 8 rows)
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

FAMILY = 'Dark Dragon Sans'
VERSION = '1.000'
YEAR = '2026'
BUILD_EPOCH = '1767225600'  # 2026-01-01T00:00:00Z; default SOURCE_DATE_EPOCH for deterministic builds
VENDOR = 'DDSN'
LICENSE_URL = 'https://openfontlicense.org'

COPYRIGHT = (
    'Font software (c) %s Dark Dragon Sans contributors. '
    'Glyph shapes digitized from the 8x8 JIS X 0201 debug/credits font '
    '(ROM offset 0x7A438) '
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

def extract_tile(rom, code):
    """Extract the 8x8 1bpp tile for a JIS X 0201 code.

    Returns a bool array [row][col]; bit 0 of each byte is the LEFTMOST
    pixel (LSB-first, standard GBA tile format).
    """
    off = FONT_BASE + (code - 0x20) * TILE_SIZE
    data = rom[off:off + TILE_SIZE]
    g = np.zeros((GRID, GRID), dtype=bool)
    for row, byte in enumerate(data):
        for col in range(GRID):
            g[row, col] = bool((byte >> col) & 1)
    return g

# ----------------------------------------------------------------------
# Character map: JIS X 0201 code -> Unicode codepoint
# Shape-honest mapping (the glyph shapes decide, not the ASCII names):
#   0x5C -> U+00A5  (the tile is unmistakably a yen sign: two bars+stem)
#   0x7E -> U+203E  (the tile is a wavy line at cap-top height: overline)
#   0xA5-0xDF -> halfwidth katakana U+FF65-U+FF9F (gojuon order verified
#                tile by tile; code c -> U+FF61 + (c - 0xA1))
# Empty tiles (0x60, 0x7F, 0x80-0xA4) get no glyph; space (0x20) keeps
# its advance.
# ----------------------------------------------------------------------

def code_to_unicode(c):
    if c == 0x5C:
        return 0x00A5   # YEN SIGN
    if c == 0x7E:
        return 0x203E   # OVERLINE
    if 0xA5 <= c <= 0xDF:
        return 0xFF61 + (c - 0xA1)   # halfwidth katakana
    if 0x20 <= c <= 0x7E:
        return c        # ASCII range of JIS X 0201
    return None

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
    ps_name = 'DarkDragonSans-Regular'

    # ---- extract glyphs -------------------------------------------------
    glyphs = {}   # cp -> (code, grid)
    skipped = []
    empty_codes = [c for c in range(0x20, 0xE0)
                   if not extract_tile(rom, c).any()]
    for code in range(0x20, 0xE0):
        cp = code_to_unicode(code)
        if cp is None:
            continue
        grid = extract_tile(rom, code)
        if not grid.any() and cp != 0x20:
            skipped.append(code)
            continue
        if cp in glyphs:
            raise SystemExit('duplicate codepoint U+%04X' % cp)
        glyphs[cp] = (code, grid)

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
        (9, 'Dark Dragon Sans project'),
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
    print('  empty tiles in font data: %s' % ' '.join('0x%02X' % c for c in empty_codes))
    print('  skipped (empty, no glyph): %s' % ' '.join('0x%02X' % c for c in skipped))
    print('  total contours: %d' % total_contours)
    print('  unitsPerEm: %d, pixel: %d units, ascent %d / descent %d / lineGap %d'
          % (UNITS_PER_EM, PX, ASCENT, DESCENT, LINE_GAP))
    print('  advance: %d units (monospace, one 8px tile per char)' % ADVANCE)
    return total_contours


def main():
    rom_path = sys.argv[1] if len(sys.argv) > 1 else \
        'Shining Force - Resurrection of the Dark Dragon (E) (M5).gba'
    out_path = sys.argv[2] if len(sys.argv) > 2 else 'DarkDragonSans-Regular.ttf'
    ofl_txt = sys.argv[3] if len(sys.argv) > 3 else None
    build(rom_path, out_path, ofl_txt)


if __name__ == '__main__':
    main()
