#!/usr/bin/env python3
"""
Verify DarkDragonMono-Regular.ttf against the original ROM font data.

Checks:
  1. GROUND TRUTH: every mapped glyph's outlines, rasterized at the
     native 8 px grid (pixel-center sampling, nonzero winding), must
     reproduce the ROM tile's FILL mask (palette index 1, the white
     letter strokes — the same convention as the Dark Dragon Serif
     builder) bit-for-bit.
  2. Metrics: monospace advance (800 units) for every glyph, vertical
     metrics as designed (upm 800, ascent 700, descent -100, gap 0).
  3. Structure: required tables, name records, cmap coverage.

Usage: python3 verify_mono_ttf.py <rom> <ttf>
Exit code 0 = all checks passed.
"""

import os
import sys

import numpy as np
from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_mono_ttf as B  # extraction, mapping, metrics rules

GRID = B.GRID                # 8
PX = B.PX                    # 100
BASELINE_ROW = B.BASELINE_ROW  # 7
ADVANCE = B.ADVANCE          # 800


def rasterize(contours):
    """Sample glyph outlines at every pixel center of the 8x8 grid."""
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


def glyph_contours(font, name):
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


def main():
    rom_path, ttf_path = sys.argv[1], sys.argv[2]
    rom = open(rom_path, 'rb').read()
    font = TTFont(ttf_path)
    cmap = font.getBestCmap()
    hmtx = font['hmtx']
    failures = []

    # ---- 1. ground truth -------------------------------------------------
    checked = 0
    for gi, cp in sorted(B.GLYPH_TO_UNICODE.items()):
        tile = B.extract_tile(rom, gi)
        if not tile.any() and cp != 0x0020:
            if cp in cmap:
                failures.append('glyph %d (U+%04X): empty tile but has glyph' % (gi, cp))
            continue
        if cp not in cmap:
            failures.append('glyph %d (U+%04X): missing from cmap' % (gi, cp))
            continue
        name = cmap[cp]
        got = rasterize(glyph_contours(font, name))
        checked += 1
        if not np.array_equal(got, tile):
            failures.append('glyph %d (U+%04X, %s): %d px differ'
                            % (gi, cp, name, int((got != tile).sum())))
    print('ground truth: %d glyphs compared against ROM tiles' % checked)

    # ---- 2. metrics --------------------------------------------------------
    for cp, name in cmap.items():
        adv, lsb = hmtx[name]
        if adv != ADVANCE:
            failures.append('%s: advance %d != %d' % (name, adv, ADVANCE))
    head, hhea, os2 = font['head'], font['hhea'], font['OS/2']
    if head.unitsPerEm != 800:
        failures.append('unitsPerEm %d != 800' % head.unitsPerEm)
    if (hhea.ascent, hhea.descent, hhea.lineGap) != (700, -100, 0):
        failures.append('hhea metrics wrong')
    if (os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap) != (700, -100, 0):
        failures.append('OS/2 typo metrics wrong')
    if (os2.sxHeight, os2.sCapHeight) != (500, 700):
        failures.append('OS/2 x-height/cap-height wrong')
    print('metrics: upm=%d ascent=%d descent=%d lineGap=%d, all advances=%d'
          % (head.unitsPerEm, hhea.ascent, hhea.descent, hhea.lineGap, ADVANCE))

    # ---- 3. structure ------------------------------------------------------
    for tag in ('glyf', 'cmap', 'head', 'hhea', 'hmtx', 'maxp', 'name',
                'OS/2', 'post', 'gasp', 'prep', 'loca'):
        if tag not in font:
            failures.append('missing table %s' % tag)
    nt = font['name']
    for nid, what in ((1, 'family'), (2, 'subfamily'), (4, 'full name'),
                      (6, 'postscript name'), (13, 'license'), (16, 'typo family')):
        if nt.getDebugName(nid) is None:
            failures.append('missing name ID %d (%s)' % (nid, what))
    print('structure: tables %s' % ' '.join(sorted(font.keys())))
    print('name: family=%r style=%r ps=%r' % (
        nt.getDebugName(1), nt.getDebugName(2), nt.getDebugName(6)))
    print('cmap: %d codepoints, U+%04X..U+%04X'
          % (len(cmap), min(cmap), max(cmap)))

    if failures:
        print('\nFAIL (%d problems):' % len(failures))
        for f in failures[:40]:
            print('  - ' + f)
        sys.exit(1)
    print('\nALL CHECKS PASSED')


if __name__ == '__main__':
    main()
