"""PS2 memory card image (PCSX2 .ps2, 528-byte pages): list and rewrite files, with page ECC.

    python -X utf8 tools/debug/mc.py CARD.ps2 [EXTRACT_DIR]
"""
import struct
import sys
from pathlib import Path

PAGE, DATA = 528, 512


def _ecc128(chunk):
    """Sony's 3-byte Hamming code for 128 bytes."""
    col = line0 = line1 = 0
    for i, b in enumerate(chunk):
        col ^= _COL[b]
        if _PAR[b]:
            line0 ^= ~i
            line1 ^= i
    return bytes([~col & 0x77, ~line0 & 0x7F, ~line1 & 0x7F])


_PAR = [bin(b).count("1") & 1 for b in range(256)]
_COL = [sum((bin(b & m).count("1") & 1) << i for i, m in
            zip((0, 1, 2, 4, 5, 6), (0x55, 0x33, 0x0F, 0xAA, 0xCC, 0xF0))) for b in range(256)]


class Card:
    def __init__(self, path):
        self.raw = bytearray(Path(path).read_bytes())
        sb = self.page(0)
        if not sb.startswith(b"Sony PS2 Memory Card Format "):
            raise ValueError(f"{path}: not a formatted PS2 memory card")
        ppc, = struct.unpack_from("<H", sb, 0x2A)
        self.ppc = ppc
        self.csize = ppc * DATA
        self.alloc, = struct.unpack_from("<I", sb, 0x34)
        self.root, = struct.unpack_from("<I", sb, 0x3C)
        ifc = struct.unpack_from("<32I", sb, 0x50)
        per = self.csize // 4
        self.fat = []
        for c in ifc:
            if c in (0, 0xFFFFFFFF):
                continue
            for f in struct.unpack(f"<{per}I", self.cluster(c)):
                if f != 0xFFFFFFFF:
                    self.fat += struct.unpack(f"<{per}I", self.cluster(f))

    def page(self, n):
        return bytes(self.raw[n * PAGE:n * PAGE + DATA])

    def cluster(self, c):
        return b"".join(self.page(c * self.ppc + i) for i in range(self.ppc))

    def chain(self, c):
        """Allocatable cluster numbers of a file that starts at relative cluster c."""
        while True:
            yield c + self.alloc
            nxt = self.fat[c]
            if nxt == 0xFFFFFFFF or not nxt & 0x80000000:
                return
            c = nxt & 0x7FFFFFFF

    def entries(self, cluster, count):
        buf = b"".join(self.cluster(c) for c in self.chain(cluster))
        for i in range(count):
            e = buf[i * 512:i * 512 + 512]
            mode, _, length = struct.unpack_from("<HHI", e, 0)
            start, = struct.unpack_from("<I", e, 0x10)
            name = e[0x40:0x60].split(b"\0")[0].decode("ascii", "replace")
            if mode & 0x8000 and name not in (".", ".."):
                yield name, mode, length, start

    def files(self):
        """{'DIR/FILE': (start cluster, size)}"""
        n, = struct.unpack_from("<I", self.cluster(self.alloc + self.root), 4)
        out = {}
        for dname, mode, dlen, dstart in self.entries(self.root, n):
            if mode & 0x20:
                for fname, _, flen, fstart in self.entries(dstart, dlen):
                    out[f"{dname}/{fname}"] = (fstart, flen)
        return out

    def read(self, name):
        start, size = self.files()[name]
        return b"".join(self.cluster(c) for c in self.chain(start))[:size]

    def write(self, name, data):
        """Same-size rewrite in place."""
        start, size = self.files()[name]
        if len(data) != size:
            raise ValueError(f"{name}: {len(data)} bytes, the file is {size}")
        for i, c in zip(range(0, size, self.csize), self.chain(start)):
            buf = bytearray(self.cluster(c))
            buf[:len(data[i:i + self.csize])] = data[i:i + self.csize]
            for p in range(self.ppc):
                page = bytes(buf[p * DATA:(p + 1) * DATA])
                spare = b"".join(_ecc128(page[j:j + 128]) for j in range(0, DATA, 128))
                at = (c * self.ppc + p) * PAGE
                self.raw[at:at + DATA + 12] = page + spare

    def save(self, path):
        Path(path).write_bytes(self.raw)


if __name__ == "__main__":
    card = Card(sys.argv[1])
    for name, (start, size) in card.files().items():
        print(f"{size:8} {name}")
        if len(sys.argv) > 2:
            out = Path(sys.argv[2]) / name.replace("/", "__")
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(card.read(name))
