"""TIM2 decoder and survey sheets for the graphics in IMAGE.BIN.

usage: python -X utf8 tools/tim2.py sheets ARCDIR OUTDIR

Scans every extracted file (tools/arc.py x) for TIM2 blocks, dedupes pictures by pixel data,
and writes OUTDIR/<group>_NNN.png contact sheets (each cell labelled with its number) plus
OUTDIR/index.tsv: number, file, TIM2 offset, picture, width, height, copies.
Large pictures (backgrounds) are drawn at half size.
"""
import hashlib
import os
import struct
import sys

from PIL import Image, ImageDraw


def pictures(data):
    """Yield (tim2_offset, picture_no, picture_offset) for every TIM2 picture in data."""
    i = data.find(b"TIM2")
    while i >= 0:
        ver, fmt, n = data[i + 4], data[i + 5], struct.unpack_from("<H", data, i + 6)[0]
        if ver in (3, 4) and 0 < n < 64:
            o = i + (16 if fmt == 0 else 128)
            for j in range(n):
                yield i, j, o
                o += struct.unpack_from("<I", data, o)[0]
        i = data.find(b"TIM2", i + 4)


def colours(raw, kind):
    """Palette or direct pixels to RGBA bytes. kind: 1 = 16-bit, 2 = 24-bit, 3 = 32-bit."""
    out = bytearray()
    if kind == 1:
        for (v,) in struct.iter_unpack("<H", raw[:len(raw) // 2 * 2]):
            out += bytes(((v & 31) << 3, (v >> 5 & 31) << 3, (v >> 10 & 31) << 3, 255 if v & 0x8000 else 0))
    elif kind == 2:
        for p in range(0, len(raw) - 2, 3):
            out += raw[p:p + 3] + b"\xff"
    else:
        out += raw[:len(raw) // 4 * 4]
        out[3::4] = bytes(min(255, a * 2) for a in out[3::4])
    return out


def decode(data, o):
    total, clut_size, image_size, header, ncolours = struct.unpack_from("<IIIHH", data, o)
    _, _, clut_type, image_type, w, h = struct.unpack_from("<BBBBHH", data, o + 16)
    pixels = data[o + header:o + header + image_size]
    if image_type in (1, 2, 3):
        rgba = colours(pixels, image_type)
    else:
        clut = colours(data[o + header + image_size:o + header + image_size + clut_size], clut_type & 7)
        pal = [bytes(clut[k:k + 4]) for k in range(0, len(clut), 4)]
        if image_type == 5:
            if not clut_type & 0x80:  # CSM1: swap index bits 3 and 4
                pal = [pal[(k & ~24) | ((k & 8) << 1) | ((k & 16) >> 1)] for k in range(len(pal))]
            indices = pixels
        else:
            indices = bytes(n for b in pixels for n in (b & 15, b >> 4))
        rgba = b"".join(pal[k] if k < len(pal) else b"\0\0\0\0" for k in indices)
    need = w * h * 4
    return Image.frombytes("RGBA", (w, h), bytes(rgba[:need]).ljust(need, b"\0"))


class Sheet:
    SIZE = 1400

    def __init__(self, out, group):
        self.out, self.group, self.n = out, group, 0
        self.new()

    def new(self):
        self.im = Image.new("RGB", (self.SIZE, self.SIZE), (90, 110, 90))
        self.x = self.y = self.row = 0

    def add(self, number, picture):
        if picture.width > self.SIZE or picture.height > self.SIZE - 12:
            picture.thumbnail((self.SIZE, self.SIZE - 12))
        w, h = max(picture.width, 30), picture.height + 12
        if self.x + w > self.SIZE:
            self.x, self.y, self.row = 0, self.y + self.row, 0
        if self.y + h > self.SIZE:
            self.save()
        ImageDraw.Draw(self.im).text((self.x + 1, self.y), str(number), fill=(255, 255, 0))
        self.im.paste(picture, (self.x, self.y + 12), picture)
        self.x, self.row = self.x + w + 4, max(self.row, h + 4)

    def save(self):
        if self.x or self.y:
            self.im.crop((0, 0, self.SIZE, self.y + self.row)).save(
                os.path.join(self.out, "%s_%03d.png" % (self.group, self.n)))
            self.n += 1
        self.new()


def sheets(arcdir, out):
    os.makedirs(out, exist_ok=True)
    seen, rows, by_group = {}, [], {}
    for root, dirs, files in os.walk(arcdir):
        dirs.sort()
        for name in sorted(files):
            if name.endswith((".ADS", ".PSS")):
                continue
            path = os.path.join(root, name)
            rel = os.path.relpath(path, arcdir).replace("\\", "/")
            with open(path, "rb") as f:
                data = f.read()
            group = "_".join(rel.split("/")[1:-1]) or "ROOT"
            for tim, pic, o in pictures(data):
                total = struct.unpack_from("<I", data, o)[0]
                header = struct.unpack_from("<H", data, o + 12)[0]
                key = hashlib.md5(data[o + header:o + total]).digest()
                if key in seen:
                    rows[seen[key]][-1] += 1
                    continue
                seen[key] = len(rows)
                picture = decode(data, o)
                rows.append([len(rows), rel, hex(tim), pic, picture.width, picture.height, 1])
                if picture.width >= 512 and picture.height >= 400:
                    picture = picture.resize((picture.width // 2, picture.height // 2))
                if group not in by_group:
                    by_group[group] = Sheet(out, group)
                by_group[group].add(len(rows) - 1, picture)
    for sheet in by_group.values():
        sheet.save()
    with open(os.path.join(out, "index.tsv"), "w", encoding="utf-8", newline="\n") as f:
        for row in rows:
            f.write("\t".join(map(str, row)) + "\n")
    print(len(rows), "pictures,", sum(s.n for s in by_group.values()), "sheets")


if __name__ == "__main__":
    sheets(sys.argv[2], sys.argv[3])
