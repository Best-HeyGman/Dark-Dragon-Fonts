import os
import sys, gzip
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import build_mono_ttf as B
import freetype

ROM = sys.argv[1] if len(sys.argv) > 1 else 'Shining Force - Resurrection of the Dark Dragon (E) (M5).gba'
STATE = sys.argv[2] if len(sys.argv) > 2 else 'Shining Force - Resurrection of the Dark Dragon (E) (M5).gba.state'
TTF = sys.argv[3] if len(sys.argv) > 3 else 'DarkDragonMono-Regular.ttf'
rom = open(ROM, 'rb').read()
state = gzip.open(STATE, 'rb').read()

VRAM_OFF = 0x1000
vram = state[VRAM_OFF:VRAM_OFF+0x18000]  # 96KB GBA VRAM

def rom_mask(g):
    # fill mask (palette index 1) with outline fallback, via the builder
    m = B.extract_tile(rom, g)
    return [[1 if m[r][c] else 0 for c in range(8)] for r in range(8)]

def vram_tile_mask(idx):
    # BG0 charbase 2 -> tile data at VRAM + 0x8000, 4bpp, 32 bytes/tile.
    # Ground truth = the tile's FILL pixels (index 1; the red highlighted
    # row uses index 11 for its fill after the runtime 1->11 remap), with
    # outline (index 3) fallback, matching the builder's convention.
    off = 0x8000 + idx*32
    data = vram[off:off+32]
    fill = [[1 if (((data[r*4+c//2] >> ((c%2)*4)) & 0xF) in (1, 11)) else 0
             for c in range(8)] for r in range(8)]
    if any(any(row) for row in fill):
        return fill
    return [[1 if (((data[r*4+c//2] >> ((c%2)*4)) & 0xF) == 3) else 0
             for c in range(8)] for r in range(8)]

# BG0 screenbase 28 -> tilemap at VRAM + 28*0x800 = VRAM + 0xE000
SM = 0xE000
gi2cp = B.GLYPH_TO_UNICODE
cp_of = {gi: cp for gi, cp in gi2cp.items()}

face = freetype.Face(TTF)
face.set_pixel_sizes(0, 8)

def render_cp(cp):
    face.load_char(chr(cp), freetype.FT_LOAD_RENDER | freetype.FT_LOAD_TARGET_MONO)
    bmp = face.glyph.bitmap
    gl = face.glyph
    canvas = [[0]*8 for _ in range(8)]
    for r in range(bmp.rows):
        for c in range(bmp.width):
            byte = bmp.buffer[r*bmp.pitch + c//8]
            if (byte >> (7 - (c % 8))) & 1:
                y = 7 - gl.bitmap_top + r
                x = gl.bitmap_left + c
                if 0 <= y < 8 and 0 <= x < 8:
                    canvas[y][x] = 1
    return canvas

checked = 0
vram_rom_mismatch = 0
ttf_diffs = 0
skipped = 0
chars = []

def rom_tile_bytes(g):
    off = B.FONT_BASE + g * B.TILE_SIZE
    return rom[off:off + B.TILE_SIZE]

def unswap_highlight(data):
    """Undo the runtime 1->11 fill remap of the red highlight row."""
    out = bytearray()
    for byte in data:
        lo, hi = byte & 0xF, (byte >> 4) & 0xF
        if lo == 0xB:
            lo = 1
        if hi == 0xB:
            hi = 1
        out.append(lo | (hi << 4))
    return bytes(out)

# Byte-exact ROM tile lookup (after un-swapping the highlight remap).
# Runtime copies of font tiles (red highlight row, the space tile at
# VRAM 255) match their source glyph byte-for-byte; frame/panel
# graphics (VRAM 216-223, 254, ...) match nothing and are skipped.
rom_tiles = {}
for g in range(160):
    rom_tiles.setdefault(rom_tile_bytes(g), []).append(g)

def identify_runtime_copy(idx):
    """Recover the source glyph of a runtime-copied font tile."""
    off = 0x8000 + idx * B.TILE_SIZE
    matches = rom_tiles.get(unswap_highlight(vram[off:off + B.TILE_SIZE]))
    if matches and len(matches) == 1:
        return matches[0]
    return None

for ty in range(20):
    for tx in range(30):
        e = vram[SM + (ty*32+tx)*2] | (vram[SM + (ty*32+tx)*2 + 1] << 8)
        idx = e & 0x3FF
        hflip = (e >> 10) & 1
        vflip = (e >> 11) & 1
        if hflip or vflip:
            skipped += 1
            continue
        if 2 <= idx <= 159:
            gi = idx
            vm = vram_tile_mask(idx)
            rm = rom_mask(idx)
            if vm != rm:
                vram_rom_mismatch += 1
                continue
        elif 160 < idx < 600:
            # runtime copy of a font tile (e.g. red highlight row,
            # space tile at VRAM 255): recover the source glyph
            gi = identify_runtime_copy(idx)
            if gi is None:
                skipped += 1
                continue
            vm = vram_tile_mask(idx)
        else:
            skipped += 1
            continue
        cp = cp_of.get(gi)
        if cp is None:
            skipped += 1
            continue
        canvas = render_cp(cp)
        d = sum(1 for r in range(8) for c in range(8) if canvas[r][c] != vm[r][c])
        ttf_diffs += d
        checked += 1
        chars.append(chr(cp) if 32 <= cp < 127 else 'U+%04X' % cp)

print('screen tiles checked: %d (skipped %d non-text/flipped)' % (checked, skipped))
print('VRAM-vs-ROM tile mismatches: %d' % vram_rom_mismatch)
print('TTF render pixel diffs vs screen: %d' % ttf_diffs)
print('screen text: %s' % ''.join(chars))
