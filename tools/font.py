"""The English font: proportional Latin glyphs drawn into row 90 of SCE24I26.GF (docs/re/font.md).

glyphs() -> ({code: 338 glyph bytes}, 128 widths). Widths are in font pixels (26 = one full-width cell); the engine
patch (asm/vwf.asm) scales them to the size a string is drawn at, with the rounding in advance().
"""
import functools
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
FONT, SIZE = ROOT / "fonts/PT_Serif-Web-Bold.ttf", 21
CELL = 26
BASELINE = 21       # of the original Latin glyphs
LEFT = 2            # room for the outline
DIGIT = CELL // 2   # digits keep the original half-cell advance, so number columns stay aligned
FIRST_GLYPH = 89 * 94 - 0x21  # glyph index = this + ASCII code

# The 16 colours of the text palette (ELF 0x1A78C0) as (grey, alpha of 128).
CLUT = [(0, 0), (0, 25), (0, 51), (0, 76), (0, 102), (51, 51), (51, 76), (51, 102), (51, 128), (102, 76), (102, 102),
        (102, 128), (153, 102), (153, 128), (204, 128), (255, 128)]


@functools.cache
def index(ink, halo):
    """Palette index nearest to white ink of this coverage over a dark outline of that coverage (0-255 each)."""
    alpha = 128 * max(ink, halo * 0.8) / 255
    return min(range(16), key=lambda i: ((CLUT[i][0] - ink) / 255) ** 2 + ((CLUT[i][1] - alpha) / 128) ** 2)


def draw(font, char):
    """(26x26 palette indices, advance) of one character."""
    advance = round(font.getlength(char) + 0.4)
    x = LEFT
    if char.isdigit():
        x += (DIGIT - advance) // 2
        advance = DIGIT
    ink = Image.new("L", (CELL, CELL))
    ImageDraw.Draw(ink).text((x, BASELINE), char, 255, font, anchor="ls")
    halo = ink.filter(ImageFilter.MaxFilter(3)).filter(ImageFilter.GaussianBlur(0.7))
    return [index(a, b) for a, b in zip(ink.getdata(), halo.getdata())], advance


def glyphs():
    font = ImageFont.truetype(str(FONT), SIZE)
    out, widths = {}, [DIGIT] * 128
    for code in range(0x20, 0x7F):
        px, widths[code] = draw(font, chr(code).replace("`", ","))      # ` is the comma of CSV files (extract.stored)
        out[code] = bytes(px[i] | px[i + 1] << 4 for i in range(0, len(px), 2))
    widths[0x20] = 6
    del out[0x20]
    return out, widths


def patch(data):
    """SCE24I26.GF with the English glyphs."""
    out = bytearray(data)
    for code, raw in glyphs()[0].items():
        at = (FIRST_GLYPH + code) * len(raw)
        out[at:at + len(raw)] = raw
    return bytes(out)


@functools.cache
def widths():
    return tuple(glyphs()[1])


def advance(code, size=24):
    """Pixels the engine moves after a one-byte character (asm/vwf.asm, vwf_scale)."""
    return (widths()[code] * size + CELL // 2) // CELL


@functools.lru_cache(100000)
def measure(text, size=24):
    """Width in screen pixels of one line at a font size; other characters are full-width."""
    return sum(advance(ord(c), size) if ord(c) < 0x80 else size for c in text)
