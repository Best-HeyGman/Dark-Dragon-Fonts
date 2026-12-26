# HOWTO: Extract the 8×8 JIS X 0201 font from the GBA ROM and build Dark Dragon Sans

This document describes how `DarkDragonSans-Regular.ttf` was produced from the
GBA game *Shining Force: Resurrection of the Dark Dragon* (Europe,
ROM code `AF5P`), and how to reproduce the result.

> The game ROM is copyrighted and **not** included in this repository.
> You need your own dump of the game to rebuild the font.

## 1. Locate the font data

The font lives at **ROM offset `0x7A438`** and is exactly **1536 bytes**
(192 tiles × 8 bytes). It is followed by 4 zero bytes and then the
game's ASCII credits text (`Director`, `Keigo Kobayashi`, …), which is
how the offset can be confirmed: the credits are plain bytes that index
directly into this font (`tile = code − 0x20`).

To find it from scratch in an unknown ROM:

1. Search for runs of data that look like 1bpp 8×8 tiles: 8-byte groups
   where each byte is a row, and where the first tile is all zeros
   (space, code `0x20`).
2. Check the candidate by rendering tiles sequentially and confirming
   that tile *n* shows the character `0x20 + n` (tile 1 = `!`, tile
   33 = `A`, tile 65 = `a`, …).
3. Confirm the end: after tile 191 (code `0xDF`, halfwidth `ﾟ`) the
   data stops making sense as tiles.

In this ROM the font data is unique (byte-pattern searches find only one
copy) and there is no direct 32-bit pointer to `0x087A438` in the ROM —
the game references it through a runtime structure.

## 2. Decode the format

Standard GBA tile format:

- **1 bit per pixel**, 8 bytes per tile, **one byte per row**
- **LSB-first**: bit 0 of each byte is the **leftmost** pixel
  (verified with asymmetric glyphs: `L` has its stem on the left,
  `J` its hook on the right)
- `tile_index = char_code − 0x20`

```python
FONT_BASE = 0x7A438
def extract_tile(rom, code):
    off = FONT_BASE + (code - 0x20) * 8
    grid = [[bool((rom[off + row] >> col) & 1) for col in range(8)]
            for row in range(8)]
    return grid
```

Empty tiles (all zero bytes): `0x20` (space), `0x60`, `0x7F`,
`0x80–0xA4`.

## 3. Identify the charset (JIS X 0201)

The tile shapes — not the ASCII code names — decide the Unicode mapping:

| Code | Tile shape | Unicode mapping |
|---|---|---|
| `0x5C` | two horizontal bars + vertical stem | **U+00A5 ¥** yen sign (no backslash exists in this font) |
| `0x7E` | wavy line at cap-top rows 0–2 | **U+203E ‾** overline (no tilde exists) |
| `0xA5–0xDF` | halfwidth katakana in gojūon order | **U+FF65–U+FF9F**, via `cp = 0xFF61 + (code − 0xA1)` |
| `0x20–0x7E` otherwise | ASCII shapes | identity |
| `0x60`, `0x7F`, `0x80–0xA4` | empty | no glyph (space keeps its advance) |

The katakana order was verified tile by tile: `0xA5`=･, `0xB0`=ｰ,
`0xB1`=ｱ … `0xDD`=ﾝ, `0xDE`=ﾞ, `0xDF`=ﾟ.

One faithful quirk: the tiles for capital `I` (`0x49`) and lowercase
`l` (`0x6C`) are **byte-identical** in the ROM — the game itself cannot
distinguish them. The TTF keeps both codepoints mapped to their own
(identical) glyph, exactly as the game does.

