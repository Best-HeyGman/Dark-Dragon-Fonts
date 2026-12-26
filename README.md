# Dark Dragon Fonts

**Dark Dragon Fonts** is a family of three pixel-exact TrueType digitizations
of the fonts found in the Game Boy Advance game *Shining Force: Resurrection
of the Dark Dragon* (2004) — bundled together as one font family. All glyphs
are traced pixel-for-pixel from the original game data, so the fonts stay
crisp at their native pixel sizes and every integer multiple.

The family name comes from the game's subtitle ("Resurrection of the Dark
Dragon") — an obvious connection to the game without using the trademarked
name. The three member fonts keep their individual names:

| Font | File(s) | What it is | Native size |
|---|---|---|---|
| **Dark Dragon Serif** | `DarkDragonSerif-Regular.ttf` | The large serif **dialogue font** (proportional, 164 characters, full Latin-1 accents) | 12 px |
| **Dark Dragon Serif Shadow** | `DarkDragonSerif-Shadow.ttf` | Color font (COLR v0) with the game's original look: white fill + dark drop shadow, for dark backgrounds | 12 px |
| **Dark Dragon Serif Shadow Inverted** | `DarkDragonSerif-Shadow-Inverted.ttf` | Color font mirrored for light backgrounds: dark fill + gray shadow | 12 px |
| **Dark Dragon Mono** | `DarkDragonMono-Regular.ttf` | The monospaced **menu/status font** (the green `NAME`/`RANG`/`LV`/`EF` panels, 159 characters) — great for CLI and terminal use | 8 px |
| **Dark Dragon Sans** | `DarkDragonSans-Regular.ttf` | The **sans-serif UI font** for debug menu, credits and plain text (JIS X 0201 charset: yen sign, overline, halfwidth katakana; 153 characters) — the most conventional text face of the family | 8 px |

- **License:** SIL Open Font License 1.1 — one `OFL.txt` covers all fonts
  (also embedded in each TTF, name ID 13)
- **Crisp at:** every integer multiple of the native size (8/16/24/32 px for
  the 8 px fonts, 12/24/36/48 px for the serif font)
- **Verified:** every glyph is bit-exact against the original ROM data and
  pixel-exact through the FreeType renderer; the menu font is additionally
  verified pixel-exact against an actual in-game screen

## The fonts

### Dark Dragon Serif — dialogue

The game's dialogue font: a variable-width 12×12 serif design with a full
Latin-1 accent set (ä ö ü ß Å Æ Ç …), Œ/œ, ¿/¡, typographic quotes, the CJK bracket set
「」『』【】, ª and $. `DarkDragonSerif-Regular.ttf` is the clean monochrome version
(fill letterforms only). The two **Shadow** variants are COLR v0 color fonts
that reproduce the game's two-color look (fill + hard drop shadow) with the
shadow in its own color; renderers without COLR support fall back to the
clean fill-only shapes.

![Serif preview](build/serif/DarkDragonSerif_preview.png)
![Serif Shadow preview](build/serif/DarkDragonSerif-Shadow_preview.png)
![Serif Shadow Inverted preview](build/serif/DarkDragonSerif-Shadow-Inverted_preview.png)

### Dark Dragon Mono — menu/status

The monospaced 8×8 font of the green status and menu panels: every glyph has
the same 8 px advance and the game lays text out in fixed columns, which
makes it a natural fit for terminals, CLIs and tables. Letterforms are the
white fill strokes only (the gray outline seen in-game is a rendering
effect of the game, not part of the font).

Five symbolic glyphs remain unidentified and are mapped to the Private
Use Area (U+E000–U+E004) — see `build/mono/build_mono_ttf.py` for details.

![Mono preview](build/mono/DarkDragonMono_preview.png)

### Dark Dragon Sans — debug/credits UI

The game's sans-serif UI font: bold Gothic-style 8×8 letterforms used for
the debug menu, the credits/staff roll and plain-text UI. Its charset is
JIS X 0201 (yen sign instead of backslash, overline instead of tilde,
halfwidth katakana) — shape-honest Unicode mappings. Also monospaced in
metrics (8 px advance per glyph).

![Sans preview](build/sans/DarkDragonSans_preview.png)

## Repository layout

```
DarkDragonSerif-Regular.ttf          the fonts (top level, ready to install)
DarkDragonSerif-Shadow.ttf
DarkDragonSerif-Shadow-Inverted.ttf
DarkDragonMono-Regular.ttf
DarkDragonSans-Regular.ttf
OFL.txt                              SIL Open Font License 1.1 (all fonts)
README.md                            this file
build/                               everything for building & verification
├── serif/                           Dark Dragon Serif: builders, checks,
│   ├── build_serif_ttf.py             HOWTO, previews, raw ROM font block
│   ├── build_shadow_color_ttf.py
│   ├── verify_serif_ttf.py
│   ├── check_rendering.py
│   ├── make_preview.py / make_shadow_preview.py
│   ├── HOWTO_Extract_Serif_Font.md
│   ├── dark_dragon_serif_font.bin
│   └── *_preview.png
├── mono/                            Dark Dragon Mono: same set of files
│   └── (incl. check_screen.py — pixel-exact check against a savestate)
└── sans/                            Dark Dragon Sans: same set of files
```

To rebuild the fonts you need the (copyrighted) game ROM — it is **not**
included in this repository. Each `build/<font>/HOWTO_*.md` documents the
extraction and build for its font; all builds are deterministic (rebuilding
the same ROM yields byte-identical TTFs).

## Verification

Every font ships with its own check scripts in `build/<font>/`:

- `verify_*.py` — bit-exact comparison of all glyph outlines against the
  original ROM data, plus metrics and structure checks
- `check_rendering.py` — renders every glyph with the actual FreeType
  renderer at the native size and integer multiples; 0 differing pixels
- `build/mono/check_screen.py` — reconstructs the in-game status screen
  from a savestate and compares it pixel-for-pixel with the TTF rendering
  (319 text tiles, 0 differing pixels)

## License

SIL Open Font License, Version 1.1 — see `OFL.txt` (covers all fonts in
this repository; the full license text is also embedded in each TTF).
The glyph shapes are digitized from the game named above (source
attribution only; no affiliation or endorsement). *Shining Force* is a
trademark of Sega. The font software itself is released under the OFL and
can be used, studied, modified and redistributed freely under its terms.
