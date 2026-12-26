#!/usr/bin/env python3
"""
Make the Dark Dragon Mono preview image (build/DarkDragonMono_preview.png).

Renders sample text with FreeType directly from DarkDragonMono-Regular.ttf
at several pixel sizes (8/16/24/32 px) and upscales with NEAREST so the
pixelated look stays crisp.  Requires: freetype-py, pillow, numpy.

Usage: python3 make_preview.py [ttf] [out.png]
"""

import os
import sys

import numpy as np
import freetype as ft
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TTF_DEFAULT = os.path.join(HERE, '..', '..', 'DarkDragonMono-Regular.ttf')
OUT_DEFAULT = os.path.join(HERE, 'DarkDragonMono_preview.png')


def render_line(face, text, px, color=(0, 0, 0), bg=(255, 255, 255)):
    """Render one line of text at `px` pixels; returns an RGB uint8 array.

    The font is monospace (advance = exactly `px` per char), so each
    character is drawn in its own px-wide cell, like the game's tile
    renderer.
    """
    face.set_char_size(px * 64)
    n = len(text)
    width = n * px + 2 * px          # 1 char padding on each side
    height = px * 2                  # ascent 7/8 + descent 1/8 + padding
    img = np.zeros((height, width, 3), dtype=np.uint8)
    img[:, :] = bg
    baseline = int(round(px * 7 / 8)) + px // 2   # ascent + half padding
    for i, ch in enumerate(text):
        face.load_char(ch, ft.FT_LOAD_RENDER)
        bmp = face.glyph.bitmap
        if bmp.rows == 0 or bmp.width == 0:
            continue
        buf = np.array(bmp.buffer, dtype=np.uint8).reshape(bmp.rows, bmp.pitch)
        left = face.glyph.bitmap_left
        top = face.glyph.bitmap_top
        x0 = i * px + px + left
        y0 = baseline - top
        for r in range(bmp.rows):
            for c in range(bmp.width):
                v = buf[r, c]
                if v == 0:
                    continue
                y = y0 + r
                x = x0 + c
                if 0 <= y < height and 0 <= x < width:
                    a = v / 255.0
                    img[y, x] = (img[y, x] * (1 - a) + np.array(color) * a).astype(np.uint8)
    return img


def upscale(img, factor):
    return np.repeat(np.repeat(img, factor, axis=0), factor, axis=1)


def vstack(images, gap=12, bg=(255, 255, 255)):
    w = max(im.shape[1] for im in images)
    h = sum(im.shape[0] for im in images) + gap * (len(images) - 1)
    out = np.zeros((h, w, 3), dtype=np.uint8)
    out[:, :] = bg
    y = 0
    for im in images:
        out[y:y + im.shape[0], :im.shape[1]] = im
        y += im.shape[0] + gap
    return out


def pad(img, left=16, right=16, top=12, bottom=12, bg=(255, 255, 255)):
    h, w = img.shape[:2]
    out = np.zeros((h + top + bottom, w + left + right, 3), dtype=np.uint8)
    out[:, :] = bg
    out[top:top + h, left:left + w] = img
    return out


def main():
    ttf_path = sys.argv[1] if len(sys.argv) > 1 else TTF_DEFAULT
    out_path = sys.argv[2] if len(sys.argv) > 2 else OUT_DEFAULT
    face = ft.Face(ttf_path)

    WHITE = (255, 255, 255)
    BLACK = (24, 24, 24)
    GAME_BG = (32, 150, 32)       # the game's menu green (palette index 9)
    GAME_FG = (232, 232, 232)     # the game's white fill (palette index 1)

    sections = []

    # ---- header -----------------------------------------------------------
    title = render_line(face, 'Dark Dragon Mono', 32, BLACK)
    sub = render_line(face, 'Regular - pixel-exact digitization of the 8x8 '
                             'menu font of a 2004 GBA game (fill letterforms)', 16,
                      (90, 90, 90))
    sections.append(pad(vstack([upscale(title, 2), upscale(sub, 2)], gap=8), bg=WHITE))

    # ---- character set (only codepoints that exist in this font) -----------
    from fontTools.ttLib import TTFont
    cmap = TTFont(ttf_path).getBestCmap()
    cps = sorted(cmap)

    def chunks(lst, n):
        return [lst[i:i + n] for i in range(0, len(lst), n)]

    ascii_cps = [c for c in cps if 0x20 <= c <= 0x7E]
    rows = [upscale(render_line(face, ''.join(chr(c) for c in chunk), 16, BLACK), 3)
            for chunk in chunks(ascii_cps, 16)]
    label = upscale(render_line(face, 'ASCII (as present in this font)', 16,
                                (90, 90, 90)), 2)
    sections.append(pad(vstack([label] + rows, gap=6), bg=WHITE))

    acc_cps = [c for c in cps if 0xC0 <= c <= 0x17F]
    acc_rows = [upscale(render_line(face, ''.join(chr(c) for c in chunk), 16, BLACK), 3)
                for chunk in chunks(acc_cps, 24)]
    label = upscale(render_line(face, 'Accented letters (as present in this font)',
                                16, (90, 90, 90)), 2)
    sections.append(pad(vstack([label] + acc_rows, gap=6), bg=WHITE))

    sym_cps = [c for c in cps if c > 0x17F]
    if sym_cps:
        sym_rows = [upscale(render_line(face, ''.join(chr(c) for c in chunk), 16, BLACK), 3)
                    for chunk in chunks(sym_cps, 24)]
        label = upscale(render_line(face, 'Symbols and Private Use Area glyphs',
                                    16, (90, 90, 90)), 2)
        sections.append(pad(vstack([label] + sym_rows, gap=6), bg=WHITE))

    # ---- sizes ---------------------------------------------------------------
    sentence = 'The quick brown fox jumps over the lazy dog! 0123456789'
    size_rows = []
    for px in (8, 16, 24, 32):
        line = render_line(face, sentence, px, BLACK)
        size_rows.append(upscale(line, 2))   # uniform 2x: relative sizes stay true
    label = upscale(render_line(face, 'Pixel sizes 8 / 16 / 24 / 32 px '
                                      '(integer multiples stay crisp)', 16,
                                      (90, 90, 90)), 2)
    sections.append(pad(vstack([label] + size_rows, gap=8), bg=WHITE))

    # ---- in-game style panel --------------------------------------------------
    game_lines = [
        render_line(face, 'NAME      RANG    LV  EF', 16, GAME_FG, GAME_BG),
        render_line(face, 'Balbaroy Vogelmann  8  54', 16, (248, 96, 112), GAME_BG),
        render_line(face, 'Diane   Schütze     8  89', 16, GAME_FG, GAME_BG),
        render_line(face, 'Zylo    Wolfbaron   1   0', 16, GAME_FG, GAME_BG),
    ]
    panel = vstack([upscale(l, 3) for l in game_lines], gap=4, bg=GAME_BG)
    sections.append(pad(panel, bg=GAME_BG))

    img = vstack(sections, gap=20, bg=(228, 228, 228))
    img = pad(img, left=20, right=20, top=20, bottom=20, bg=(228, 228, 228))
    Image.fromarray(img).save(out_path)
    print('Saved %s (%dx%d)' % (out_path, img.shape[1], img.shape[0]))


if __name__ == '__main__':
    main()
