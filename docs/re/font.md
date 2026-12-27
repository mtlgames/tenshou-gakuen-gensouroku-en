# Fonts and text drawing

Verified in-game with the marker build (`tools/marker.py`). Addresses are v2.01 (ELF file offset + 0xFF000).

| File | Glyph | Order | Size |
|---|---|---|---|
| `RES/FONT/SCE24I26.GF` | 26x26, 338 bytes, 4bpp low nibble first | JIS X 0208 grid, `(row-1)*94 + (cell-1)`, 8836 glyphs, unused = `・` | 2986568 |
| `RES/FONT/RUBY.GF` | 12x12, 72 bytes | 266 glyphs: symbols, digits, Latin, kana | 19152 |

Both are the only text fonts; every other letter on screen is a graphic. One-byte ASCII 0x21-0x7E maps to row 90 of
the grid (`glyph = 89*94 + c - 0x21`, 0x109808), which `tools/font.py` fills with PT Serif Bold. Glyph pixels index
a 16-colour palette of greys with alpha (ELF 0xA88C0).

## Routines

| Address | What |
|---|---|
| 0x109A18 (x, y, z, size, string, colour) | draws a string, `0A` = new line; ~120 callers |
| 0x139520, same arguments | the same, clipped to a window; ~50 callers |
| 0x1392E8 (x, y, z, size, line gap, bytes per line, string) | description box, breaks lines itself (shop) |
| 0x132C90 (x, y, bytes per line, string) | same, size 24, step 28 (formation) |
| 0x1405D8, 0x14C7xx | readers that fill the message window at 0x1ED108: script text, text the game composes |
| 0x14B7DC, 0x147Axx | draw the message window / the backlog |
| 0x128DA8 -> 0x129F98, 0x12Bxxx | battle messages: struct 0x1E9540 |
| 0x192C1C | strlen; ~45 places centre text with it |

The screen is 640x448.

## The engine patch (`asm/vwf.asm`, `asm/name_entry.asm`, assembled by `tools/exe.py`)

- **Proportional letters.** `font.widths()` gives each ASCII character 26ths of the font size. A string with no Latin
  letter keeps the original half-cell advance, spaces included, so number columns stay aligned.
- **Message window:** 64 characters per line instead of 36 (the ruby arrays gave the room; ruby is no longer drawn).
  A line that reaches 64 characters breaks by itself, in the middle of a word: store line breaks.
- **Battle messages:** still 36 characters per line; colour runs start at the measured width of the text before them.
- **Comma in the extras' lists:** they are CSV files, so `extract.stored` writes a comma as `` ` ``, which the font draws as one.
- **Descriptions:** `wrap_line` breaks at spaces.
- **Centred text:** `vwf_cells` replaces strlen; questions at a fixed x go through `centred_general`/`centred_clipped`.
  A line wider than its box wraps the unsigned centring math and lands off screen: an "empty" window means too wide.
- **Boxes changed:** place name plate and battle description banner at size 20, shop description 4 lines at size 22,
  party setup description 5 lines at size 22, shop exchange page's item name box 48 pixels wider.
- **Wide skill names** (over 182 units, up to 234): `fields.py` puts a byte 02 before the long text; the two text routines
  then draw it at three quarters of the size (`begin_general`, `begin_clipped`), `vwf_cells` measures it so. Inside a
  sentence ("Learned %s") the byte is dropped and the name has full size.
- **Centred text:** x = (box - width) >> 1 without a sign in the original, so a text wider than its box is nowhere on the
  screen. `box_label` shrinks those of the 102-pixel boxes (shop options, page titles, character names; affinity
  reading). `tools/debug/drawn.lua` logs such a text as OFFSCREEN and `tools/coverage.py` fails on it.
- **Long texts:** `text.md`, "Text that grows".
- **Full name as a form of address:** the two composers (0x144194 messages, 0x12923C battle) print `%s %s%s` with
  given and family swapped (D1: Western order).
- **Name entry:** one page of Latin letters; 6 letters for the family and the given name, 10 for the nickname,
  20 for the ranking. L1/R1 and the page tabs are off.
- **Room:** code and buffers sit in the old kanji page of name entry, 0x1C1CE0-0x1C2800; 0x1C2800-0x1C3DFF is
  still free (`warp.lua` uses 0x1C3E00-0x1C3F5F as scratch; live tables start at 0x1C3F60).
