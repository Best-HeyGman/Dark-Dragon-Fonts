import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_mono_ttf as B
import freetype

ROM = sys.argv[1] if len(sys.argv) > 1 else 'Shining Force - Resurrection of the Dark Dragon (E) (M5).gba'
TTF = sys.argv[2] if len(sys.argv) > 2 else 'DarkDragonMono-Regular.ttf'
rom = open(ROM, 'rb').read()

def rom_mask(g):
    # fill mask (palette index 1) with outline fallback, via the builder
    m = B.extract_tile(rom, g)
    return [[1 if m[r][c] else 0 for c in range(8)] for r in range(8)]

face = freetype.Face(TTF)

total_diffs = 0
for size in (8, 16, 24, 32):
    scale = size // 8
    face.set_pixel_sizes(0, size)
    ascent_px = round(700 * size / 800)   # baseline row in the cell
    diffs = 0
    checked = 0
    for gi, cp in sorted(B.GLYPH_TO_UNICODE.items()):
        if gi == 1:  # space: all-background tile
            continue
        want = rom_mask(gi)
        face.load_char(chr(cp), freetype.FT_LOAD_RENDER | freetype.FT_LOAD_TARGET_MONO)
        bmp = face.glyph.bitmap
        gl = face.glyph
        # build canvas of size x size
        canvas = [[0]*size for _ in range(size)]
        pitch = bmp.pitch
        for r in range(bmp.rows):
            for c in range(bmp.width):
                byte = bmp.buffer[r*pitch + c//8]
                bit = (byte >> (7 - (c % 8))) & 1
                if bit:
                    y = ascent_px - gl.bitmap_top + r
                    x = gl.bitmap_left + c
                    if 0 <= y < size and 0 <= x < size:
                        canvas[y][x] = 1
        # compare against blowup of ROM mask
        for r in range(8):
            for c in range(8):
                for dy in range(scale):
                    for dx in range(scale):
                        if canvas[r*scale+dy][c*scale+dx] != want[r][c]:
                            diffs += 1
        checked += 1
    print('size %2dpx: %d glyphs checked, %d pixel diffs' % (size, checked, diffs))
    total_diffs += diffs

print('TOTAL DIFFS:', total_diffs)
