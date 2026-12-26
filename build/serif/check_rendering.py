#!/usr/bin/env python3
"""
FreeType render check for the Dark Dragon Serif TTFs.

Renders every mapped base glyph with FreeType (mono target) at
12/24/36/48 px and compares the result pixel-for-pixel against the
ROM fill mask (pixel value 1) blown up by the integer scale factor.
For the color fonts (Shadow / Shadow-Inverted) the *base* glyph
outlines are checked — they are the fill-only fallback shapes that
renderers without COLR support display.

The comparison honours the proportional metrics: each glyph is rendered
into a canvas of its advance width, and the expected mask is the ROM
fill grid truncated to that width (advances never exceed the 12 px
cell; the shadow column is covered by the advance as in the game).

Usage: python3 check_rendering.py <rom> <font.ttf> [more.ttf ...]
Exit code 0 = pixel-exact at all sizes for every font given.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_serif_ttf as B
import freetype

ROM = sys.argv[1]
rom = open(ROM, 'rb').read()

GRID = B.GRID                 # 12
SIZES = (12, 24, 36, 48)


def rom_fill_mask(gi):
    g = B.extract_glyph(rom, gi)
    fill = (g == 1)
    return [[1 if fill[r][c] else 0 for c in range(GRID)] for r in range(GRID)]


total_diffs = 0
for path in sys.argv[2:]:
    fname = os.path.basename(path)
    face = freetype.Face(path)
    from fontTools.ttLib import TTFont
    cmap = TTFont(path).getBestCmap()
    hmtx = TTFont(path)['hmtx']

    for size in SIZES:
        scale = size // GRID
        face.set_pixel_sizes(0, size)
        ascent_px = round(B.ASCENT * size / B.UNITS_PER_EM)  # baseline row
        diffs = 0
        checked = 0
        for gi, cp in sorted(B.GLYPH_TO_UNICODE.items()):
            if cp == 0x20 or cp not in cmap:
                continue                      # space: empty fill mask
            want = rom_fill_mask(gi)
            if not any(any(row) for row in want):
                continue
            name = cmap[cp]
            adv_px = round(hmtx[name][0] * size / B.UNITS_PER_EM)
            face.load_char(chr(cp), freetype.FT_LOAD_RENDER | freetype.FT_LOAD_TARGET_MONO)
            bmp = face.glyph.bitmap
            gl = face.glyph
            canvas = [[0] * adv_px for _ in range(size)]
            pitch = bmp.pitch
            for r in range(bmp.rows):
                for c in range(bmp.width):
                    byte = bmp.buffer[r * pitch + c // 8]
                    bit = (byte >> (7 - (c % 8))) & 1
                    if bit:
                        y = ascent_px - gl.bitmap_top + r
                        x = gl.bitmap_left + c
                        if 0 <= y < size and 0 <= x < adv_px:
                            canvas[y][x] = 1
            for r in range(GRID):
                for c in range(min(GRID, adv_px // scale)):
                    for dy in range(scale):
                        for dx in range(scale):
                            if canvas[r * scale + dy][c * scale + dx] != want[r][c]:
                                diffs += 1
            checked += 1
        print('%s size %2dpx: %d glyphs checked, %d pixel diffs'
              % (fname, size, checked, diffs))
        total_diffs += diffs

print('TOTAL DIFFS:', total_diffs)
sys.exit(0 if total_diffs == 0 else 1)
