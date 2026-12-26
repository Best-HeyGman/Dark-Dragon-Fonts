# How to Extract the Serif Dialogue Font from Shining Force: Resurrection of the Dark Dragon (GBA) and Convert It to TTF

A complete guide to locating, decoding, and converting the **large serif
dialogue font** (white fill + dark drop shadow) from the GBA ROM into a
pixel-perfect TrueType (TTF) file — published as **Dark Dragon Serif**
under the **SIL Open Font License 1.1**. The TTF contains the white fill
pixels; the pre-rendered drop shadow in the ROM data is not included
(a monochrome TTF cannot render it in a second color).

All deliverables are collected in the **`DarkDragonFonts/`** repository
(this font's build files live in **`build/serif/`**):
the TTFs and `OFL.txt` at the top level, and everything for building and
verification (build scripts, preview generators, verifier, previews, and
this guide) in **`build/`**. The game ROM stays outside the repository —
pass its path to the build scripts as an argument.

This is **Font 2** — the variable-width serif font used for all in-game
dialogue (including German text with ä/ö/ü/ß). The other fonts of the
game are bundled in the same repository: **Dark Dragon Sans** (the
small 8×8 JIS X 0201 debug/credits font, `build/sans/`) and **Dark Dragon
Mono** (the 8×8 menu/status font, `build/mono/`), each with its own guide.

> **About the name.** "Shining Force" is a trademark of SEGA, so the
> digitized font is named **Dark Dragon Serif** after the game's subtitle
> (*Resurrection of the Dark Dragon*) — an obvious connection to the game
> without using the trademarked name. The copyright line still credits the
> game as the source of the glyph shapes (attribution only, no affiliation).

---

## Table of Contents

1. [Overview](#1-overview)
2. [Prerequisites](#2-prerequisites)
3. [The Font at a Glance](#3-the-font-at-a-glance)
4. [Step 1 — Locate the Font Data in the ROM](#4-step-1--locate-the-font-data-in-the-rom)
5. [Step 2 — Decode the Glyph Format](#5-step-2--decode-the-glyph-format)
6. [Step 3 — Map Glyph Indices to Unicode](#6-step-3--map-glyph-indices-to-unicode)
7. [Step 4 — Determine Metrics (Advances, Baseline)](#7-step-4--determine-metrics-advances-baseline)
8. [Step 5 — Build the TTF](#8-step-5--build-the-ttf)
9. [Step 6 — Verify the Result](#9-step-6--verify-the-result)
10. [Licensing (SIL OFL 1.1) and Naming](#10-licensing-sil-ofl-11-and-naming)
11. [Technical Notes: Outline Tracing and the `prep` Table Fix](#11-technical-notes-outline-tracing-and-the-prep-table-fix)
12. [How the Font Was Found (Reverse Engineering Journey)](#12-how-the-font-was-found-reverse-engineering-journey)
13. [Character Map Reference](#13-character-map-reference)
14. [Troubleshooting](#14-troubleshooting)

---

## 1. Overview

The serif dialogue font in *Shining Force: Resurrection of the Dark Dragon*
is stored in a **custom 2bpp format** — not the standard GBA tile formats.
Each glyph is a **12×12 pixel cell** stored as **36 bytes** (2 bits per pixel,
4 pixels per byte, MSB-first, row-major).

| Property | Value |
|----------|-------|
| Font data offset in ROM | `0x1765E0` |
| Glyphs | 256 (indices 0–255) |
| Bytes per glyph | 36 (2bpp, 12×12 px) |
| Pixel values | 0=transparent, 1=fill (white), 2=shadow (dark), 3=unused |
| Cell size | 12×12 pixels |
| Cap height | 10 px (fill rows 0–9) |
| x-height | 7 px (fill rows 3–9) |
| Baseline | row 10 of the 12-row cell |
| Advance width | variable (rightmost lit column + 1) |
| Space advance | 4 px |

The pipeline:

```
ROM → font data @ 0x1765E0 → decode 2bpp 12×12 glyphs
    → map glyph indices to Unicode → compute advances
    → trace outlines → build TTF (+ OFL.txt) → verify pixel-exactness
```

---

## 2. Prerequisites

- Python 3 with `numpy`, `pillow`, and `fonttools`:
  ```bash
  pip3 install numpy pillow fonttools
  ```
- The ROM file: `Shining Force - Resurrection of the Dark Dragon (E) (M5).gba`
  (16 MB, European release)
- (Optional, for verification) an mGBA libretro save state (`.state` file,
  gzip-compressed) showing dialogue text on screen

---

## 3. The Font at a Glance

The font contains **164 mapped characters**:

- Full ASCII: `A-Z`, `a-z`, `0-9`, space, and punctuation
  (`! " # % & ( ) * + , - . / : ; < = > ? @ [ ] _ ~`)
- Most Latin-1 accented characters: `À-Ü`, `à-ü` plus `ý`, `ß`, `Æ`, `æ`, `Ç`, `ç`
  (not included: `×`, `Ø`, `÷`, `ø`, and `ÿ` -- the font has `¿` instead of `ÿ`)
- Latin Extended: `Œ`, `œ`
- Symbols: `¡ ¿ ° • … ← ○ ★` and quotes (`' ‘ ’ “ ” "`)
- 8 game-specific symbols, identified by the font author via glyph
  identification sheets: the CJK bracket set 「」『』【】 (glyphs 90–95),
  ª (160) and $ (162)

**Not in the font:** `»` (right angle quote) — the game simply never uses it.

---

## 4. Step 1 — Locate the Font Data in the ROM

### 4a. The direct answer

The font data is at **ROM offset `0x1765E0`**, 256 glyphs × 36 bytes = 9216
bytes (`0x2400`), ending at `0x1789E0`.

### 4b. How to find it yourself (reverse engineering)

The font location is referenced by the glyph lookup function at ROM `0x3887C`:

```asm
; ROM 0x3887C — char_code → glyph data pointer
lsls  r0, r0, #0x18        ; r0 = char_code << 24
movs  r1, #0xF0
lsls  r1, r1, #0x18        ; r1 = 0xF0000000
adds  r0, r0, r1           ; r0 = (char_code + 0xF0) << 24
lsrs  r0, r0, #0x18        ; r0 = (char_code + 0xF0) & 0xFF  = glyph_index
lsls  r1, r0, #3           ; r1 = glyph_index * 8
adds  r1, r1, r0           ; r1 = glyph_index * 9
lsls  r1, r1, #2           ; r1 = glyph_index * 36
ldr   r0, [pc, #4]         ; r0 = literal at 0x38894 = 0x081765E0
adds  r1, r1, r0           ; r1 = 0x081765E0 + glyph_index * 36
adds  r0, r1, #0
bx    lr                   ; return glyph data pointer
```

The literal at ROM `0x38894` is `0x081765E0` — the font base address
(GBA ROM is mapped at `0x08000000`, so ROM offset = `0x1765E0`).

**Key formula:**
```
glyph_index = (char_code + 0xF0) & 0xFF
glyph_ptr   = 0x081765E0 + glyph_index * 36
char_code   = (glyph_index + 0x10) & 0xFF
```

### 4c. Alternative: find it from a save state

If you have an mGBA save state showing dialogue:

1. Decompress the `.state` file (it's gzip): `gunzip -c file.state > state.bin`
2. The mGBA libretro state layout puts VRAM at offset `0x1000` (96 KB) and
   EWRAM at offset `0x21000` (256 KB).
3. Find the rendered text buffer in VRAM/EWRAM (the dialogue text pixels).
4. Extract individual glyph bitmaps from the buffer.
5. Search the ROM for the function that produces those bitmaps — the glyph
   lookup function at `0x3887C` reveals the font base address.

---

## 5. Step 2 — Decode the Glyph Format

Each glyph is **36 bytes** encoding a **12×12 pixel** image at **2 bits per
pixel** (values 0–3):

```
Byte layout (row-major, MSB-first within each byte):

  Row 0:  bytes 0,1,2   → pixels (0,0)-(0,11)
  Row 1:  bytes 3,4,5   → pixels (1,0)-(1,11)
  ...
  Row 11: bytes 33,34,35 → pixels (11,0)-(11,11)

Each byte holds 4 pixels (2 bits each, MSB first):
  bits 7-6 → pixel 0, bits 5-4 → pixel 1, bits 3-2 → pixel 2, bits 1-0 → pixel 3
```

### Python decoder

```python
import numpy as np

FONT_BASE = 0x1765E0

def extract_glyph(rom, glyph_index):
    """Extract a 12x12 2bpp glyph. Returns numpy array of values 0-3."""
    off = FONT_BASE + glyph_index * 36
    data = rom[off:off + 36]
    g = np.zeros((12, 12), dtype=np.uint8)
    for i, byte in enumerate(data):
        row = i // 3
        col = (i % 3) * 4
        g[row, col + 0] = (byte >> 6) & 3
        g[row, col + 1] = (byte >> 4) & 3
        g[row, col + 2] = (byte >> 2) & 3
        g[row, col + 3] = byte & 3
    return g

with open('Shining Force - Resurrection of the Dark Dragon (E) (M5).gba', 'rb') as f:
    rom = f.read()

# Example: extract and print glyph 63 ('h')
g = extract_glyph(rom, 63)
for row in g:
    print(''.join('.' if v == 0 else ('#' if v == 1 else '+') for v in row))
```

Output for glyph 63 (`h`):
```
##+.........   ← row 0:  fill at cols 0-1, shadow at col 2
+#+.........   ← row 1:  shadow at col 0, fill at col 1, shadow at col 2
.#+.........
.#+##+......
.##++#+.....
.#++.#+.....
.#+..#+.....
.#+..#+.....
.#+..#+.....
###+###+....   ← row 9:  baseline serifs
++++++++....   ← row 10: shadow row (below baseline)
............
```

### Pixel value semantics

| Value | Meaning | In-game color (palette 15) |
|-------|---------|---------------------------|
| 0 | transparent | background (blue) |
| 1 | **fill** | white (232,232,232) |
| 2 | **shadow** | dark gray (32,32,32) |
| 3 | unused | — |

The shadow (value 2) is a **bottom-right drop shadow** pre-rendered into the
font data — it is NOT added by the renderer at draw time. The TTF uses the
**fill pixels (value 1) only**; the drop-shadow pixels are intentionally
left out (a monochrome TTF cannot render them in a second color, and
including them as same-color ink just makes the glyphs look fat).

---

## 6. Step 3 — Map Glyph Indices to Unicode

### 6a. Verified mappings (from in-game text)

The most reliable method: extract rendered glyphs from a save state's text
buffer and template-match them against the ROM font data. This gave exact
(score=0) matches for 24 characters:

| Char | Glyph | Char | Glyph | Char | Glyph |
|------|-------|------|-------|------|-------|
| `.` | 19 | `e` | 60 | `s` | 74 |
| `F` | 32 | `g` | 62 | `t` | 75 |
| `M` | 39 | `h` | 63 | `u` | 76 |
| `S` | 45 | `i` | 64 | `w` | 78 |
| `a` | 56 | `k` | 66 | `z` | 81 |
| `c` | 58 | `l` | 67 | `,` | 87 |
| `d` | 59 | `m` | 68 | `ä` | 127 |
| `n` | 69 | `r` | 73 | `ü` | 148 |

### 6b. Complete character map

The full mapping (glyph index → Unicode) is in the build script
(`build_serif_ttf.py`). The layout is:

| Glyphs | Characters |
|--------|-----------|
| 0 | space |
| 1–10 | `0`–`9` |
| 11–26 | `! # % & ( ) + - . / : < = > ? @` |
| 27–52 | `A`–`Z` |
| 53–55 | `[ ] _` |
| 56–81 | `a`–`z` |
| 82–86 | `~ … ← ○ ★` |
| 87–89 | `, • '` |
| 90–95 | 「 」 『 』 【 】 — CJK bracket pairs (identified via glyph sheet) |
| 96–122 | `À Á Â Ã Ä Å Æ Ç È É Ê Ë Ì Í Î Ï Ñ Ò Ó Ô Õ Ö Ù Ú Û Ü ß` |
| 123–150 | `à á â ã ä å æ ç è é ê ë ì í î ï ñ ò ó ô õ ö ù ú û ü ý ¿` |
| 151–152 | `Œ œ` |
| 153–163 | `¡ ; “ ° * ” ‘ ’ "` + ª (160) and $ (162) (identified via glyph sheet) |
| 164–255 | (unused / graphics data) |

### 6c. Verifying with the game's script data

The dialogue text is stored in the ROM using the char codes. For example, at
ROM `0x310737`:
```
4f 50 55 5b 4c 59 53 50 4c 5a 5a 4c 55 10 5e 50 59 10 50 55 5a 4e 4c 4f 4c 50 54
 h  i  n  t  e  r  l  i  e  s  s  e  n  _  w  i  r  _  i  n  s  g  e  h  e  i  m
```
("hinterliessen wir insgeheim" — char_code = glyph_index + 0x10, space = 0x10)

You can decode any dialogue script by mapping each byte through
`glyph_index = (byte + 0xF0) & 0xFF` and then through the glyph→Unicode map.

---

## 7. Step 4 — Determine Metrics (Advances, Baseline)

### 7a. Vertical metrics (from the 12×12 cell)

| Row | Meaning |
|-----|---------|
| 0–2 | accent space (umlauts, accents on capitals) |
| 0 | cap height top (capitals, digits) |
| 3 | x-height top (lowercase) |
| 9 | last fill row for most characters |
| **10** | **baseline** (characters sit on this row) |
| 10 | descender bottom (g, p, y, comma) |
| 11 | shadow row (bottom-most) |

### 7b. Advance widths

The advance width is **variable** (proportional font):

```
advance = rightmost_lit_column (fill OR shadow) + 1   (in pixels)
```

Verified against in-game text rendering. Special cases (overrides in the
build script, `ADVANCE_OVERRIDES`):

| Character | Advance (px) |
|-----------|-------------|
| space | 4 (fixed) |
| `M` | 11 (measured; rightmost+1 gives 10) |
| `i`, `l` | 4 |
| `m` | 9 |
| most others | rightmost lit col + 1 |

The advance is always computed from the **full** glyph (fill + shadow),
matching the game's text layout exactly.

### 7c. TTF coordinate mapping

With `unitsPerEm = 1200` (100 units per pixel) and baseline at row 10:

```
pixel (col, row) covers font-space rectangle:
  x: col*100       to (col+1)*100
  y: (10-row-1)*100 to (10-row)*100     (y-up, baseline at y=0)
```

- Ascent = 1000 (10 px above baseline)
- Descent = -200 (2 px below baseline)
- Line gap = 200 → 14 px line pitch, as in the game
- x-height = 700, cap height = 1000 (set in OS/2)

Because 1 px = exactly 100 units and all outline coordinates are multiples
of 100, rendering at **12 px** (or any integer multiple: 24, 36, …) lands
every edge exactly on a device-pixel boundary — the output is pixel-identical
to the game's bitmaps, with no anti-aliasing blur.

---

## 8. Step 5 — Build the TTF

### 8a. Run the build script

From the repository root (adjust the ROM path as needed):

```bash
# Builds the TTF (the top-level OFL.txt covers all three fonts and is
# maintained separately; pass an output path as 3rd argument if you
# want a per-font license text written):
python3 build/serif/build_serif_ttf.py "Shining Force - Resurrection of the Dark Dragon (E) (M5).gba" \
    DarkDragonSerif-Regular.ttf

# Builds the two color (COLR v0) variants:
python3 build/serif/build_shadow_color_ttf.py game     "Shining Force - Resurrection of the Dark Dragon (E) (M5).gba"
python3 build/serif/build_shadow_color_ttf.py inverted "Shining Force - Resurrection of the Dark Dragon (E) (M5).gba"
```

Usage (from the repository root): `python3 build/serif/build_serif_ttf.py <rom> <out.ttf> [ofl.txt]` and
`python3 build/serif/build_shadow_color_ttf.py [palette] [rom] [out.ttf] [ofl.txt]`
(`palette` = `game` or `inverted`; the color palettes live in the
`PALETTES` dict at the top of `build_shadow_color_ttf.py`).

To regenerate the preview images afterwards:

```bash
python3 build/serif/make_preview.py                          # Regular preview
python3 build/serif/make_shadow_preview.py game <rom>        # Shadow preview (+ ROM self-check)
python3 build/serif/make_shadow_preview.py inverted <rom>    # Inverted preview (+ ROM self-check)
```

To verify all three TTFs bit-exactly against the ROM:

```bash
python3 build/serif/verify_serif_ttf.py <rom> DarkDragonSerif-Regular.ttf \
    DarkDragonSerif-Shadow.ttf DarkDragonSerif-Shadow-Inverted.ttf

# FreeType renders every base glyph pixel-exact at 12/24/36/48 px
python3 build/serif/check_rendering.py <rom> DarkDragonSerif-Regular.ttf \
    DarkDragonSerif-Shadow.ttf DarkDragonSerif-Shadow-Inverted.ttf
```

Both end with `ALL CHECKS PASSED` / `TOTAL DIFFS: 0`. The builds are
deterministic: `head.created/modified` are pinned (default
`SOURCE_DATE_EPOCH` = 2026-01-01T00:00:00Z, overridable via the
environment), so rebuilding the same ROM yields byte-identical TTFs.

### 8b. How the TTF is constructed

Instead of emitting one square contour per pixel (thousands of contours,
large files), the build script **traces the outline of each glyph**:

1. **Boundary walk** — every edge between an ink pixel and a non-ink pixel
   becomes a directed segment (ink stays on the right while walking).
2. **8-connectivity at diagonal touches** — where two pixels touch only at a
   corner, the walk prefers a *left turn*, joining diagonally touching pixels
   into a single outline. This font is full of diagonal strokes (serifs,
   accents), so this matters.
3. **Collinear point removal** — points in the middle of straight axis-aligned
   runs are dropped.
4. **Winding safeguard** — the largest contour of each glyph must be clockwise
   (outer boundary) in y-up font space; if not, all contours are reversed.
   Counters (holes, e.g. in `o`, `ä`) end up counter-clockwise automatically.

The result: **304 contours** for the whole Regular font (165 glyphs) — compact
and exact. Each contour is emitted as straight line segments (`TTGlyphPen`),
so the pixelated look is preserved perfectly: no curves, no anti-aliasing,
no grid-fit distortions.

The script also takes care of everything else a usable TTF needs:

- `.notdef` glyph (hollow pixel box) and AGL-compliant glyph names
  (`A`, `adieresis`, `uni2026`, …) in `post` format 2
- `cmap` (format 4) mapping all 164 codepoints
- `hmtx`/`hhea` with the game's advances, ascent 1000 / descent −200 /
  lineGap 200
- `OS/2` version 4 with typo + win metrics, x-height/cap height,
  `fsSelection` REGULAR | USE_TYPO_METRICS, embedding allowed (`fsType=0`)
- `head` with `unitsPerEm=1200`, `lowestRecPPEM=12`
- `gasp` = 0x0000 for all sizes: **no gridfitting, no anti-aliasing** —
  crisp pixels everywhere (Windows GDI honors this; FreeType ignores gasp
  and renders the exact outlines anyway)
- `maxp` hinting fields zeroed (unhinted font)
- full `name` table: copyright, family/subfamily, PostScript name,
  **license text (ID 13) and license URL (ID 14)**, typographic family/
  subfamily (IDs 16/17)
- a minimal **`prep` table** — see [section 11](#11-technical-notes-outline-tracing-and-the-prep-table-fix)
  for why this is essential

---

## 9. Step 6 — Verify the Result

### 9a. Render test with PIL

```python
from PIL import Image, ImageDraw, ImageFont

font = ImageFont.truetype('DarkDragonSerif-Regular.ttf', 12)
img = Image.new('RGB', (250, 50), (48, 72, 184))  # game's dialogue blue
draw = ImageDraw.Draw(img)
draw.text((2, 2),  "hinterliessen wir insgeheim", font=font, fill=(255,255,255))
draw.text((2, 16), "eine Macht mit der Fähigkeit,", font=font, fill=(255,255,255))
draw.text((2, 30), "das Siegel zu schützen.", font=font, fill=(255,255,255))
img.resize((1000, 200), Image.NEAREST).save('test.png')
```

**Important:** render at exactly **12 px** (or integer multiples: 24, 36…)
to preserve the pixelated look. At those sizes the output is *pixel-identical*
to the game's glyph bitmaps. At other sizes the pixel grid does not align
and edges get anti-aliased (the shapes stay correct, just smoothed).

### 9b. Ground-truth check (pixel-exactness proof)

Render every mapped codepoint at 12 px and compare against the source
bitmap from the ROM:

```python
import numpy as np
from PIL import ImageFont
import build_serif_ttf  # the build script (for extract_glyph + the map)

rom = open('Shining Force - Resurrection of the Dark Dragon (E) (M5).gba', 'rb').read()
font = ImageFont.truetype('DarkDragonSerif-Regular.ttf', 12)

bad = 0
for gi, cp in build_serif_ttf.GLYPH_TO_UNICODE.items():
    src = (build_serif_ttf.extract_glyph(rom, gi) == 1)      # fill pixels
    mask, (ox, oy) = font.getmask2(chr(cp))
    w, h = mask.size
    arr = np.array(mask).reshape(h, w)
    rendered = np.zeros((12, 12), dtype=bool)
    for m in range(h):
        for c in range(w):
            if arr[m, c] > 127 and 0 <= m+oy < 12 and 0 <= c+ox < 12:
                rendered[m+oy, c+ox] = True
    diff = int((rendered != src).sum())
    if diff:
        bad += 1
        print('MISMATCH U+%04X diff=%d' % (cp, diff))
print('mismatches:', bad)   # expected: 0
```

**Expected result: 0 mismatches across all 164 codepoints.** The same check at
24 px and 36 px must show the render is an exact 2×/3× nearest-neighbor
upscale of the source grid. This was verified with FreeType 2.13.2 and
2.14.3 (the version bundled with Pillow).

### 9c. Validate the TTF structure

```python
from fontTools.ttLib import TTFont
font = TTFont('DarkDragonSerif-Regular.ttf')
print(f"Glyphs: {len(font.getGlyphOrder())}")       # 165
print(f"Codepoints: {len(font.getBestCmap())}")     # 164
print(f"unitsPerEm: {font['head'].unitsPerEm}")     # 1200
print(f"Tables: {sorted(font.keys())}")
# Force-decompile all glyphs to verify integrity
for name in font.getGlyphOrder():
    font['glyf'].glyphs[name].expand(font['glyf'])
print("All glyphs OK")
```

---

## 10. Licensing (SIL OFL 1.1) and Naming

The font is released under the **SIL Open Font License, Version 1.1**
(26 February 2007) — the newest version of the OFL. This means anyone may
use, study, modify, embed and redistribute the font (even commercially,
bundled with software), as long as the license travels with the font and
derivative fonts don't use the reserved name.

How it is wired up:

| Where | What |
|-------|------|
| `OFL.txt` (top level, covers all three fonts) | Copyright lines + full verbatim OFL 1.1 text |
| TTF `name` table ID 0 | Copyright notice (includes source attribution to the game) |
| TTF `name` table ID 13 | Full OFL 1.1 license text (Windows record) |
| TTF `name` table ID 14 | License URL: `https://openfontlicense.org` |
| `OS/2.fsType` | 0 = installable embedding permitted |

**Naming.** "Shining Force" is a SEGA trademark, so the font family is
named **Dark Dragon Serif** (from the subtitle *Resurrection of the Dark
Dragon*) — clearly connected to the game, but not using the trademarked
name. The PostScript name is `DarkDragonSerif-Regular`. If you modify the font,
the OFL requires you to rename
it (no Reserved Font Name is declared, but changing the name is the safe
and polite default).

The copyright line keeps a source attribution:

```
Font software (c) 2026 Dark Dragon Serif contributors. Glyph shapes
digitized from the dialogue font of the GBA game 'Shining Force:
Resurrection of the Dark Dragon' (source attribution only; no affiliation
or endorsement). Licensed under the SIL Open Font License, Version 1.1.
```

Note the glyph *shapes* originate from the game — the OFL licenses the
font software you produce from them; it does not grant any rights to the
game itself, its name, or its other assets.

---

## 11. Technical Notes: Outline Tracing and the `prep` Table Fix

### 11a. Why outline tracing instead of one square per pixel

An earlier version of the builder emitted one 4-point square contour per
lit pixel. That renders correctly but produces thousands of contours, large
files, and slow rasterization. The tracing approach (section 8b) produces
the identical pixels with 304 contours total. Two subtleties mattered:

- **Diagonal touches.** Serif fonts have many pixels that touch only at a
  corner (e.g. the tips of serifs, accent strokes). A naive 4-connectivity
  walk splits these into separate contours with a "pinch point", which some
  rasterizers fill incorrectly. Preferring a left turn at junctions joins
  them into one 8-connected outline.
- **Winding.** TrueType uses the nonzero winding rule: outer contours must
  be clockwise, holes counter-clockwise (in y-up space). The tracer directs
  every boundary edge so ink stays on the right, which yields exactly that.

### 11b. The `prep` table fix (important for reproducibility)

**Symptom:** with a completely unhinted TTF (no `fpgm`, no `prep`), FreeType
**silently falls back to its auto-hinter** when loading glyphs with
`FT_LOAD_DEFAULT`. The auto-hinter grid-fits outlines and can move points
by whole pixels — in this font it shifted the accent of **U+00D9 (Ù)** down
by exactly 1 px at 12 ppem, breaking pixel-exactness (4 wrong pixels plus
ink outside the cell). Other renderers (and older FreeType versions) were
unaffected, which made the bug hard to isolate.

**Cause** (FreeType `src/base/ftobjs.c`, `FT_Load_Glyph`):

```c
if ( ( mode == FT_RENDER_MODE_LIGHT && ... ) ||
     ( FT_IS_SFNT( face ) && ttface->num_locations &&
       ttface->font_program_size == 0 &&      /* no 'fpgm' table */
       ttface->cvt_program_size <= 7 ) )       /* no/short 'prep' table */
  autohint = TRUE;
```

**Fix:** the build script adds an 8-byte **`prep` table** containing only
harmless no-op instructions — `SVTCA[y]` / `SVTCA[x]` repeated four times
(`00 01 00 01 00 01 00 01`). These instructions merely point the freedom and
projection vectors along the coordinate axes; they touch no stack, CVT, or
storage, so they change nothing. But their presence makes
`cvt_program_size = 8 > 7`, which disables the auto-hint fallback: FreeType
then uses the exact outline coordinates, and every glyph renders
pixel-perfect. The table is valid TrueType bytecode, so strict interpreters
(Windows DirectWrite/GDI) execute it without complaint.

If you build your own variant of this font, **keep a `prep` table of at
least 8 bytes (or add an `fpgm` table)** — otherwise FreeType-based
renderers (Linux, Android, many apps) may auto-hint and distort pixels.

---

## 12. How the Font Was Found (Reverse Engineering Journey)

For anyone trying to find fonts in *other* ROMs, here is the full journey:

### 12a. First attempts (what didn't work)

- **Pattern searching**: extracting glyph bitmaps from a save state's rendered
  text and searching the ROM for matching byte patterns — failed because the
  font uses a custom 2bpp format, not any standard tile format.
- **Compressed data scan**: scanning for LZ77/RLE/Huffman blocks — the font is
  stored uncompressed.
- **Tile scanning**: rendering ROM regions as 4bpp/8bpp tiles — the 2bpp
  format doesn't align with standard tile boundaries.

### 12b. What worked: code analysis from a save state

1. **Render the screen from the save state.** Decode the mGBA libretro state
   layout (IO registers at `0x400`, palette at `0x800`, OAM at `0xC00`, VRAM at
   `0x1000`, EWRAM at `0x21000`). Render BG0/BG2 tilemaps to see the dialogue
   text on screen.

2. **Find the text buffer.** The rendered dialogue text lives in a
   column-major tiled buffer (26×5 tiles of 8×8 px = 208×40 px) at EWRAM
   `0x17558`, mirrored to VRAM `0xC000`.

3. **Find the text box struct.** Search EWRAM for pointers to the buffer
   address. The struct at EWRAM `0x140CC` contains:
   - `+0x00`: pointer to a ROM jump table (`0x089DEE54`)
   - `+0x14`: script data pointer
   - `+0x18`: text buffer pointer
   - `+0x3C`: current state

4. **Disassemble the jump table handlers.** The jump table at ROM `0x9DEE54`
   contains ~118 Thumb function pointers. Key handlers:
   - `0x44810`: main text drawing loop — reads script bytes, calls the glyph
     lookup, then the glyph renderer
   - `0x3887C`: **char code → glyph data pointer** (reveals font base
     `0x081765E0` and the 36-byte stride)
   - `0x44784`: 2bpp decoder (reveals the 2bpp format)
   - `0x44A64`/`0x44B00`: glyph bitmap → text buffer blitter

5. **Identify helper trampolines.** Functions at `0x760F8`–`0x76128` are
   simple `bx rN` trampolines used for indirect calls through register-held
   function pointers. Recognizing these makes the disassembly much clearer.

### 12c. Tips for other ROMs

- Look for **jump tables** (arrays of odd addresses = Thumb function pointers
  in the `0x08xxxxxx` range) referenced from RAM structs.
- Watch for **`bx rN` trampolines** — games often use them for virtual calls.
- The glyph lookup function usually has a distinctive pattern: shift/mask the
  char code, multiply by the glyph stride, add a base pointer from a literal
  pool.
- **Literal pools** are embedded in Thumb code (often mid-function after
  unconditional branches). Linear disassembly after a pool is misaligned —
  always check `ldr rN, [pc, #imm]` targets manually.

---

## 13. Character Map Reference

Full glyph index → Unicode mapping (also in `build_serif_ttf.py`):

```
Glyph  Char  Unicode   Glyph  Char  Unicode   Glyph  Char  Unicode
  0    space  U+0020    56     a    U+0061   112     Ñ    U+00D1
  1    0      U+0030    57     b    U+0062   113     Ò    U+00D2
  2    1      U+0031    58     c    U+0063   114     Ó    U+00D3
  ...  ...    ...       ...    ...   ...     ...     ...   ...
  10   9      U+0039    81     z    U+007A   121     Ü    U+00DC
  11   !      U+0021    82     ~    U+007E   122     ß    U+00DF
  19   .      U+002E    83     …    U+2026   123     à    U+00E0
  27   A      U+0041    84     ←    U+2190   127     ä    U+00E4
  39   M      U+004D    85     ○    U+25CB   148     ü    U+00FC
  52   Z      U+005A    86     ★    U+2605   151     Œ    U+0152
  53   [      U+005B    87     ,    U+002C   152     œ    U+0153
  55   _      U+005F    88     •    U+2022   153     ¡    U+00A1
                          89     '    U+0027   154     ;    U+003B
                          163    "    U+0022   157     *    U+002A
```

---

## 14. Troubleshooting

| Problem | Cause | Fix |
|---------|-------|-----|
| Spaces render as boxes | Space glyph (index 0) is empty and was skipped | Include empty glyphs in the build (don't filter with `if g.any()`) |
| Glyphs look wrong at small sizes | Non-integer pixel scaling | Render at exactly 12 px (or 24, 36…) |
| **One accented glyph (e.g. Ù) is shifted by 1 px in some apps** | FreeType auto-hint fallback on unhinted fonts | Make sure the TTF has the 8-byte `prep` table (see section 11b); rebuild with the current `build_serif_ttf.py` |
| Missing characters | Character not in the game font | Only `»` is genuinely absent — use a fallback font for it |
| Wrong character appears | Glyph→Unicode map error | Verify with template matching against save-state rendering |
| Font looks smoothed/blurry | Rendered at a non-multiple of 12 px, or with anti-aliasing forced | Render at 12/24/36 px; the `gasp` table already requests no AA on Windows GDI |

---

## Files

Top level of the `DarkDragonFonts/` repository (for users who just want
the fonts) — shared with the other two family members:

| File | Description |
|------|-------------|
| `DarkDragonSerif-Regular.ttf` | The font: 164 codepoints, fill pixels only, pixel-perfect at 12/24/36 px |
| `DarkDragonSerif-Shadow.ttf` | Color (COLR v0) variant, game palette: white fill + dark shadow, for dark backgrounds |
| `DarkDragonSerif-Shadow-Inverted.ttf` | Color (COLR v0) variant for white backgrounds: dark fill + gray shadow |
| `OFL.txt` | SIL Open Font License 1.1 covering all three fonts (also embedded in the TTFs, name ID 13) |
| `README.md` | User-friendly overview and background |

Everything for building and verification lives one level below, in
`build/serif/` (the other fonts have their own `build/mono/` and
`build/sans/` directories):

| File | Description |
|------|-------------|
| `build_serif_ttf.py` | Regular TTF build script (ROM → TTF); needs the game ROM as input |
| `build_shadow_color_ttf.py` | Builds the two COLR v0 color variants (reuses `build_serif_ttf.py`) |
| `make_preview.py` | Regenerates the Regular preview PNG from the TTF (no ROM needed) |
| `make_shadow_preview.py` | Regenerates the Shadow previews; self-checks the composite against the ROM |
| `verify_serif_ttf.py` | Bit-exact verification of all three TTFs against the ROM |
| `check_rendering.py` | FreeType render check: every glyph pixel-exact at 12/24/36/48 px |
| `dark_dragon_serif_font.bin` | The raw 9216-byte font block from the ROM (256 glyphs × 36 bytes) for inspection in a tile editor |
| `HOWTO_Extract_Serif_Font.md` | This guide |
| `*_preview.png` | Preview images |

Related, in the same repository: **Dark Dragon Sans** (the small 8×8
JIS X 0201 debug/credits font, `build/sans/`) and **Dark Dragon Mono**
(the 8×8 menu/status font, `build/mono/`).
