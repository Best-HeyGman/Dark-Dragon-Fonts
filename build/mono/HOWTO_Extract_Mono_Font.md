# HOWTO: Extract the 8×8 menu/status font from the GBA ROM and build Dark Dragon Mono

This document describes how `DarkDragonMono-Regular.ttf` was produced from
the GBA game *Shining Force: Resurrection of the Dark Dragon* (Europe),
and how to reproduce the result — including how the font was located via a
savestate and how the character mapping was established and verified.

> The game ROM and savestates are copyrighted and **not** included in this
> repository. You need your own dump of the game to rebuild the font.

## 1. Locate the font data

The font lives at **ROM offset `0x77630C`** and is **8832 bytes**
(276 tiles × 32 bytes, 4 bpp). Tiles 0–159 are text glyphs; tiles 160–275
are menu graphics (frames, buttons, icons) and are excluded.

This font was **not** found by scanning the ROM — it was located through a
savestate of the status screen:

1. Take an mGBA/libretro savestate (`.state`, gzip-compressed) of a screen
   that uses the font (e.g. the status panel with character names).
2. Decompress it. Layout (mGBA): I/O registers at `0x400`, palette RAM at
   `0x800` (512 × BGR555), OAM at `0xC00`, **VRAM at `0x1000` (96 KiB,
   `0x1000–0x18FFF`)**, IWRAM at `0x19000`, EWRAM at `0x21000–0x60FFF`.
3. Read `DISPCNT`/`BG0CNT` from the I/O area. For the status screen:
   BG0 is 4 bpp, **charbase 2** (tile data at VRAM+`0x8000`),
   **screenbase 28** (tilemap at VRAM+`0xE000`), 32×32 entries of
   16 bits: tile index (bits 0–9), h-flip (10), v-flip (11),
   palette bank (12–15).
4. For every visible tile, compare the VRAM tile data with candidate ROM
   blocks. The status screen's tiles are **byte-identical** to tiles in
   the ROM block at `0x77630C`, and the **VRAM tile index equals the ROM
   glyph index** — this identifies both the font block and the encoding.

## 2. Tile format

Standard GBA 4 bpp tiles: 32 bytes per 8×8 tile, one byte per two pixels,
**low nibble = left pixel**. For this font the relevant palette indices
(bank 15) are:

| Index | Colour | Meaning |
|---|---|---|
| 0 / 9 | greens | background / transparent |
| 1 | white (232,232,232) | glyph fill |
| 3 | grey (88,88,88) | glyph outline |
| 11 | red/pink | highlighted rows (runtime remap 1→11) |

The TTF glyph shape is the tile's **fill mask** (palette index 1, the
white letter strokes) — the same convention as the Dark Dragon Serif
builder. The grey outline (index 3) is a game-side rendering effect that
keeps text readable on the green panels; it is not part of the
letterform and is not included in the TTF (including it would make the
font look fat and smudged).

**Exception — the star icon (glyph 87):** its tile is not drawn with the
text palette at all. It uses icon-palette indices 7/8/D/E (dark gold,
light gold, orange, bright yellow) on background 9 — a golden
five-pointed star. Tiles with no fill pixels therefore fall back to
their **full visible silhouette** (any index except background 0/9),
which reproduces the star exactly. The space tile (glyph 1) is pure
background and correctly yields an empty glyph.

## 3. Text encoding

**Text byte = glyph index.** Proven two ways:

- **Disassembly:** the menu text renderer at ROM `0x61E20` computes
  `font_base + code*32` in its default case (font pointer `0x877630C`
  in the literal pool at `0x61DF8`); codes `0x01`, `0xD8–0xDA`, `0xDE`,
  `0xDF`, `0xEC`, `0xED`, `0xFF` get special handlers.
- **Live strings:** EWRAM in the savestate contains menu strings in this
  encoding, e.g. `Balbaroy` = `1D 39 44 3A 39 4A 47 51` and
  `Schütze` = `2E 3B 40 95 4C 52 3D` — with `0x95` = 149 = **ü**,
  which anchors the whole accented-letter mapping.

## 4. Character mapping

Three evidence tiers were used (see `GLYPH_TO_UNICODE` in
`build_mono_ttf.py` for the final table with per-glyph comments):

1. **Confirmed** — game screen (VRAM tilemap), EWRAM strings, and exact
   32-byte tile matches against a **second, ASCII-indexed font** in the
   same ROM at `0x76D37C` (its tiles 32–58 are plain ASCII; e.g. menu
   glyph 26 matches its tile 59 = `?`, glyph 27 matches tile 60 = `@`,
   glyph 86 matches tile 279 = `○`).