This is exactly **JIS X 0201** (the Japanese 8-bit standard that
replaces `\` with `¥` and `~` with `‾` and adds halfwidth katakana) —
hence the JIS X 0201 charset of *Dark Dragon Sans*.

## 4. Determine the advance width (monospace)

The game draws this font **one tile per character**:

- The credits renderer calls `draw_string(ctx, x, y, text)` with `x`/`y`
  in **tile coordinates** (y values 13–17 on the 20-tile-high GBA
  screen; x values 0/3/7 on the 30-tile-wide screen), and every
  character occupies exactly one 8×8 tile cell.
- All strings fit the screen under the 1-tile-per-character assumption.
- No width table exists anywhere near the font data.

Therefore the TTF uses a **monospace advance of 8 px (800 units) for
every glyph**, with each glyph's left side bearing equal to its
leftmost ink column — reproducing the tile cell exactly.

## 5. Build the TTF

`build/sans/build_sans_ttf.py` does the whole conversion (run from the
repository root):

```
python3 build/sans/build_sans_ttf.py <rom> <out.ttf> [ofl.txt]
```

Key design decisions (same machinery as the Dark Dragon Serif builder):

- **Geometry**: 8×8 grid, 100 font units per pixel, units-per-em 800,
  baseline at the top edge of grid row 7 (caps occupy rows 0–6,
  descenders row 7), ascent 700 / descent −100 / line gap 0,
  x-height 500, cap height 700.
- **Outline tracing**: instead of one square contour per pixel, boundary
  edges are walked and merged into clean polygonal contours (outer
  contours clockwise, counters counter-clockwise, collinear points
  removed, diagonally touching pixels joined). 153 glyphs → 217
  contours total.
- **Crisp rendering**:
  - `gasp` table `{0xFFFF: 0}` — no anti-aliasing, no gridfitting.
  - 8-byte no-op `prep` program (`SVTCA[y]`/`SVTCA[x]` ×4) — without it,
    FreeType falls back to its auto-hinter, which can shift points by
    whole pixels.
- **Names/metadata**: AGL glyph names (`post` format 2), full name
  table with the complete OFL 1.1 text in name ID 13, OS/2 version 4
  with typo metrics and `USE_TYPO_METRICS`, PANOSE proportion =
  monospaced.

## 6. Verify

`verify_sans_ttf.py` checks the built TTF against the ROM:

```
python3 build/sans/verify_sans_ttf.py <rom> <ttf>
```

1. **Ground truth**: every glyph's outlines are rasterized at the native
   8 px grid (pixel-center sampling, nonzero winding rule) and compared
   bit-for-bit with the ROM tile — all 153 glyphs must match exactly.
2. **Metrics**: monospace advance 800 everywhere, vertical metrics as
   designed.
3. **Structure**: required tables, name records, cmap coverage.

`check_rendering.py` additionally renders every glyph with the **actual
FreeType renderer** at 8/16/24/32 px and compares against the ROM tiles:

```
python3 build/sans/check_rendering.py <rom> <ttf>
```

Expected: `ALL CHECKS PASSED` and `TOTAL DIFFS: 0` (152 glyphs per size —
space is skipped). The builds are deterministic: `head.created/modified`
are pinned (default `SOURCE_DATE_EPOCH` = 2026-01-01T00:00:00Z,
overridable via the environment), so rebuilding the same ROM yields a
byte-identical TTF.

## 7. Preview

```
python3 make_preview.py [ttf] [out.png]
```

renders the charset, katakana, several pixel sizes and a game-style
panel with FreeType and upscales with NEAREST to keep the pixels crisp.

## Appendix: what this font is used for in the game

- Debug/"Proc" menu strings near the font data: `SHINING FORCE
  ADVANCE`, `SCENE SELECT`, `Proc Menu...`, `Chapter No`,
  `Tactics No`, `Custom Player Status`, `No %d LEVELUP`,
  `Build ROM Version 1.000`, `Jan 13 2004 19:29:57`.
- Halfwidth-katakana debug entries (JIS X 0201 bytes): `ｲﾍﾞﾝﾄ`
  ("event"), `ｾﾝﾄｳ ｽｷｯﾌﾟ` ("battle skip").
- The credits/staff roll (ASCII strings stored right after the font):
  `Director`, `Planner`, `Programmer`, … `Presented by SEGA`,
  `Created by AMUSEMENTVISION`, `(C) SEGA/AMUSEMENT VISION,2004`.
- The ROM also contains Shift-JIS full-width strings (e.g.
  `もどる　メニュー`) belonging to a different, full-width text system
  that is not covered by this font.
