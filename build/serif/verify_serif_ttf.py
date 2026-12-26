#!/usr/bin/env python3
"""
Verify the Dark Dragon Serif TTFs against the original ROM font data.

Checks (for each font file given):
  1. GROUND TRUTH: every glyph's outlines, rasterized at the native
     12 px grid (pixel-center sampling, nonzero winding), must reproduce
     the ROM pixel grids bit-for-bit:
       - Regular / Shadow base glyphs  vs. fill pixels (value 1)
       - Shadow '<glyph>.fill' layers  vs. fill pixels (value 1)
       - Shadow '<glyph>.shadow' layers vs. shadow pixels (value 2)
  2. Metrics: advances/LSBs match the builder's layout rules, vertical
     metrics as designed (upm 1200, ascent 1000, descent -200, gap 200).
  3. Structure: required tables, name records, cmap coverage; for the
     color fonts also COLR v0 layer records (paint order shadow -> fill,
     valid palette indices, layer glyphs not in cmap) and CPAL colors.

Usage: python3 verify_serif_ttf.py <rom> <font.ttf> [more.ttf ...]
Exit code 0 = all checks passed.
"""

import os
import sys

import numpy as np
from fontTools.ttLib import TTFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_serif_ttf as B  # extraction, mapping, metrics rules

GRID = B.GRID               # 12
PX = B.PX                   # 100
BASELINE_ROW = B.BASELINE_ROW  # 10

PALETTES = {
    'DarkDragonSerif-Shadow.ttf': ((232, 232, 232), (32, 32, 32)),
    'DarkDragonSerif-Shadow-Inverted.ttf': ((32, 32, 32), (160, 160, 160)),
}


def rasterize(contours):
    """Sample glyph outlines at every pixel center of the 12x12 grid."""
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


