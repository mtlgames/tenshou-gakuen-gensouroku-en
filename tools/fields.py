"""Text in fixed-size fields: the names of SYSTEM.DAT, speaker names and the strings of the executable.

English that fits stays in its field. Longer English goes to a list of long texts in SYSTEM.DAT, which the game keeps
in memory, and the field gets a three-byte code for it: 01, then a quarter of its offset in the list as two 7-bit numbers
(high bits set, so neither byte is 0). asm/vwf.asm puts the long text back where strings are drawn, measured, wrapped
or used as a format (long_text). A long text that starts with 02 is a skill name wider than its field: drawn at three
quarters of the size when it stands alone (begin_general), in full size within a sentence.

SYSTEM.DAT's descriptions are pointed to, so they are simply written again after the list."""
import struct

import boxes_px
import font
import textfmt

POOL = 0x20449        # SYSTEM.DAT: first description; the descriptions are the last thing in the file
LONG_BASE = 0x2044C   # the list of long texts, over the old descriptions
LONG_LIMIT = 0x10000  # 14 bits of offset / 4
# strings the code copies with a fixed number of bytes, the Japanese's: characters that arrive with the end mark
COPIED = {0xC9040: 24, 0xC90C0: 8, 0xC90E8: 26, 0xC91E0: 22}
POINTERS = ((0x7D00, 0x40, 300, 0x3C), (0xC800, 0x3C, 1000, 0x38))  # item and skill tables: start, step, count, field


class LongTexts:
    def __init__(self):
        self.data, self.at = bytearray(), {}

    def code(self, raw):
        if raw not in self.at:
            self.at[raw] = len(self.data) // 4
            self.data += raw + bytes(4 - len(raw) % 4)
            assert len(self.data) <= LONG_LIMIT, "too many long texts"
        n = self.at[raw]
        return bytes([1, 0x80 | n & 0x7F, 0x80 | n >> 7])


def system_room(start, length):
    """Bytes a SYSTEM.DAT name may use, without its NUL. length: of the Japanese."""
    if start < 0x7D00:
        return 7   # characters, 0x140 each: the next field is at +8
    if start < 0x1B260:
        return 15  # items and skills
    return length


def exe_room(data, start, length):
    """Strings of the executable are 8-aligned; the ranking's names are char[24]."""
    if 0xAD000 <= start < 0xAD200:
        return 23
    if start in COPIED:
        return COPIED[start]
    for align in (8, 4):  # 4: numbers follow
        room = (length + align) // align * align - 1
        if start % align == 0 and not any(data[start + length:start + room + 1]):
            return room
    return length


def put(out, start, room, text, longs, small=False):
    raw = textfmt.encode(text, "exe")
    if small:
        raw = b"\x02" + raw
    if small or len(raw) > room:
        raw = longs.code(raw)
        assert len(raw) <= room, f"{start:#x}: no room for a long text"
    out[start:start + room + 1] = raw.ljust(room + 1, b"\0")


def shortened(texts, room, longs):
    """texts with every one over room bytes moved to the long texts."""
    out = {}
    for ident, text in texts.items():
        raw = textfmt.encode(text, "exe")
        out[ident] = text if len(raw) <= room else f"[x:{longs.code(raw).hex()}]"
    return out


def speakers(texts, longs):
    """Names of an ADVLIST.BIN: the game copies each into char[7]."""
    return shortened(texts, 6, longs)


def executable(data, spans, texts, longs):
    out = bytearray(data)
    for s in spans:
        if texts.get(f"{s.start:06x}"):
            put(out, s.start, exe_room(data, s.start, s.end - s.start), texts[f"{s.start:06x}"], longs)
    return bytes(out)


def system(data, spans, texts, longs):
    """Call it last: it stores the long texts."""
    out, pool = bytearray(data[:POOL]), {}
    for s in spans:
        text = texts.get(f"{s.start:06x}")
        if s.start >= POOL:
            pool[s.start] = textfmt.encode(text, "exe") if text else data[s.start:s.end]
        elif text:
            box = boxes_px.box("system", {"id": f"{s.start:06x}", "kind": "system", "jp": ""})
            small = box is not None and box.group in boxes_px.SMALL and font.measure(text, font.CELL) > box.units
            put(out, s.start, system_room(s.start, s.end - s.start), text, longs, small)
    out = out.ljust(LONG_BASE, b"\0") + longs.data
    moved = {}
    for start, raw in pool.items():
        moved[start] = len(out)
        out += raw + b"\0"
    for table, step, count, field in POINTERS:
        for at in range(table + field, table + step * count, step):
            old = struct.unpack_from("<I", out, at)[0]
            # an unused record points at a NUL
            struct.pack_into("<I", out, at, moved.get(old, POOL - 1))
    return bytes(out) + bytes(-len(out) % 16)
