#!/usr/bin/env python3
"""Regenerate DarkDragonSerif_preview.png from DarkDragonSerif-Regular.ttf.

Run from anywhere; paths are resolved relative to this script's folder:
    python3 make_preview.py
"""
import os

from PIL import Image, ImageDraw, ImageFont

import build_serif_ttf as B

HERE = os.path.dirname(os.path.abspath(__file__))
TTF = os.path.join(HERE, '..', '..', 'DarkDragonSerif-Regular.ttf')
OUT = os.path.join(HERE, 'DarkDragonSerif_preview.png')

BLUE = (48, 72, 184)       # game dialogue background
WHITE = (232, 232, 232)    # fill color in game
PANEL = (24, 24, 32)
TEXT = (220, 220, 220)
ACCENT = (240, 200, 80)

S = 3  # upscale factor for preview panels


def text_panel(lines, title):
    """Render lines at 12px on the game-blue background, upscaled by S."""
    font = ImageFont.truetype(TTF, 12)
    line_h = 14
    pad = 6
    probe = ImageDraw.Draw(Image.new('RGB', (8, 8)))
    w = max(int(probe.textlength(ln, font=font)) for ln in lines + [title]) + pad * 2 + 4
    h = pad * 2 + line_h * len(lines) + 14
    img = Image.new('RGB', (w, h), BLUE)
    d = ImageDraw.Draw(img)
    d.text((pad, 2), title, font=font, fill=ACCENT)
    y = pad + 12
    for ln in lines:
        d.text((pad, y), ln, font=font, fill=WHITE)
        y += line_h
    return img.resize((w * S, h * S), Image.NEAREST)


def charset_panel(title):
    """All mapped codepoints in a grid at 12px, upscaled by S."""
    font = ImageFont.truetype(TTF, 12)
    cps = sorted(B.GLYPH_TO_UNICODE.values())
    cols = 16
    cell_w, cell_h = 14, 16
    rows = (len(cps) + cols - 1) // cols
    pad = 6
    probe = ImageDraw.Draw(Image.new('RGB', (8, 8)))
    title_w = int(probe.textlength(title, font=font))
    w = max(pad * 2 + cols * cell_w, title_w + pad * 2 + 4)
    h = pad * 2 + 14 + rows * cell_h
    img = Image.new('RGB', (w, h), PANEL)
    d = ImageDraw.Draw(img)
    d.text((pad, 2), title, font=font, fill=ACCENT)
    for i, cp in enumerate(cps):
        r, c = divmod(i, cols)
        d.text((pad + c * cell_w, pad + 12 + r * cell_h), chr(cp), font=font, fill=WHITE)
    return img.resize((w * S, h * S), Image.NEAREST)


def main():
    lines = [
        "hinterliessen wir insgeheim",
        "eine Macht mit der F\u00e4higkeit,",
        "das Siegel zu sch\u00fctzen. \u00c4\u00d6\u00dc\u00df",
        "ABCDEFGHIJKLMNOPQRSTUVWXYZ",
        "abcdefghijklmnopqrstuvwxyz 0123456789",
    ]
    p1 = text_panel(lines, 'Dark Dragon Serif Regular')
    p2 = charset_panel('Full character set (164 codepoints)')

    W = max(p.width for p in (p1, p2)) + 24
    H = p1.height + p2.height + 3 * 12 + 40
    img = Image.new('RGB', (W, H), PANEL)
    d = ImageDraw.Draw(img)
    y = 12
    d.text((12, y), 'Dark Dragon Serif - GBA dialogue font digitized to TTF', fill=TEXT)
    y += 16
    d.text((12, y), 'SIL Open Font License 1.1 - render at 12/24/36 px for pixel-perfect output',
           fill=(150, 150, 150))
    y += 24
    for p in (p1, p2):
        img.paste(p, (12, y))
        y += p.height + 12
    img.save(OUT)
    print('saved', OUT, img.size)


main()
