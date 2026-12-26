#!/usr/bin/env python3
"""Regenerate a shadow-variant preview PNG.

Pillow's embedded_color compositing of COLR v0 fonts is buggy (it paints
the first layer's geometry with the last layer's color), so this script
composites the two COLR layers manually, exactly per the COLR v0 spec:

  1. render the shadow layer glyphs  -> paint with the shadow color
  2. render the fill layer glyphs    -> paint with the fill color (on top)

The layer outlines are exercised through Pillow by saving temporary
cmap-remapped copies of the font (each COLR layer exposed as normal
glyphs) -- monochrome rendering in Pillow is exact.

If the game ROM is found, the composited output is additionally asserted
pixel-equal against an image simulated directly from the ROM glyph data.

Usage:  python3 make_preview.py [palette] [rom]
  palette : 'game' (default) or 'inverted' -- see PALETTES in
            build_shadow_color_ttf.py
  rom     : default ../Shining Force - Resurrection of the Dark Dragon (E) (M5).gba
"""
import os
import sys
import tempfile

import numpy as np
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_serif_ttf as B
import build_shadow_color_ttf as S

ROM_DEFAULT = 'Shining Force - Resurrection of the Dark Dragon (E) (M5).gba'

PANEL = (24, 24, 32)
TEXT = (220, 220, 220)
DIM = (150, 150, 150)

S_UPSCALE = 3          # preview upscale factor
LINE_PITCH = 14        # px, as in the game

# Set from the palette config in main(); used by render/simulate helpers.
FILL = None
SHADOW = None
BG = None


def make_layer_fonts(ttf_path):
    """Temporary copies of the font with each COLR layer as normal glyphs.

    Returns {kind: (font, covered_codepoints)}.
    """
    tmp = tempfile.mkdtemp(prefix='ddshadow_')
    fonts = {}
    for kind in ('fill', 'shadow'):
        f2 = TTFont(ttf_path)
        gorder = set(f2.getGlyphOrder())
        covered = set()
        for table in f2['cmap'].tables:
            new = {}
            for cp, name in table.cmap.items():
                lname = name + '.' + kind
                if lname in gorder:
                    new[cp] = lname
                    covered.add(cp)
            table.cmap = new
        p = os.path.join(tmp, 'layer_%s.ttf' % kind)
        f2.save(p)
        fonts[kind] = (ImageFont.truetype(p, 12), covered)
    return fonts


def blit_mask(img, mask, offset, x0, y0, color):
    """Blit a Pillow mask into img; grid (0,0) lands at (x0, y0)."""
    ox, oy = offset
    w, h = mask.size
    if not w or not h:
        return
    arr = np.array(mask).reshape(h, w)
    px = img.load()
    W, H = img.size
    for m in range(h):
        for c in range(w):
            if arr[m, c] > 127:
                x, y = x0 + ox + c, y0 + oy + m
                if 0 <= x < W and 0 <= y < H:
                    px[x, y] = color


def render_line(img, fonts, advances, text, x0, y0):
    """Composite one text line per COLR spec: shadow first, fill on top."""
    x = x0
    for ch in text:
        cp = ord(ch)
        for kind, color in (('shadow', SHADOW), ('fill', FILL)):
            font, covered = fonts[kind]
            if cp in covered:
                mask, offset = font.getmask2(ch)
                blit_mask(img, mask, offset, x, y0, color)
        x += advances.get(cp, 4)


def simulate_line(img, rom, advances, text, x0, y0):
    """Expected image, simulated directly from the ROM glyph data."""
    gi_of_cp = {cp: gi for gi, cp in B.GLYPH_TO_UNICODE.items()}
    px = img.load()
    W, H = img.size
    x = x0
    for ch in text:
        cp = ord(ch)
        gi = gi_of_cp.get(cp)
        if gi is not None:
            g = B.extract_glyph(rom, gi)
            for r in range(12):
                for c in range(12):
                    v = g[r, c]
                    if v == 2:
                        col = SHADOW
                    elif v == 1:
                        col = FILL
                    else:
                        continue
                    X, Y = x + c, y0 + r
                    if 0 <= X < W and 0 <= Y < H:
                        px[X, Y] = col
        x += advances.get(cp, 4)


def hexstr(rgb):
    return '#%02X%02X%02X' % rgb


