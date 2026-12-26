"""RES/SCRIPT/*.BIN bytecode (interpreter at 0x1407E0; docs/re/text.md).

parse(data) walks the whole file and returns one Ins per character, newline, end or command. Argument layouts come
from the handlers; a wrong one shows up as a ParseError or as a jump into the middle of an instruction.
"""
import struct
from typing import NamedTuple


class ParseError(ValueError):
    pass


class Ins(NamedTuple):
    at: int
    end: int
    kind: str      # "char", "nl", "end", "cmd"
    op: int = -1
    jumps: tuple = ()    # (offset of the u32, target offset)
    strings: tuple = ()  # (offset of the length byte, start, end)


def lead(b):
    return 0x81 <= b <= 0x9F or 0xE0 <= b <= 0xFC


class Reader:
    def __init__(self, data, pos):
        self.data, self.pos = data, pos
        self.jumps, self.strings = [], []

    def u8(self):
        if self.pos >= len(self.data):
            raise ParseError("past the end")
        self.pos += 1
        return self.data[self.pos - 1]

    def skip(self, n):
        self.pos += n
        if self.pos > len(self.data):
            raise ParseError("past the end")

    def u16(self):
        self.skip(2)
        return struct.unpack_from("<H", self.data, self.pos - 2)[0]

    def u32(self):
        self.skip(4)
        return struct.unpack_from("<I", self.data, self.pos - 4)[0]

    def jump(self):
        at = self.pos
        offset = self.u32()
        self.jumps.append((at, (self.pos + offset) & 0xFFFFFFFF))

    def string(self):
        at = self.pos
        n = self.u8()
        self.skip(n)
        self.strings.append((at, at + 1, self.pos))


def condition(r):
    kind = r.u8()
    r.skip(3)  # var u16, compare u8
    r.skip(4 if kind == 0x0A else 2)


def choices(r, op):
    """Ops 16 (label), 17 (jump only), 18 (conditional label), chained while the next byte is one of them."""
    count = 0
    while True:
        if op == 0x18:
            condition(r)
        if op != 0x17:
            r.string()
        r.jump()
        count += 1
        op = r.u8()
        if not (0x16 <= op <= 0x18):
            return
        if count >= 5:
            raise ParseError("more than 5 choices")


