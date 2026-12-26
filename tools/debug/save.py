"""Save editor for a game-written card (docs/re/debug.md §Save data).

    python -X utf8 tools/debug/save.py IN.ps2 OUT.ps2 [--slot 1] [--money N] [--family 名] [--given 名] [--nick 名]
"""
import argparse
import struct

from mc import Card

FILE = "BISLPM-65598/BISLPM-65598"
SLOT0, SLOT = 0x2C00, 0xC00
MONEY = (0x0C, 0x24)  # slot-list copy, and the one the game loads into 0x1DB160
NAMES = {"family": (0xA76, 7), "given": (0xA7D, 7), "nick": (0xA84, 11)}  # offset, bytes incl. NUL


def checksum(block):
    """Sum of the block's u32 words after the magic and the checksum itself (ELF 0x112920)."""
    return sum(struct.unpack(f"<{len(block) // 4 - 2}I", block[8:])) & 0xFFFFFFFF


def edit(data, slot, money=None, **names):
    at = SLOT0 + (slot - 1) * SLOT
    block = bytearray(data[at:at + SLOT])
    if block[:4] != b"SCR1":
        raise ValueError(f"slot {slot} is empty")
    if struct.unpack_from("<I", block, 4)[0] != checksum(block):
        raise ValueError(f"slot {slot}: checksum mismatch, the layout is not what this editor expects")
    if money is not None:
        for off in MONEY:
            struct.pack_into("<I", block, off, money)
    for key, text in names.items():
        if text is None:
            continue
        off, size = NAMES[key]
        raw = text.encode("cp932")
        if len(raw) >= size:
            raise ValueError(f"--{key}: at most {(size - 1) // 2} full-width characters")
        block[off:off + size] = raw.ljust(size, b"\0")
    struct.pack_into("<I", block, 4, checksum(block))
    return data[:at] + bytes(block) + data[at + SLOT:]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("card")
    ap.add_argument("out")
    ap.add_argument("--slot", type=int, default=1)
    ap.add_argument("--money", type=int)
    for key in NAMES:
        ap.add_argument(f"--{key}")
    a = ap.parse_args(argv)
    card = Card(a.card)
    card.write(FILE, edit(card.read(FILE), a.slot, a.money, **{k: getattr(a, k) for k in NAMES}))
    card.save(a.out)


if __name__ == "__main__":
    main()
