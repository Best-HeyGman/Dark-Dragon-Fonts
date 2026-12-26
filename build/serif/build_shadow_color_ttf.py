#!/usr/bin/env python3
"""
Dark Dragon Serif Shadow — two-color (COLR v0) variant builder
================================================================

Builds a *color* TTF from the same GBA dialogue font as the main
Dark Dragon Serif builder.  Two color schemes are available (see
PALETTES below):

  * 'game'     -- the game's original palette-15 colors:
                  fill (pixel value 1) -> white     (232, 232, 232)
                  shadow (pixel value 2) -> dark gray ( 32,  32,  32)
                  (for dark/colored backgrounds)
  * 'inverted' -- mirrored for white backgrounds:
                  fill -> dark ( 32,  32,  32), shadow -> gray (160, 160, 160)

The colors are stored in a CPAL palette and the per-glyph layers in a
COLR v0 table, so renderers with color-font support (browsers, Windows,
macOS, Android, ...) show the authentic in-game look: white text with a
dark bottom-right drop shadow.  Renderers without COLR support fall back
to the base glyph outlines, which are the clean fill-only shapes.

This script reuses the extraction/tracing/metrics code from the main
builder (build_serif_ttf.py, same directory) and only adds the layer
glyphs + COLR/CPAL tables.

Usage:
  python3 build_shadow_color_ttf.py [palette] [rom] [out.ttf] [ofl.txt]

  palette : 'game' (default; white fill + dark shadow for dark backgrounds)
            or 'inverted' (dark fill + gray shadow for white backgrounds)
  rom     : default 'Shining Force - Resurrection of the Dark Dragon (E) (M5).gba'
            in the current directory (the ROM is not part of this repo)
  out.ttf : default <repo root>/<palette default file name>
  ofl.txt : default <repo root>/OFL.txt ('none' skips writing it)

Builds are deterministic: head.created/modified are pinned (default
SOURCE_DATE_EPOCH = 2026-01-01T00:00:00Z, overridable via the
environment), so rebuilding the same ROM yields a byte-identical TTF.
"""

import os
import sys

import numpy as np
from fontTools import agl  # noqa: F401  (re-exported by main builder)
from fontTools.colorLib.builder import buildCOLR, buildCPAL
from fontTools.fontBuilder import FontBuilder
from fontTools.ttLib import newTable
from fontTools.ttLib.tables import ttProgram

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_serif_ttf as B  # main builder: extraction, tracing, metrics

# CPAL entry indices used by the COLR layer records.
FILL_COLOR_IDX = 0
SHADOW_COLOR_IDX = 1

# Color schemes.  'game' uses the original palette-15 colors (white fill,
# dark shadow) for dark/colored backgrounds.  'inverted' mirrors the
# figure-ground relationship for WHITE backgrounds: dark fill (the game's
# shadow color) with a mid-gray shadow that stays visible on white.
# (A literal color swap would put a near-white shadow on white paper,
# where it would be invisible.)
PALETTES = {
    'game': {
        'fill': (232, 232, 232),
        'shadow': (32, 32, 32),
        'family': B.FAMILY + ' Shadow',
        'ps_name': 'DarkDragonSerifShadow-Regular',
        'typo_subfamily': 'Shadow',
        'default_out': 'DarkDragonSerif-Shadow.ttf',
        'default_preview': 'DarkDragonSerif-Shadow_preview.png',
        'background': (48, 72, 184),      # game dialogue blue
    },
    'inverted': {
        'fill': (32, 32, 32),
        'shadow': (160, 160, 160),
        'family': B.FAMILY + ' Shadow Inverted',
        'ps_name': 'DarkDragonSerifShadowInverted-Regular',
        'typo_subfamily': 'Shadow Inverted',
        'default_out': 'DarkDragonSerif-Shadow-Inverted.ttf',
        'default_preview': 'DarkDragonSerif-Shadow-Inverted_preview.png',
        'background': (255, 255, 255),    # white paper
    },
}

TYPO_FAMILY = B.FAMILY                 # typographic family (name ID 16)
BUILD_EPOCH = B.BUILD_EPOCH  # deterministic builds (see main builder)


def _cpal_color(rgb):
    return (rgb[0] / 255.0, rgb[1] / 255.0, rgb[2] / 255.0, 1.0)


