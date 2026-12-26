"""Game text <-> the strings in script/: cp932 characters plus bracket tokens.

kind "scn" (scenario script): [n] line break (ff 4c), [w] wait for a button, then a fresh window (0a), [p:N] pause, [r:..] ruby reading, [c:hex] any
other command inside a sentence. "btl" (battle script): [n] is ff 72. "exe" and "txt": [n] is LF or CRLF.
"""
import re
import struct

import scr

TOKEN = re.compile(r"\[(n|w|p:\d+|r:[^\[\]]*|c:(?:[0-9a-f]{2})+|x:(?:[0-9a-f]{2})+)\]")
BATTLE_RUBY = struct.Struct("<BBHI")  # ff 76, length without these two bytes, 1; then the reading and a NUL
NEWLINE = {"scn": b"\xff\x4c", "btl": b"\xff\x72", "exe": b"\x0a", "txt": b"\x0d\x0a"}


def chars(raw):
    """Plain cp932 bytes to text; a character that doesn't encode back the same way is written [x:hex]."""
    out, at = [], 0
    while at < len(raw):
        piece = raw[at:at + (2 if scr.lead(raw[at]) else 1)]
        try:
            s = piece.decode("cp932")
            same = s.encode("cp932") == piece and s not in "[]"
        except UnicodeError:
            same = False
        out.append(s if same else f"[x:{piece.hex()}]")
        at += len(piece)
    return "".join(out)


def command(raw):
    """One inline command as a token."""
    if raw == b"\xff\x4c":
        return "[n]"
    if raw[1] == 0x49 and len(raw) == 4:
        return f"[p:{struct.unpack_from('<H', raw, 2)[0]}]"
    if raw[1:3] == b"\x4b\x03":
        ruby = chars(raw[4:])
        if "[" not in ruby:
            return f"[r:{ruby}]"
    if raw[1] == 0x76 and raw[4:8] == b"\1\0\0\0" and raw[-1] == 0:
        ruby = chars(raw[8:-1])
        if "[" not in ruby:
            return f"[r:{ruby}]"
    return f"[c:{raw.hex()}]"


def plain(raw, kind):
    """Raw bytes of a string with no commands (NUL-terminated, choice label, text file)."""
    return "[n]".join(chars(part) for part in raw.split(NEWLINE[kind]))


def encode(text, kind):
    out, at = bytearray(), 0
    for m in TOKEN.finditer(text):
        out += text[at:m.start()].encode("cp932")
        at = m.end()
        name, _, arg = m.group(1).partition(":")
        if name == "n":
            out += NEWLINE[kind]
        elif name == "w":
            out += b"\x0a"
        elif name == "p":
            out += b"\xff\x49" + struct.pack("<H", int(arg))
        elif name == "r":
            ruby = arg.encode("cp932")
            if kind == "btl":
                out += BATTLE_RUBY.pack(0xFF, 0x76, len(ruby) + 7, 1) + ruby + b"\0"
            else:
                out += b"\xff\x4b\x03" + bytes([len(ruby)]) + ruby
        else:
            out += bytes.fromhex(arg)
    rest = text[at:]
    if "[" in rest or "]" in rest:
        raise ValueError(f"unknown token in {text!r}")
    return bytes(out + rest.encode("cp932"))
