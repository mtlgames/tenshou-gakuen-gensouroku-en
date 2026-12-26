# Fonts

Verified by rendering the glyphs (4bpp, low nibble first); file names in the ELF at 0x1BDE68.

| File | Glyph | Order | Size |
|---|---|---|---|
| `RES/FONT/SCE24I26.GF` | 26x26, 338 bytes | full JIS X 0208 grid, `(row-1)*94 + (cell-1)`, 8836 glyphs, unused = `・` | 2986568 = 8836 x 338 |
| `RES/FONT/RUBY.GF` | 12x12, 72 bytes | 266 glyphs: symbols, digits, Latin, kana | 19152 |

Full-width Latin exists in both. Not traced yet (phase 5): the glyph draw routine (0x14F800 takes each character),
the advance width, and whether single-byte ASCII is accepted. The ELF also has a gaiji lookup at 0x14F068.
