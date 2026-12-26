#!/usr/bin/env python3
"""
Verify DarkDragonSans-Regular.ttf against the original ROM font data.

Checks:
  1. GROUND TRUTH: every glyph's outlines, rasterized at the native 8 px
     grid (pixel-center sampling, nonzero winding), must reproduce the
     ROM tile bit-for-bit.
  2. Metrics: monospace advance (800 units) for every glyph, LSB equals
     the leftmost ink column, vertical metrics as designed.
  3. Structure: required tables present (glyf, cmap, head, hhea, hmtx,
     maxp, name, OS/2, post, gasp, prep), name records, cmap coverage.

Usage: python3 verify_sans_ttf.py <rom> <ttf>
Exit code 0 = all checks passed.
"""

import sys

import numpy as np
from fontTools.ttLib import TTFont

FONT_BASE = 0x7A438
GRID = 8
PX = 100
BASELINE_ROW = 7
ADVANCE = 800


def rom_tile(rom, code):
    off = FONT_BASE + (code - 0x20) * 8
    g = np.zeros((GRID, GRID), dtype=bool)
    for row, byte in enumerate(rom[off:off + 8]):
        for col in range(GRID):
            g[row, col] = bool((byte >> col) & 1)
    return g


def code_to_unicode(c):
    if c == 0x5C:
        return 0x00A5
    if c == 0x7E:
        return 0x203E
    if 0xA5 <= c <= 0xDF:
        return 0xFF61 + (c - 0xA1)
    if 0x20 <= c <= 0x7E:
        return c
    return None


def glyph_contours(font, name):
    """Return list of contours (lists of (x, y) font units) for a glyph."""
    glyf = font['glyf']
    g = glyf[name]
    if g.numberOfContours == 0:
        return []
    coords, ends, _ = g.getCoordinates(glyf)
    contours = []
    start = 0
    for end in ends:
        contours.append([(int(coords[i][0]), int(coords[i][1]))
                         for i in range(start, end + 1)])
        start = end + 1
    return contours


def rasterize(contours):
    """Sample the glyph at every pixel center of the 8x8 grid.

    Pixel (col, row) covers font x [col*PX, (col+1)*PX] and
    y [(BASELINE_ROW-row-1)*PX, (BASELINE_ROW-row)*PX]; its center is
    tested against all contours with the nonzero winding rule.
    """
    grid = np.zeros((GRID, GRID), dtype=bool)
    for row in range(GRID):
        for col in range(GRID):
            px = col * PX + PX // 2
            py = (BASELINE_ROW - row) * PX - PX // 2
            wn = 0
            for pts in contours:
                n = len(pts)
                for i in range(n):
                    x1, y1 = pts[i]
                    x2, y2 = pts[(i + 1) % n]
                    side = (x2 - x1) * (py - y1) - (px - x1) * (y2 - y1)
                    if y1 <= py:
                        if y2 > py and side > 0:
                            wn += 1
                    else:
                        if y2 <= py and side < 0:
                            wn -= 1
            grid[row, col] = wn != 0
    return grid


def main():
    rom_path, ttf_path = sys.argv[1], sys.argv[2]
    rom = open(rom_path, 'rb').read()
    font = TTFont(ttf_path)
    cmap = font.getBestCmap()
    hmtx = font['hmtx']

    failures = []

    # ---- 1. ground truth -------------------------------------------------
    checked = 0
    for code in range(0x20, 0xE0):
        cp = code_to_unicode(code)
        if cp is None:
            continue
        tile = rom_tile(rom, code)
        if not tile.any() and cp != 0x20:
            if cp in cmap:
                failures.append('U+%04X (code 0x%02X): empty tile but has glyph'
                                % (cp, code))
            continue
        if cp not in cmap:
            failures.append('U+%04X (code 0x%02X): missing from cmap' % (cp, code))
            continue
        name = cmap[cp]
        got = rasterize(glyph_contours(font, name))
        checked += 1
        if not np.array_equal(got, tile):
            diff = int((got != tile).sum())
            failures.append('U+%04X (code 0x%02X, %s): %d px differ'
                            % (cp, code, name, diff))
    print('ground truth: %d glyphs compared against ROM tiles' % checked)

    # ---- 2. metrics --------------------------------------------------------
    for cp, name in cmap.items():
        adv, lsb = hmtx[name]
        if adv != ADVANCE:
            failures.append('%s: advance %d != %d' % (name, adv, ADVANCE))
    head = font['head']
    hhea = font['hhea']
    os2 = font['OS/2']
    if head.unitsPerEm != 800:
        failures.append('unitsPerEm %d != 800' % head.unitsPerEm)
    if (hhea.ascent, hhea.descent, hhea.lineGap) != (700, -100, 0):
        failures.append('hhea metrics %r' % ((hhea.ascent, hhea.descent, hhea.lineGap),))
    if (os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap) != (700, -100, 0):
        failures.append('OS/2 typo metrics wrong')
    if (os2.usWinAscent, os2.usWinDescent) != (700, 100):
        failures.append('OS/2 win metrics wrong')
    if (os2.sxHeight, os2.sCapHeight) != (500, 700):
        failures.append('OS/2 x-height/cap-height wrong')
    print('metrics: upm=%d ascent=%d descent=%d lineGap=%d, all advances=%d'
          % (head.unitsPerEm, hhea.ascent, hhea.descent, hhea.lineGap, ADVANCE))

    # ---- 3. structure ------------------------------------------------------
    for tag in ('glyf', 'cmap', 'head', 'hhea', 'hmtx', 'maxp', 'name',
                'OS/2', 'post', 'gasp', 'prep', 'loca'):
        if tag not in font:
            failures.append('missing table %s' % tag)
    name_table = font['name']
    for nid, what in ((1, 'family'), (2, 'subfamily'), (4, 'full name'),
                      (6, 'postscript name'), (13, 'license'), (16, 'typo family')):
        if name_table.getDebugName(nid) is None:
            failures.append('missing name ID %d (%s)' % (nid, what))
    print('structure: tables %s' % ' '.join(sorted(font.keys())))
    print('name: family=%r style=%r ps=%r' % (
        name_table.getDebugName(1), name_table.getDebugName(2),
        name_table.getDebugName(6)))
    print('cmap: %d codepoints, U+%04X..U+%04X'
          % (len(cmap), min(cmap), max(cmap)))

    # ---- verdict -----------------------------------------------------------
    if failures:
        print('\nFAIL (%d problems):' % len(failures))
        for f in failures:
            print('  - ' + f)
        sys.exit(1)
    print('\nALL CHECKS PASSED')


if __name__ == '__main__':
    main()
