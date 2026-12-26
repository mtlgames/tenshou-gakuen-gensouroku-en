"""BATTLE/MAP/*.BIN ("BATL"): the battle script VM (interpreter at 0x128DA8) and the map's text strings.

Header u32s: [5] table of [6] phases, 0x40 bytes each, +8 = offset of the phase's event script (0 = none), at the end
of the file; [7] opening script (0 = none), [9]..[14] title and win/lose strings, [23] end of that block (16-aligned).
Script commands are `ff op u16 length ...` (length counts itself), except the flow ops below and ff 72 (newline).
"""
import struct

import scr

EVENTS = 5
STRINGS = range(9, 15) # header words pointing at the NUL-terminated strings
END = 23                # header word: first byte after the string block


def header(data, i):
    return struct.unpack_from("<I", data, 4 * i)[0]


def step(data, at):
    b = data[at]
    if b == 0x0A:
        return scr.Ins(at, at + 1, "end")
    if b != 0xFF:
        if scr.lead(b):
            return scr.Ins(at, at + 2, "char")
        if 0x20 <= b <= 0x7E or 0xA1 <= b <= 0xDF:  # half-width, as scr.py reads it: the English of a built disc
            return scr.Ins(at, at + 1, "char")
        raise scr.ParseError(f"stray byte {b:02x}")
    op = data[at + 1]
    r = scr.Reader(data, at + 2)
    if op == 0x72:
        return scr.Ins(at, r.pos, "nl", op)
    if op in (0x00, 0x01):
        r.jump()
    elif op in (0x0A, 0x0B):
        r.skip(5)
        r.jump()
    elif op in (0x0C, 0x0D):
        r.skip(2)
        r.jump()
    elif op == 0x14:  # choices: label, jump, "another one follows" byte
        while True:
            r.string()
            r.jump()
            if r.u8() != 0x14:
                break
    elif op != 0x02:
        n = r.u16()
        if n < 2:
            raise scr.ParseError(f"op {op:02x} with length {n}")
        r.skip(n - 2)
    return scr.Ins(at, r.pos, "cmd", op, tuple(r.jumps), tuple(r.strings))


def events(data):
    """(place of the pointer, start) of each event script, played in the middle or at the end of the battle."""
    records = range(header(data, EVENTS) + 8, header(data, EVENTS) + 8 + 0x40 * header(data, EVENTS + 1), 0x40)
    found = [(at, struct.unpack_from("<I", data, at)[0]) for at in records]
    return [(at, start) for at, start in found if start]


def scripts(data):
    """(start, stop) of the opening script and the event scripts, which are the last thing in the file."""
    out = [(header(data, 7), header(data, STRINGS[0]))] if header(data, 7) else []
    starts = sorted({start for _, start in events(data)})
    return out + list(zip(starts, [*starts[1:], len(data)]))


def parse(data):
    """The instructions of all the map's scripts; [] for a map without one."""
    out = []
    for at, stop in scripts(data):
        while at < stop and any(data[at:stop]):  # zeros fill up the last bytes
            try:
                out.append(step(data, at))
            except scr.ParseError as e:
                raise scr.ParseError(f"{e} at {at:#x}") from None
            at = out[-1].end
    return out


def strings(data):
    """(header word, start, end without the NUL) of each title / condition string."""
    out = []
    for i in STRINGS:
        start = header(data, i)
        out.append((i, start, data.index(b"\0", start)))
    return out
