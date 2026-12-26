#!/usr/bin/env python3
"""
Make the Dark Dragon Sans preview image (build/DarkDragonSans_preview.png).

Renders sample text with FreeType directly from DarkDragonSans-Regular.ttf at
several pixel sizes (8/16/24/32 px) and upscales with NEAREST so the
pixelated look stays crisp.  Requires: freetype-py, pillow, numpy.

Usage: python3 make_preview.py [ttf] [out.png]
"""

import os
import sys

import numpy as np
import freetype as ft
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
TTF_DEFAULT = os.path.join(HERE, '..', '..', 'DarkDragonSans-Regular.ttf')
OUT_DEFAULT = os.path.join(HERE, 'DarkDragonSans_preview.png')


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


def hstack(images, gap=12, bg=(255, 255, 255)):
    h = max(im.shape[0] for im in images)
    w = sum(im.shape[1] for im in images) + gap * (len(images) - 1)
    out = np.zeros((h, w, 3), dtype=np.uint8)
    out[:, :] = bg
    x = 0
    for im in images:
        out[:im.shape[0], x:x + im.shape[1]] = im
        x += im.shape[1] + gap
    return out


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
    GAME_BG = (32, 48, 96)        # dark blue, like the game's dialogue box
    GAME_FG = (232, 232, 232)     # the game's palette-15 text white

    sections = []

    # ---- header -----------------------------------------------------------
    title = render_line(face, 'Dark Dragon Sans', 32, BLACK)
    sub = render_line(face, 'Regular - a pixel-exact digitization of an 8x8 '
                             'JIS X 0201 game font', 16, (90, 90, 90))
    sections.append(pad(vstack([upscale(title, 2), upscale(sub, 2)], gap=8), bg=WHITE))

    # ---- ASCII / JIS Latin set ---------------------------------------------
    # JIS X 0201 rows: 0x20-0x5F and 0x60-0x7E (0x60 has no glyph; the
    # yen sign sits at 0x5C and the overline at 0x7E).
    rows = []
    for start in (0x20, 0x30, 0x40, 0x50, 0x60, 0x70):
        text = ''.join(chr(c) if c != 0x5C else '\u00a5'
                       for c in range(start, start + 0x10) if c != 0x60)
        if start == 0x70:
            text = ''.join('\u203e' if c == 0x7E else chr(c)
                           for c in range(0x70, 0x7F))
        rows.append(upscale(render_line(face, text, 16, BLACK), 3))
    label = upscale(render_line(face, 'JIS X 0201 Latin set '
                                      '(0x5C = yen, 0x7E = overline)', 16,
                                      (90, 90, 90)), 2)
    sections.append(pad(vstack([label] + rows, gap=6), bg=WHITE))

    # ---- halfwidth katakana -------------------------------------------------
    kana = ''.join(chr(0xFF61 + (c - 0xA1)) for c in range(0xA5, 0xE0))
    kana_rows = [upscale(render_line(face, kana[i:i + 15], 16, BLACK), 3)
                 for i in range(0, len(kana), 15)]
    label = upscale(render_line(face, 'Halfwidth katakana (JIS X 0201 '
                                      '0xA5-0xDF)', 16, (90, 90, 90)), 2)
    sections.append(pad(vstack([label] + kana_rows, gap=6), bg=WHITE))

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
        render_line(face, 'Presented by', 16, GAME_FG, GAME_BG),
        render_line(face, 'DARK DRAGON SANS', 16, GAME_FG, GAME_BG),
        render_line(face, '\u00a51,000  \u203eoverline  ｱｲｳｴｵ', 16,
                    GAME_FG, GAME_BG),
    ]
    panel = vstack([upscale(l, 3) for l in game_lines], gap=4, bg=GAME_BG)
    sections.append(pad(panel, bg=GAME_BG))

    img = vstack(sections, gap=20, bg=(228, 228, 228))
    img = pad(img, left=20, right=20, top=20, bottom=20, bg=(228, 228, 228))
    Image.fromarray(img).save(out_path)
    print('Saved %s (%dx%d)' % (out_path, img.shape[1], img.shape[0]))


if __name__ == '__main__':
    main()
