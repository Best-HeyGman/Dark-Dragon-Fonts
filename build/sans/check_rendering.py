#!/usr/bin/env python3
"""
FreeType render check for DarkDragonSans-Regular.ttf.

Renders every mapped glyph with FreeType (monospace hinting, mono target)
at 8/16/24/32 px and compares the result pixel-for-pixel against the
ROM tile blown up by the integer scale factor.  This complements
verify_sans_ttf.py (which checks the outlines with its own rasterizer):
here the *actual renderer* must reproduce the original pixels.

Usage: python3 check_rendering.py <rom> <ttf>
Exit code 0 = pixel-exact at all sizes.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_sans_ttf as B
import freetype

ROM = sys.argv[1] if len(sys.argv) > 1 else \
    'Shining Force - Resurrection of the Dark Dragon (E) (M5).gba'
TTF = sys.argv[2] if len(sys.argv) > 2 else 'DarkDragonSans-Regular.ttf'
rom = open(ROM, 'rb').read()


def rom_mask(code):
    m = B.extract_tile(rom, code)
    return [[1 if m[r][c] else 0 for c in range(8)] for r in range(8)]


face = freetype.Face(TTF)

total_diffs = 0
for size in (8, 16, 24, 32):
    scale = size // 8
    face.set_pixel_sizes(0, size)
    ascent_px = round(700 * size / 800)   # baseline row in the cell
    diffs = 0
    checked = 0
    for code in range(0x20, 0xE0):
        cp = B.code_to_unicode(code)
        if cp is None or cp == 0x20:      # space: all-background tile
            continue
        want = rom_mask(code)
        if not any(any(row) for row in want):
            continue                      # empty tiles have no glyph
        face.load_char(chr(cp), freetype.FT_LOAD_RENDER | freetype.FT_LOAD_TARGET_MONO)
        bmp = face.glyph.bitmap
        gl = face.glyph
        canvas = [[0] * size for _ in range(size)]
        pitch = bmp.pitch
        for r in range(bmp.rows):
            for c in range(bmp.width):
                byte = bmp.buffer[r * pitch + c // 8]
                bit = (byte >> (7 - (c % 8))) & 1
                if bit:
                    y = ascent_px - gl.bitmap_top + r
                    x = gl.bitmap_left + c
                    if 0 <= y < size and 0 <= x < size:
                        canvas[y][x] = 1
        for r in range(8):
            for c in range(8):
                for dy in range(scale):
                    for dx in range(scale):
                        if canvas[r * scale + dy][c * scale + dx] != want[r][c]:
                            diffs += 1
        checked += 1
    print('size %2dpx: %d glyphs checked, %d pixel diffs' % (size, checked, diffs))
    total_diffs += diffs

print('TOTAL DIFFS:', total_diffs)
sys.exit(0 if total_diffs == 0 else 1)