def build(rom_path, out_path, write_ofl_txt=None, palette='game'):
    cfg = PALETTES[palette]
    with open(rom_path, 'rb') as f:
        rom = f.read()

    # ---- extract glyphs -------------------------------------------------
    # cp -> (glyph_index, full_grid, fill_grid, shadow_grid)
    glyphs = {}
    for gi, cp in B.GLYPH_TO_UNICODE.items():
        g = B.extract_glyph(rom, gi)
        full = (g == 1) | (g == 2)     # fill + shadow: advance widths
        fill = (g == 1)
        shadow = (g == 2)
        glyphs[cp] = (gi, full, fill, shadow)

    codepoints = sorted(glyphs.keys())
    names = {cp: B.glyph_name(cp) for cp in codepoints}
    assert len(set(names.values())) == len(names)

    # Layer glyphs exist only for glyphs that actually have that ink.
    layer_names = {}   # cp -> {'fill': name|None, 'shadow': name|None}
    glyph_order = ['.notdef'] + [names[cp] for cp in codepoints]
    for cp in codepoints:
        gi, full, fill, shadow = glyphs[cp]
        entry = {}
        if fill.any():
            entry['fill'] = names[cp] + '.fill'
            glyph_order.append(entry['fill'])
        if shadow.any():
            entry['shadow'] = names[cp] + '.shadow'
            glyph_order.append(entry['shadow'])
        layer_names[cp] = entry

    # Deterministic builds: pin the head timestamps unless the caller
    # set SOURCE_DATE_EPOCH (fontTools honours it in timestampNow()).
    os.environ.setdefault('SOURCE_DATE_EPOCH', BUILD_EPOCH)

    fb = FontBuilder(B.UNITS_PER_EM, isTTF=True)
    fb.setupGlyphOrder(glyph_order)
    fb.setupCharacterMap({cp: names[cp] for cp in codepoints})

    # ---- glyf + hmtx ----------------------------------------------------
    glyf = {}
    metrics = {}

    nd_contours = B.glyph_contours(B.make_notdef_grid())
    glyf['.notdef'] = B.build_glyph(nd_contours)
    metrics['.notdef'] = (1000, 100)

    total_contours = len(nd_contours)
    for cp in codepoints:
        gi, full, fill, shadow = glyphs[cp]
        name = names[cp]
        adv, _ = B.compute_metrics(full, fill, gi)

        # Base glyph = fill-only outline (fallback for non-COLR renderers).
        base_contours = B.glyph_contours(fill)
        glyf[name] = B.build_glyph(base_contours)
        total_contours += len(base_contours)
        metrics[name] = (adv, B.compute_metrics(full, fill, gi)[1])

        # Layer glyphs, in the same coordinate space as the base glyph.
        for kind, grid in (('fill', fill), ('shadow', shadow)):
            lname = layer_names[cp].get(kind)
            if not lname:
                continue
            contours = B.glyph_contours(grid)
            glyf[lname] = B.build_glyph(contours)
            total_contours += len(contours)
            cols = np.where(grid.any(axis=0))[0]
            lsb = int(cols[0]) * B.PX if len(cols) else 0
            metrics[lname] = (adv, lsb)

    fb.setupGlyf(glyf)
    fb.setupHorizontalMetrics(metrics)
    fb.setupHorizontalHeader(ascent=B.ASCENT, descent=B.DESCENT,
                             lineGap=B.LINE_GAP)

    # ---- OS/2 ------------------------------------------------------------
    base_metrics = [metrics[names[cp]] for cp in codepoints]
    fb.setupOS2(
        version=4,
        xAvgCharWidth=int(np.mean([m[0] for m in base_metrics])),
        usWeightClass=400,
        usWidthClass=5,
        fsType=0,                       # installable embedding (OFL)
        ySubscriptXSize=700, ySubscriptYSize=700,
        ySubscriptXOffset=0, ySubscriptYOffset=100,
        ySuperscriptXSize=700, ySuperscriptYSize=700,
        ySuperscriptXOffset=0, ySuperscriptYOffset=350,
        yStrikeoutSize=50, yStrikeoutPosition=300,
        sFamilyClass=0,
        usWinAscent=B.ASCENT, usWinDescent=-B.DESCENT,
        sxHeight=B.X_HEIGHT, sCapHeight=B.CAP_HEIGHT,
        usBreakChar=0x20,
        usMaxContext=1,
        sTypoAscender=B.ASCENT, sTypoDescender=B.DESCENT,
        sTypoLineGap=B.LINE_GAP,
        fsSelection=0x40 | 0x80,        # REGULAR | USE_TYPO_METRICS
        achVendID=B.VENDOR,
    )

    fb.setupPost()
    fb.setupMaxp()
    if hasattr(fb, 'setupHead'):
        fb.setupHead(lowestRecPPEM=B.GRID, flags=0x0001, macStyle=0)

    font = fb.font

    # ---- COLR v0 + CPAL (the two-color layers) ---------------------------
    # Paint order per glyph: shadow layer first (bottom), fill layer on top.
    color_glyphs = {}
    for cp in codepoints:
        layers = []
        if layer_names[cp].get('shadow'):
            layers.append((layer_names[cp]['shadow'], SHADOW_COLOR_IDX))
        if layer_names[cp].get('fill'):
            layers.append((layer_names[cp]['fill'], FILL_COLOR_IDX))
        if layers:
            color_glyphs[names[cp]] = layers
    glyph_map = {n: i for i, n in enumerate(glyph_order)}
    font['COLR'] = buildCOLR(color_glyphs, glyphMap=glyph_map)
    font['CPAL'] = buildCPAL([[_cpal_color(cfg['fill']), _cpal_color(cfg['shadow'])]])

    # ---- name table ------------------------------------------------------
    fb.setupNameTable({})
    name = font['name']
    records = [
        (0, B.COPYRIGHT),
        (1, cfg['family']),
        (2, 'Regular'),
        (3, '%s;%s' % (cfg['ps_name'], B.VERSION)),
        (4, cfg['family']),
        (5, 'Version %s' % B.VERSION),
        (6, cfg['ps_name']),
        (9, 'Dark Dragon Serif project'),
        (13, B.OFL_TEXT),          # full OFL 1.1 text (Windows record only)
        (14, B.LICENSE_URL),
        (16, TYPO_FAMILY),         # typographic family
        (17, cfg['typo_subfamily']),  # typographic subfamily
    ]
    for nid, value in records:
        name.setName(value, nid, 3, 1, 0x409)
        if nid != 13:
            try:
                name.setName(value, nid, 1, 0, 0)
            except Exception:
                pass

    # ---- OS/2 finishing --------------------------------------------------
    os2 = font['OS/2']
    os2.usFirstCharIndex = min(codepoints)
    os2.usLastCharIndex = max(codepoints)
    try:
        os2.panose.bFamilyType = 2      # Latin Text
    except Exception:
        pass
    for meth in ('recalcUnicodeRanges', 'recalcCodePageRanges'):
        try:
            getattr(os2, meth)(font)
        except Exception:
            pass

    # ---- gasp: crisp pixels, no anti-aliasing, no gridfitting ------------
    gasp = newTable('gasp')
    gasp.gaspRange = {0xFFFF: 0x0000}
    font['gasp'] = gasp

    # ---- prep: no-op pre-program (disables FreeType's autohint fallback) --
    # See the main builder / HOWTO section 11b for why this is required.
    prep = newTable('prep')
    prog = ttProgram.Program()
    prog.fromBytecode(bytes([0x00, 0x01] * 4))   # SVTCA[y], SVTCA[x] x4
    prep.program = prog
    font['prep'] = prep

    # ---- post: keep glyph names (format 2) --------------------------------
    try:
        font['post'].formatType = 2.0
    except Exception:
        pass

    # ---- recalculate derived metrics --------------------------------------
    for tag in ('hhea', 'maxp', 'head'):
        try:
            font[tag].recalc(font)
        except Exception:
            pass
    font['hhea'].ascent = B.ASCENT
    font['hhea'].descent = B.DESCENT
    font['hhea'].lineGap = B.LINE_GAP

    head = font['head']
    head.unitsPerEm = B.UNITS_PER_EM
    head.lowestRecPPEM = B.GRID
    head.flags = 0x0001
    head.macStyle = 0
    from fontTools.misc.timeTools import timestampNow
    head.created = timestampNow()
    head.modified = timestampNow()

    maxp = font['maxp']
    maxp.maxZones = 1
    maxp.maxTwilightPoints = 0
    maxp.maxStorage = 0
    maxp.maxFunctionDefs = 0
    maxp.maxInstructionDefs = 0
    maxp.maxStackElements = 0
    maxp.maxSizeOfInstructions = 0

    fb.save(out_path)

    if write_ofl_txt:
        with open(write_ofl_txt, 'w', encoding='utf-8') as f:
            f.write(B.OFL_TEXT)

    n_layers = sum(len(v) for v in color_glyphs.values())
    print('Saved %s' % out_path)
    print('  family: %s / style: Regular (typographic subfamily: %s)'
          % (cfg['family'], cfg['typo_subfamily']))
    print('  glyphs: %d (%d base + %d layer + .notdef), codepoints: %d'
          % (len(glyph_order), len(codepoints), len(glyph_order) - len(codepoints) - 1,
             len(codepoints)))
    print('  COLR v0 base glyphs: %d, layer records: %d' % (len(color_glyphs), n_layers))
    print('  palette %s CPAL 0: fill #%02X%02X%02X, shadow #%02X%02X%02X'
          % ((palette,) + cfg['fill'] + cfg['shadow']))
    print('  total contours: %d' % total_contours)
    return total_contours


def main():
    palette = sys.argv[1] if len(sys.argv) > 1 else 'game'
    if palette not in PALETTES:
        sys.exit('unknown palette %r (choose from: %s)'
                 % (palette, ', '.join(sorted(PALETTES))))
    cfg = PALETTES[palette]
    rom_path = sys.argv[2] if len(sys.argv) > 2 else \
        'Shining Force - Resurrection of the Dark Dragon (E) (M5).gba'
    out_path = sys.argv[3] if len(sys.argv) > 3 else os.path.join(
        HERE, '..', '..', cfg['default_out'])
    # Default: do not write OFL.txt — the unified repo keeps one
    # top-level OFL.txt covering all three fonts (pass a path to
    # emit a per-font license text instead).
    ofl_txt = sys.argv[4] if len(sys.argv) > 4 else 'none'
    if ofl_txt == 'none':
        ofl_txt = None
    build(rom_path, out_path, ofl_txt, palette)


if __name__ == '__main__':
    main()
