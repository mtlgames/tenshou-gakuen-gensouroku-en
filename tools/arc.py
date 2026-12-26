"""IMAGE.BIN reader (the game's ARC archive) on the original disc image.

usage: python -X utf8 tools/arc.py list                 # sector, size, name of every entry
       python -X utf8 tools/arc.py x OUTDIR [NAME_RE]   # extract matching entries

Layout: "ARC ", u32 count, u32 header end, u32 0; count x (u32 name offset, u32 sector,
u32 size, u32 0); NUL-terminated names. Offsets and sectors are relative to IMAGE.BIN.
"""
import os
import re
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ISO = os.path.join(ROOT, "rom", "Tenshou Gakuen Gensouroku (Japan) (v2.01).iso")
IMAGE_LBA = 1056


def entries(f, base=IMAGE_LBA * 2048):
    f.seek(base)
    magic, count, end, _ = struct.unpack("<4sIII", f.read(16))
    assert magic == b"ARC ", magic
    f.seek(base)
    head = f.read(end)
    out = []
    for i in range(count):
        name_off, sector, size, zero = struct.unpack_from("<IIII", head, 16 + 16 * i)
        assert zero == 0, (i, zero)
        name = head[name_off:head.index(b"\0", name_off)].decode("cp932")
        out.append((name, sector, size))
    return out


def read(f, entry, base=IMAGE_LBA * 2048):
    f.seek(base + entry[1] * 2048)
    return f.read(entry[2])


def pack(src, dst, replace=None, base=0):
    """Rewrite the archive in src to the file dst. replace: {entry name: new bytes}; other entries are copied."""
    replace = replace or {}
    found = entries(src, base)
    unknown = set(replace) - {e[0] for e in found}
    assert not unknown, f"not in the archive: {sorted(unknown)}"
    names = [e[0].encode("cp932") + b"\0" for e in found]
    end = 16 + 16 * len(found)
    offsets = []
    for name in names:
        offsets.append(end)
        end += len(name)
    sector = -(-end // 2048)
    table = bytearray()
    dst.seek(sector * 2048)
    for entry, offset in zip(found, offsets):
        data = replace[entry[0]] if entry[0] in replace else read(src, entry, base)
        table += struct.pack("<IIII", offset, sector, len(data), 0)
        dst.write(data + bytes(-len(data) % 2048))
        sector += -(-len(data) // 2048)
    dst.seek(0)
    dst.write(struct.pack("<4sIII", b"ARC ", len(found), end, 0) + table + b"".join(names))


def main(argv):
    with open(ISO, "rb") as f:
        found = entries(f)
        if argv[0] == "list":
            for name, sector, size in found:
                print(sector, size, name)
            return
        out, pattern = argv[1], argv[2] if len(argv) > 2 else ""
        for entry in found:
            if re.search(pattern, entry[0]):
                path = os.path.join(out, *entry[0].replace("\\", "/").split("/"))
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "wb") as g:
                    g.write(read(f, entry))


if __name__ == "__main__":
    main(sys.argv[1:])