def check_font(rom, path, failures):
    fname = os.path.basename(path)
    font = TTFont(path)
    cmap = font.getBestCmap()
    hmtx = font['hmtx']
    is_color = 'COLR' in font

    # ---- codepoint coverage ------------------------------------------------
    expected_cps = set(B.GLYPH_TO_UNICODE.values())
    if set(cmap.keys()) != expected_cps:
        missing = expected_cps - set(cmap.keys())
        extra = set(cmap.keys()) - expected_cps
        failures.append('%s: cmap mismatch (missing %s, extra %s)'
                        % (fname, sorted(missing), sorted(extra)))

    # ---- ground truth + metrics ---------------------------------------------
    n_checked = 0
    for gi, cp in sorted(B.GLYPH_TO_UNICODE.items()):
        g = B.extract_glyph(rom, gi)
        full = (g == 1) | (g == 2)
        fill = (g == 1)
        shadow = (g == 2)
        if cp not in cmap:
            continue
        name = cmap[cp]
        exp_adv, exp_lsb = B.compute_metrics(full, fill, gi)

        # base glyph vs fill pixels
        got = rasterize(glyph_contours(font, name))
        n_checked += 1
        if not np.array_equal(got, fill):
            failures.append('%s: U+%04X base glyph differs from ROM fill (%d px)'
                            % (fname, cp, int((got != fill).sum())))
        adv, lsb = hmtx[name]
        if (adv, lsb) != (exp_adv, exp_lsb):
            failures.append('%s: U+%04X metrics (%d,%d) != expected (%d,%d)'
                            % (fname, cp, adv, lsb, exp_adv, exp_lsb))

        # color font layers
        if is_color:
            for kind, mask in (('fill', fill), ('shadow', shadow)):
                lname = name + '.' + kind
                if not mask.any():
                    if lname in font.getGlyphOrder():
                        failures.append('%s: U+%04X has unexpected .%s layer'
                                        % (fname, cp, kind))
                    continue
                if lname not in font.getGlyphOrder():
                    failures.append('%s: U+%04X missing .%s layer'
                                    % (fname, cp, kind))
                    continue
                got = rasterize(glyph_contours(font, lname))
                if not np.array_equal(got, mask):
                    failures.append('%s: U+%04X .%s layer differs from ROM (%d px)'
                                    % (fname, cp, kind, int((got != mask).sum())))
                if hmtx[lname][0] != exp_adv:
                    failures.append('%s: U+%04X .%s advance %d != %d'
                                    % (fname, cp, kind, hmtx[lname][0], exp_adv))

    # ---- vertical metrics -----------------------------------------------------
    head, hhea, os2 = font['head'], font['hhea'], font['OS/2']
    if head.unitsPerEm != B.UNITS_PER_EM:
        failures.append('%s: unitsPerEm %d' % (fname, head.unitsPerEm))
    if (hhea.ascent, hhea.descent, hhea.lineGap) != (B.ASCENT, B.DESCENT, B.LINE_GAP):
        failures.append('%s: hhea metrics wrong' % fname)
    if (os2.sTypoAscender, os2.sTypoDescender, os2.sTypoLineGap) != \
       (B.ASCENT, B.DESCENT, B.LINE_GAP):
        failures.append('%s: OS/2 typo metrics wrong' % fname)
    if (os2.sxHeight, os2.sCapHeight) != (B.X_HEIGHT, B.CAP_HEIGHT):
        failures.append('%s: OS/2 x-height/cap-height wrong' % fname)

    # ---- structure ------------------------------------------------------------
    for tag in ('glyf', 'cmap', 'head', 'hhea', 'hmtx', 'maxp', 'name',
                'OS/2', 'post', 'gasp', 'prep', 'loca'):
        if tag not in font:
            failures.append('%s: missing table %s' % (fname, tag))
    nt = font['name']
    for nid in (1, 2, 4, 6, 13, 16):
        if nt.getDebugName(nid) is None:
            failures.append('%s: missing name ID %d' % (fname, nid))

    # ---- COLR/CPAL ------------------------------------------------------------
    if is_color:
        expected = PALETTES.get(fname)
        colr = font['COLR']
        cpal = font['CPAL']
        if colr.version != 0:
            failures.append('%s: COLR version %d != 0' % (fname, colr.version))
        # CPAL colors (entry 0 = fill, entry 1 = shadow)
        if expected:
            pal = cpal.palettes[0]
            got = [(c.red, c.green, c.blue) for c in pal]
            if got != [expected[0], expected[1]]:
                failures.append('%s: CPAL colors %s != %s'
                                % (fname, got, [expected[0], expected[1]]))
        # layer records
        glyph_order = set(font.getGlyphOrder())
        layers = colr.ColorLayers
        items = layers.items() if hasattr(layers, 'items') else []
        n_color = 0
        for base, layer_list in items:
            n_color += 1
            if base not in cmap.values():
                failures.append('%s: COLR base %r not in cmap' % (fname, base))
            kinds = []
            for rec in layer_list:
                lname = rec.name if hasattr(rec, 'name') else rec[0]
                cid = rec.colorID if hasattr(rec, 'colorID') else rec[1]
                if lname not in glyph_order:
                    failures.append('%s: COLR layer %r missing from glyf'
                                    % (fname, lname))
                if lname in cmap.values():
                    failures.append('%s: COLR layer %r leaked into cmap'
                                    % (fname, lname))
                if not (0 <= cid < len(cpal.palettes[0])):
                    failures.append('%s: COLR layer %r bad palette index %d'
                                    % (fname, lname, cid))
                kinds.append(lname.rsplit('.', 1)[-1])
            if kinds != ['shadow', 'fill'] and kinds != ['fill'] and kinds != ['shadow']:
                failures.append('%s: COLR base %r unexpected layer order %s'
                                % (fname, base, kinds))
            if kinds == ['fill', 'shadow']:
                failures.append('%s: COLR base %r paints fill before shadow'
                                % (fname, base))
        if n_color == 0:
            failures.append('%s: COLR has no color glyphs' % fname)

    print('%s: %d base glyphs checked, color=%s, family=%r'
          % (fname, n_checked, is_color, nt.getDebugName(1)))


def main():
    rom_path = sys.argv[1]
    rom = open(rom_path, 'rb').read()
    failures = []
    for path in sys.argv[2:]:
        check_font(rom, path, failures)
    if failures:
        print('\nFAIL (%d problems):' % len(failures))
        for f in failures[:40]:
            print('  - ' + f)
        sys.exit(1)
    print('\nALL CHECKS PASSED')


if __name__ == '__main__':
    main()