def main():
    global FILL, SHADOW, BG
    palette = sys.argv[1] if len(sys.argv) > 1 else 'game'
    if palette not in S.PALETTES:
        sys.exit('unknown palette %r (choose from: %s)'
                 % (palette, ', '.join(sorted(S.PALETTES))))
    cfg = S.PALETTES[palette]
    FILL, SHADOW, BG = cfg['fill'], cfg['shadow'], cfg['background']

    rom_path = sys.argv[2] if len(sys.argv) > 2 else ROM_DEFAULT
    rom = open(rom_path, 'rb').read() if os.path.exists(rom_path) else None

    ttf_path = os.path.join(HERE, '..', '..', cfg['default_out'])
    out_path = os.path.join(HERE, cfg['default_preview'])

    f = TTFont(ttf_path)
    advances = {}
    for gi, cp in B.GLYPH_TO_UNICODE.items():
        name = B.glyph_name(cp)
        advances[cp] = f['hmtx'].metrics[name][0] // B.PX

    fonts = make_layer_fonts(ttf_path)

    lines = [
        "hinterliessen wir insgeheim",
        "eine Macht mit der F\u00e4higkeit,",
        "das Siegel zu sch\u00fctzen. \u00c4\u00d6\u00dc\u00df",
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
        "abcdefghijklmnopqrstuvwxyz 0123456789",
    ]

    # ---- panel 1: sample text on the palette's background ----------------
    pad = 6
    probe = ImageDraw.Draw(Image.new('RGB', (8, 8)))
    w1 = max(int(probe.textlength(ln, font=ImageFont.truetype(ttf_path, 12)))
             for ln in lines) + pad * 2 + 8
    h1 = pad * 2 + LINE_PITCH * len(lines) + 4
    p1 = Image.new('RGB', (w1, h1), BG)
    y = pad
    for ln in lines:
        render_line(p1, fonts, advances, ln, pad, y)
        y += LINE_PITCH

    # ---- self-check: composite must equal the ROM-simulated image --------
    if rom is not None:
        ref = Image.new('RGB', (w1, h1), BG)
        y = pad
        for ln in lines:
            simulate_line(ref, rom, advances, ln, pad, y)
            y += LINE_PITCH
        a, b = np.array(p1), np.array(ref)
        diff = int((a != b).any(axis=2).sum())
        print('self-check vs ROM simulation: diff pixels =', diff)
        assert diff == 0, 'composite does not match ROM simulation!'
    else:
        print('ROM not found, skipping self-check')

    # ---- panel 2: full charset, two colors on the palette background -----
    cps = sorted(B.GLYPH_TO_UNICODE.values())
    cols, cell_w, cell_h = 16, 14, 16
    rows = (len(cps) + cols - 1) // cols
    w2 = pad * 2 + cols * cell_w
    h2 = pad * 2 + rows * cell_h + 4
    p2 = Image.new('RGB', (w2, h2), BG)
    for i, cp in enumerate(cps):
        r, c = divmod(i, cols)
        render_line(p2, fonts, advances, chr(cp), pad + c * cell_w, pad + r * cell_h)

    # ---- assemble ----------------------------------------------------------
    p1s = p1.resize((p1.width * S_UPSCALE, p1.height * S_UPSCALE), Image.NEAREST)
    p2s = p2.resize((p2.width * S_UPSCALE, p2.height * S_UPSCALE), Image.NEAREST)
    W = max(p1s.width, p2s.width) + 24
    H = 12 + 16 + 16 + 8 + p1s.height + 12 + p2s.height + 12 + 30
    img = Image.new('RGB', (W, H), PANEL)
    d = ImageDraw.Draw(img)
    y = 12
    d.text((12, y), 'Dark Dragon Serif Shadow (%s) - COLR v0 color font' % palette, fill=TEXT)
    y += 16
    d.text((12, y), 'fill %s + shadow %s on %s - render at 12/24/36 px'
           % (hexstr(FILL), hexstr(SHADOW),
              'the game blue' if palette == 'game' else 'white'), fill=DIM)
    y += 24
    img.paste(p1s, (12, y))
    y += p1s.height + 12
    img.paste(p2s, (12, y))
    y += p2s.height + 12
    d.text((12, y), 'Renderers without COLR support show the clean fill-only fallback shapes.',
           fill=DIM)
    y += 14
    d.text((12, y), 'Note: Pillow embedded_color mis-composites COLR v0; this preview was', fill=DIM)
    y += 14
    d.text((12, y), 'composited manually per the COLR v0 spec (shadow layer, then fill layer).', fill=DIM)
    img.save(out_path)
    print('saved', out_path, img.size)


main()