2. **Shape analysis** — every accented glyph was read in *fill-mask
   view* (the white letter strokes = the TTF letterform). Accent marks
   were calibrated on the confirmed anchors:
   - grave = `\` slope (top-left → bottom-right)
   - acute = `/` slope (bottom-left → top-right)
   - circumflex = tent (narrow top, wide bottom)
   - tilde = zigzag, umlaut = two dots, ring = circle

   Example: glyph **145** = `o` + two-dot umlaut, pixel-identical mark to
   the confirmed ü (149) → **ö = U+00F6**. (An earlier mapping had ö on
   the wrong glyph; the calibrated re-analysis fixed ö, Ö, and the
   ordering inside every accent group.)
3. **Author-identified / PUA** — symbolic glyphs were identified by the
   font author via two glyph identification sheets (see the per-glyph
   comments in `GLYPH_TO_UNICODE`): $, ★, →, 「 」, ß, ú, ¿, Œ œ, ¡, ;, “
   and confirmations of ~ ├ ─ ┼ Ẽ plus all 8 grave/acute accent pairs.
   Five glyphs remain unidentified and stay in the Private Use Area
   U+E000–U+E004 (glyphs 24, 55, 87, 89, 157).

Notable gaps: the font has **no** glyphs for `> [ \ ] ^ { }` and no
**ù þ ð Ë Ý Þ** — do not expect them from this font. ($, _, `, ú and ß
are present; ß lives at U+00DF after the author's correction.)

## 5. Build

Requirements: Python 3 with `numpy`, `fonttools`, `freetype-py`, `pillow`.

```sh
cd DarkDragonFonts
python3 build/mono/build_mono_ttf.py "<path-to>/Shining Force - Resurrection of the Dark Dragon (E) (M5).gba" \
    DarkDragonMono-Regular.ttf
```

The build is deterministic: `head.created/modified` are pinned (default
`SOURCE_DATE_EPOCH` = 2026-01-01T00:00:00Z, overridable via the
environment), so rebuilding the same ROM yields a byte-identical TTF.

The builder extracts the tiles (fill masks, with the silhouette
fallback for the star icon), traces contours (pixel regions → clean
outlines), and emits a TTF with upm 800 (100 units = 1 px), ascent 700,
descent −100, monospace advance 800, a `gasp` table disabling
anti-aliasing, and a no-op `prep` so FreeType's auto-hinter cannot move
points. (The top-level `OFL.txt` covers all three fonts of the family
and is maintained separately; pass an output path as 3rd argument to
write a per-font license text.)

## 6. Verify

```sh
# bit-exact glyph shapes + metrics + structure vs the ROM
python3 build/mono/verify_mono_ttf.py "<ROM>" DarkDragonMono-Regular.ttf

# FreeType renders every glyph pixel-exact at 8/16/24/32 px
python3 build/mono/check_rendering.py "<ROM>" DarkDragonMono-Regular.ttf

# pixel-exact vs the actual game screen from a savestate
python3 build/mono/check_screen.py "<ROM>" "<SAVESTATE>" DarkDragonMono-Regular.ttf

# regenerate the preview image
python3 build/mono/make_preview.py
```

Expected results: `ALL CHECKS PASSED`; `TOTAL DIFFS: 0` at all four sizes
(158 glyphs each — the space is skipped); screen test: 319 text tiles,
0 VRAM-vs-ROM mismatches, 0 render diffs, and the decoded screen text
reads `AUSG-IITEMS … NAME RANG LV EF … Balbaroy Vogelmann 8 54 … Amon
Vogelmann 7 46 … Diane Schütze 8 89 … Zylo Wolfbaron 1 0`.

The screen check handles two runtime phenomena found in the savestate:

- **Red highlight row:** the selected row's tiles are runtime copies
  (VRAM 378–404) with the fill index remapped 1→11. The check un-swaps
  the remap and identifies each tile by **byte-exact** match against the
  ROM font block.
- **Runtime space tile:** VRAM tile 255 is a byte-identical copy of the
  space glyph (ROM glyph 1). Frame/panel graphics (VRAM 216–223, 254,
  …) match no ROM font tile and are skipped.

## 7. Raw font block

`build/dark_dragon_mono_font.bin` is the raw 8832-byte block
(`dd if=<ROM> bs=1 skip=$((0x77630C)) count=8832`) for inspection with any
tile editor (e.g. yy-chr, 4 bpp GBA mode).