def command(r, op):
    if op in (0x00, 0x01):
        r.jump()
    elif op == 0x03:
        if r.u8() == 0:
            r.jump()
    elif op in (0x0A, 0x0B):
        r.skip(3)
        r.skip(4 if op == 0x0A else 2)
        r.jump()
    elif op == 0x0C:
        mode = r.u8()
        r.skip(3)
        if mode == 3:
            r.jump()
    elif op == 0x14:
        while True:
            r.skip(8)
            r.jump()
            if r.u8() != 0x14:
                break
    elif op in (0x16, 0x17, 0x18):
        choices(r, op)
    elif op == 0x1E:
        for _ in range(17):
            r.jump()
        r.skip(1)
    elif op == 0x1F:
        r.string()
        r.skip(2)
    elif op in (0x20, 0x21, 0x46, 0x57, 0x5A):
        r.skip(1)
    elif op == 0x23:
        # Handler reads 2 bytes, but it switches to training and S03_02ROUKA.BIN stores only one ("ff 23 00 ff").
        r.skip(2 if r.data[r.pos + 1:r.pos + 2] != b"\xff" else 1)
    elif op in (0x48, 0x34, 0x49):
        r.skip(2)
    elif op in (0x32, 0x33, 0x38):
        r.skip(6)
    elif op in (0x35, 0x36, 0x37):
        r.skip(4)
    elif op == 0x3C:
        r.skip(2)
        kind = r.u8()
        r.skip(1 if kind in (0, 1) else 2 if kind == 2 else 0)
    elif op == 0x3D:
        r.skip(5)
    elif op == 0x4A:
        if r.u8() == 0:
            r.skip(2)
        else:
            r.skip(2)
            r.jump()
    elif op == 0x4B:
        sub = r.u8()
        if sub in (1, 4):
            r.skip(1)
        elif sub == 2:
            r.skip(4)
        elif sub == 3:
            r.string()
    elif op == 0x50:
        flags = r.u8()
        r.skip(1)
        if flags & 3 != 1:
            r.skip(5)
        r.skip(2)
    elif op == 0x51:
        r.string()
        r.skip(12)
    elif op == 0x52:
        flags = r.u8()
        if flags & 0x40:
            r.string()
        else:
            r.skip(1)
        r.skip(6 if flags & 1 else 4)
    elif op == 0x53:
        r.string()
        r.skip(5)
        kind = r.u8() & 0x0E
        if kind == 4:
            r.skip(2)
        elif kind == 6:
            r.skip(4)
        elif kind == 8:
            r.skip(4 if 1 <= r.u8() <= 4 else 2)
    elif op == 0x54:
        flags = r.u8()
        if flags & 0x40:
            r.string()
        else:
            r.skip(2)
        r.skip((6, 4, 4, 0)[flags & 3])
    elif op == 0x55:
        flags = r.u8()
        r.string()
        if not flags & 1:
            r.skip(8)
    elif op == 0x56:
        r.skip(1)
        if r.u8() & 3 < 2:
            r.skip(4)
    elif op == 0x59:
        if not r.u8() & 1:
            r.string()
            r.skip(4)
    elif op == 0x64:
        at = r.pos
        n = r.u8() & 0x7F  # bit 7 is a flag
        r.skip(n)
        r.strings.append((at, at + 1, r.pos))
    elif op in (0x58, 0x69, 0x6A):
        r.skip(3)
    elif op == 0x65:
        r.skip(4)
    elif op == 0x66:
        r.skip(10)
    elif op == 0x67:
        if r.u8() < 3:
            r.skip(3)
    elif op == 0x68:
        if r.u8() != 1:
            r.skip(6)
    elif op in (0x6B, 0x6E):
        r.skip(2)
    elif op == 0x6C:
        r.skip(4)
    elif op == 0x6D:
        if r.u8():
            r.skip(9)
    elif op in (0x6F, 0x70, 0x71):
        r.skip(1)
        r.string()
    elif op == 0x78:
        r.skip(5)
    elif op == 0x79:
        r.skip(3)
    elif op == 0x7A:
        r.string()
    elif op == 0x82:
        r.skip(1)
    elif op in (0x02, 0x22, 0x24, 0x25, 0x26, 0x3E, 0x47, 0x4C) or op not in HANDLED:
        pass
    else:
        raise ParseError(f"unknown op {op:02x}")


# ops whose jump-table entry is a real handler; every other op below 0x83 falls through with no arguments
HANDLED = frozenset(int(x, 16) for x in (
    "00 01 02 03 0a 0b 0c 14 16 17 18 1e 1f 20 21 22 23 24 25 26 32 33 34 35 36 37 38 3c 3d 3e 46 47 48 49 4a 4b "
    "4c 50 51 52 53 54 55 56 57 58 59 5a 64 65 66 67 68 69 6a 6b 6c 6d 6e 6f 70 71 78 79 7a 82").split())


def step(data, at):
    b = data[at]
    if b == 0x00:
        return Ins(at, at + 1, "end")
    if b == 0x0A:
        return Ins(at, at + 1, "nl")
    if b == 0xFF:
        r = Reader(data, at + 1)
        op = r.u8()
        if op >= 0x83:
            raise ParseError(f"op {op:02x} out of range")
        command(r, op)
        return Ins(at, r.pos, "cmd", op, tuple(r.jumps), tuple(r.strings))
    if lead(b):
        if at + 1 >= len(data) or data[at + 1] < 0x40:
            raise ParseError("bad second byte")
        return Ins(at, at + 2, "char")
    if 0x20 <= b <= 0x7E or 0xA1 <= b <= 0xDF:  # the reader takes any non-SJIS-lead byte as a half-width char
        return Ins(at, at + 1, "char")
    raise ParseError(f"stray byte {b:02x}")


def parse(data):
    out, at = [], 0
    while at < len(data):
        try:
            ins = step(data, at)
        except ParseError as e:
            last = [f"{i.op:02x}@{i.at:x}" for i in out if i.kind == "cmd"][-3:]
            raise ParseError(f"{e} at {at:#x} (after {' '.join(last)})") from None
        out.append(ins)
        at = ins.end
    return out
