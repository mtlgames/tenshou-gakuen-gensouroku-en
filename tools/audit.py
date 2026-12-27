"""Checks the built disc byte by byte against what may change, derived apart from the code that wrote it.

    python -X utf8 tools/audit.py            # after tools/build.py

build.verify proves that the packer stored what it was given; this proves that what it was given holds no other change:
- executable: a write log (asm/ from two probe assemblies, pinned in tools/patch_ranges.txt; one line a text field)
  checked by romdiff.py: original bytes, new bytes, no overlap, no other byte differs;
- SYSTEM.DAT: the same log for its fields and pointers, then the long texts and descriptions accounted for one by one;
- scripts: every byte between the strings is the original's, every string is the English, every pointer moved with it;
- font, pictures, movies: only the Latin glyphs, the redrawn pictures, the made movies;
- IMAGE.BIN's table and sectors, and the disc outside its files: only sizes, addresses and their checksums."""
import binascii
import os
import struct
import sys
from pathlib import Path

import arc
import batl
import boxes_px
import build
import exe
import extract
import fields
import font
import gfx
import iso9660
import movies
import romdiff
import textfmt
import tim2

ROOT = Path(__file__).resolve().parents[1]
ZEROS = bytes(2048)


def fail(errors, ok, message):
    if not ok:
        errors.append(message)
    return ok


# ---- the executable ---------------------------------------------------------------------------------------------
def asm_writes(work):
    """{address: byte} of everything asm/vwf.asm writes: what two assemblies over unlike files agree on."""
    a, b = (exe.assemble(bytes([fill]) * extract.ELF_SIZE, work) for fill in (0, 0xFF))
    return {extract.EXE_BASE + i: x for i, (x, y) in enumerate(zip(a, b)) if x == y}


def ranges():
    out = []
    for line in (ROOT / "tools/patch_ranges.txt").read_text(encoding="utf-8").splitlines():
        out += [tuple(int(v, 16) for v in word.split(":")) for word in line.split("#")[0].split()]
    return out


def asm_log(original, written):
    """(write log, errors): the asm writes are the pinned ranges, and their jumps land in code."""
    errors, log = [], []
    pinned = {a for start, length in ranges() for a in range(start, start + length)}
    for extra in (sorted(written.keys() - pinned), sorted(pinned - written.keys())):
        fail(errors, not extra, f"asm writes and tools/patch_ranges.txt differ at {[hex(a) for a in extra[:8]]}")
    if errors:
        return log, errors
    cave = next(r for r in ranges() if r[0] == 0x1C1CE0)
    code = lambda a: 0x100000 <= a < 0x1A6000 or cave[0] <= a < cave[0] + cave[1]
    for start, length in ranges():
        at = start - extract.EXE_BASE
        new = bytes(written[a] for a in range(start, start + length))
        log.append((at, original[at:at + length], new, f"asm {start:#x}"))
        if start < 0x1A6000:
            for i, (word,) in enumerate(struct.iter_unpack("<I", new)):
                target = (word & 0x3FFFFFF) << 2
                fail(errors, word >> 26 not in (2, 3) or code(target), f"asm {start + 4 * i:#x}: jumps to {target:#x}")
    return log, errors


def follow(raw, system, used):
    """The text a field stands for (long_text of asm/vwf.asm); used collects the long texts read."""
    if raw[:1] != b"\x01":
        return raw
    if len(raw) != 3 or not raw[1] & raw[2] & 0x80:  # not a long-text code: it stands for itself and matches nothing
        return raw
    at = fields.LONG_BASE + 4 * ((raw[1] & 0x7F) | (raw[2] & 0x7F) << 7)
    used.add(at)
    return system[at:system.index(b"\0", at)]


def field_log(original, new, system, start, room, text, used, errors, where, small=False):
    """One fixed field of room + 1 bytes holds text: itself when it fits, else the three-byte code of a long text;
    zeros fill the rest. small: the recipe draws it in the small font (a long text that starts with 02)."""
    got, want = new[start:start + room + 1], textfmt.encode(text, "exe")
    held = got.split(b"\0")[0]
    if small:
        want = b"\x02" + want
    coded = small or len(want) > room
    said = follow(held, system, used) if coded else held
    ok = said == want and (held[:1] == b"\x01") == coded and got == held.ljust(room + 1, b"\0")
    fail(errors, ok, f"{where}: field holds {got!r}")
    return start, original[start:start + room + 1], got, f"{where} field"


def audit_exe(original, new, system, texts, work, used):
    """Errors in the built executable. system: the built SYSTEM.DAT; texts: {id: English} of script/exe.json."""
    log, errors = asm_log(original, asm_writes(work))
    for s in extract.executable(original)[0]:
        if texts.get(f"{s.start:06x}"):
            room = fields.exe_room(original, s.start, s.end - s.start)
            log.append(field_log(original, new, system, s.start, room, texts[f"{s.start:06x}"], used, errors,
                                 f"exe {s.start:#x}"))
    found, _ = romdiff.check(original, new, [], log)
    write_log(work / "exe.writes", log)
    return errors + fail_list(len(new) == len(original), "exe: size changed") + [f"exe: {e}" for e in found]


def fail_list(ok, message):
    return [] if ok else [message]


def write_log(path, log):
    """The log in the form romdiff.py --writes reads."""
    path.write_text("".join(f"{at:X} {was.hex()} {now.hex()} {by}\n" for at, was, now, by in log), encoding="utf-8")


# ---- SYSTEM.DAT -------------------------------------------------------------------------------------------------
def audit_system(original, new, texts, work, used):
    """used: the long texts other files read; every long text stored must be read by someone."""
    errors, log, pool = [], [], {}
    for s in extract.system(original)[0]:
        text = texts.get(f"{s.start:06x}")
        if s.start >= fields.POOL:
            pool[s.start] = textfmt.encode(text, "exe") if text else original[s.start:s.end]
        elif text:
            room = fields.system_room(s.start, s.end - s.start)
            box = boxes_px.box("system", {"id": f"{s.start:06x}", "kind": "system", "jp": ""})
            small = box is not None and box.group in boxes_px.SMALL and font.measure(text, font.CELL) > box.units
            log.append(field_log(original, new, new, s.start, room, text, used, errors, f"SYSTEM.DAT {s.start:#x}",
                                 small))
    first, at = None, {}
    for table, step, count, field in fields.POINTERS:
        for slot in range(table + field, table + step * count, step):
            was, now = (struct.unpack_from("<I", d, slot)[0] for d in (original, new))
            if was in pool:
                at[was] = now
                fail(errors, new[now:now + len(pool[was]) + 1] == pool[was] + b"\0", f"SYSTEM.DAT {slot:#x}: wrong text")
            else:
                fail(errors, now == fields.POOL - 1, f"SYSTEM.DAT {slot:#x}: unused record points at {now:#x}")
            log.append((slot, original[slot:slot + 4], new[slot:slot + 4], f"pointer {slot:#x}"))
    found, _ = romdiff.check(original[:fields.POOL], new[:fields.POOL], [], log)
    write_log(work / "system.writes", log)
    errors += [f"SYSTEM.DAT: {e}" for e in found]
    fail(errors, new[fields.POOL:fields.LONG_BASE] == bytes(fields.LONG_BASE - fields.POOL), "SYSTEM.DAT: gap not empty")
    end = fields.LONG_BASE
    for start in sorted(used):  # the long list: nothing but the texts read, each padded to 4
        fail(errors, start == end, f"SYSTEM.DAT: unread bytes at {end:#x}")
        stop = new.index(b"\0", start)
        end = stop + 4 - (stop - start) % 4
        fail(errors, not any(new[stop:end]), f"SYSTEM.DAT: padding at {stop:#x}")
    tail = b"".join(raw + b"\0" for raw in pool.values())
    first = end
    fail(errors, new[first:first + len(tail)] == tail, "SYSTEM.DAT: the descriptions differ")
    rest = new[first + len(tail):]
    fail(errors, len(new) % 16 == 0 and len(rest) < 16 and not any(rest), "SYSTEM.DAT: bytes after the last description")
    return errors


# ---- scripts, names, lists --------------------------------------------------------------------------------------
def audit_rebuilt(layout, original, new, texts, system, used, name):
    """A file whose strings were replaced and pointers moved, checked from the original's parse."""
    spans, refs = extract.LAYOUT[layout](original)
    edits = [(s.start, s.end, s) for s in spans if f"{s.start:06x}" in texts]
    if layout == "battle":
        starts = sorted({batl.header(original, batl.END), *(target for _, target in batl.events(original))})
        edits += [(start, start, None) for start in starts]
        edits.sort(key=lambda e: e[:2])
    slots = {where for where, _, _ in refs}
    if layout == "battle":  # "family given" asks for the given name first: the two type words trade places
        original = bytearray(original)
        for start, end, new_bytes in extract.name_swaps(bytes(original), spans, texts):
            original[start:end] = new_bytes
        original = bytes(original)
    errors, grown, moved, old, at = [], 0, [], 0, 0

    def between(start):
        nonlocal old, at
        n = start - old
        was, now = bytearray(original[old:start]), bytearray(new[at:at + n])
        for slot in slots:
            if old <= slot < start:
                was[slot - old:slot - old + 4] = now[slot - old:slot - old + 4] = bytes(4)
        fail(errors, was == now, f"{name}: bytes {old:#x}-{start:#x} changed")
        old, at = start, at + n

    for start, end, s in edits:
        between(start)
        if s is None:  # battle: the event scripts keep their alignment
            length = -grown % 64
            fail(errors, new[at:at + length] == bytes(length), f"{name}: padding before {start:#x}")
        else:
            ident = f"{s.start:06x}"
            if s.wrap in ("len8", "len32"):
                head = 1 if s.wrap == "len8" else 4
                size = int.from_bytes(new[at:at + head], "little")
                held = new[at + head:at + head + size]
                length = head + size
                want = textfmt.encode(texts[ident], s.form) + b"\0" * s.jp.endswith("\0")
                fail(errors, follow(held, system, used) == want, f"{name} {ident}: holds {held!r}")
            else:
                want = extract.stored(s, texts[ident])
                length = len(want)
                fail(errors, new[at:at + length] == want, f"{name} {ident}: holds {new[at:at + length]!r}")
        moved.append((end, length - (end - start)))
        grown += length - (end - start)
        old, at = end, at + length
    between(len(original))
    fail(errors, at == len(new), f"{name}: {len(new)} bytes, {at} expected")
    shift = lambda x: x + sum(d for end, d in moved if end <= x)
    for where, base, target in refs:
        got = struct.unpack_from("<I", new, shift(where))[0]
        want = (shift(target) - (shift(base) if base else 0)) & 0xFFFFFFFF
        fail(errors, got == want, f"{name}: pointer at {where:#x} is {got:#x}, not {want:#x}")
    return errors


# ---- font, pictures, movies -------------------------------------------------------------------------------------
def audit_font(original, new):
    glyphs = font.glyphs()[0]
    size = len(next(iter(glyphs.values())))
    out = bytearray(new)
    for code in glyphs:
        at = (font.FIRST_GLYPH + code) * size
        out[at:at + size] = original[at:at + size]
    return fail_list(out == original, "font: bytes outside the Latin glyphs changed")


def recipes():
    """{original picture bytes: redrawn bytes}."""
    out, table = {}, gfx.rows()
    for number, (steps, styles) in gfx.recipes().items():
        row = table[number]
        data = gfx.file(row["file"])
        o = gfx.place(data, row)
        out[data[o:o + struct.unpack_from("<I", data, o)[0]]] = gfx.english(number, row, steps, styles)[0]
    return out


def without_pictures(original, new, pictures, name):
    """(new with its redrawn pictures put back, errors)."""
    errors, out = [], bytearray(new)
    for _, _, o in tim2.pictures(original):
        old = original[o:o + struct.unpack_from("<I", original, o)[0]]
        if old in pictures:
            header = o + struct.unpack_from("<H", original, o + 12)[0]
            fail(errors, new[o:o + len(old)] == pictures[old] and new[o:header] == original[o:header],
                 f"{name}: picture at {o:#x} is not its recipe")
            out[o:o + len(old)] = old
    return bytes(out), errors


# ---- the archive and the disc -----------------------------------------------------------------------------------
def audit_archive(f, base, original_f):
    """The table, the order of the sectors and the padding of the built IMAGE.BIN."""
    errors, was, now = [], arc.entries(original_f), arc.entries(f, base)
    original_f.seek(arc.IMAGE_LBA * 2048)
    f.seek(base)
    end = struct.unpack("<4sIII", original_f.read(16))[2]
    original_f.seek(arc.IMAGE_LBA * 2048)
    a, b = bytearray(original_f.read(end)), bytearray(f.read(end))
    for i in range(len(was)):  # sector and size are the only fields that move
        a[20 + 16 * i:28 + 16 * i] = b[20 + 16 * i:28 + 16 * i] = bytes(8)
    fail(errors, a == b, "IMAGE.BIN: table or names changed")
    sector = -(-end // 2048)
    for entry in now:
        fail(errors, entry[1] == sector, f"IMAGE.BIN {entry[0]}: at sector {entry[1]}, not {sector}")
        f.seek(base + entry[1] * 2048 + entry[2])
        fail(errors, not any(f.read(-entry[2] % 2048)), f"IMAGE.BIN {entry[0]}: padding not empty")
        sector += -(-entry[2] // 2048)
    return errors, was, now, sector * 2048


def udf_ok(s):
    """A UDF descriptor's tag checksum and CRC hold."""
    length = struct.unpack_from("<H", s, 10)[0]
    return (sum(s[:16]) - s[4]) & 0xFF == s[4] and binascii.crc_hqx(bytes(s[16:16 + length]), 0) == struct.unpack_from("<H", s, 8)[0]


def masked(lba, sector):
    """sector with the fields a new file size moves blanked: volume and file sizes, addresses, checksums."""
    s = bytearray(sector)

    def blank(a, b):
        s[a:b] = bytes(b - a)

    if lba == 16:                        # primary volume descriptor: volume space size
        blank(80, 88)
    elif lba in (34, 50, 64, 283, 284):  # UDF descriptors: tag checksum and CRC, then the lengths
        blank(4, 5)
        blank(8, 10)
        if lba in (34, 50):              # partition length
            blank(192, 196)
        elif lba == 64:                  # logical volume integrity: size table
            blank(80, 88)
        else:                            # file entry: length, blocks, allocation descriptors
            ea, ad = struct.unpack_from("<II", s, 168)
            blank(56, 72)
            blank(176 + ea, 176 + ea + ad)
    elif lba == 261:                     # ISO9660 root directory: extent and size of each record
        at = 0
        while at < 2048 and s[at]:
            blank(at + 2, at + 18)
            at += s[at]
    return bytes(s)


def audit_disc(a, b, files, sizes):
    """Everything outside the files. files: [(lba, bytes)] of the built disc; sizes: sectors of (original, built)."""
    errors, inside = [], set()
    for lba, size in sorted(files):
        span = range(lba, lba + (size + 2047) // 2048)
        fail(errors, inside.isdisjoint(span) and span.stop <= sizes[1], f"disc: file at {lba} overlaps or runs over")
        inside.update(span)
    for lba in range(sizes[1]):
        if lba in inside:
            continue
        b.seek(lba * 2048)
        new = b.read(2048)
        if lba < 285:  # the volume descriptors and directories
            a.seek(lba * 2048)
            old = a.read(2048)
            if new != old:
                fail(errors, masked(lba, new) == masked(lba, old), f"disc: sector {lba} changed outside sizes")
                fail(errors, lba in (16, 261) or udf_ok(new), f"disc: sector {lba} has a bad checksum")
                if lba == 16:
                    fail(errors, new[80:88] == struct.pack("<I", sizes[1]) + struct.pack(">I", sizes[1]), "disc: volume size")
        elif lba == sizes[1] - 1:  # the second UDF anchor, moved to the new end: only its own address differs
            a.seek((sizes[0] - 1) * 2048)
            old = a.read(2048)
            strip = lambda s: s[:4] + s[5:8] + s[10:12] + s[16:]
            fail(errors, strip(new) == strip(old) and udf_ok(new) and struct.unpack_from("<I", new, 12)[0] == lba,
                 "disc: last sector is not the anchor")
        else:
            fail(errors, new == ZEROS, f"disc: sector {lba} outside every file is not empty")
    return errors


# ---- all of it --------------------------------------------------------------------------------------------------
def audit(out, work):
    texts = build.script_texts()
    work.mkdir(parents=True, exist_ok=True)
    sources = {name: (layout, stem) for name, layout, stem, _ in extract.sources()}
    redrawn, movie = recipes(), movies.made()
    with open(arc.ISO, "rb") as a, open(out, "rb") as b:
        listing = {path: (lba, size) for path, lba, size, _ in iso9660.listing(b)}
        errors = audit_disc(a, b, listing.values(), (os.path.getsize(arc.ISO) // 2048, os.path.getsize(out) // 2048))
        base = listing["/IMAGE.BIN"][0] * 2048
        found, was, now, size = audit_archive(b, base, a)
        errors += found + fail_list(size == listing["/IMAGE.BIN"][1], "IMAGE.BIN: bytes after the last entry")
        system_entry = next(e for e in now if e[0].upper().replace("\\", "/") == "RES/SYSTEM.DAT")
        system, used, changed = arc.read(b, system_entry, base), set(), {}
        for old_entry, entry in zip(was, now):
            old, new = arc.read(a, old_entry), arc.read(b, entry, base)
            upper = entry[0].upper().replace("\\", "/")
            layout, stem = sources.get(entry[0], (None, None))
            if old == new and not (layout and texts.get(stem)):  # with English, the checks below find it missing
                continue
            changed[upper] = True
            if entry[0] in movie:
                errors += fail_list(new == movie[entry[0]], f"{entry[0]}: not the made movie")
                continue
            if not upper.endswith((".PSS", ".ADS")):
                new, more = without_pictures(old, new, redrawn, entry[0])
                errors += more
            if upper == "RES/FONT/SCE24I26.GF":
                errors += audit_font(old, new)
            elif layout == "system":
                system_old, system_texts, system = old, texts.get(stem, {}), new
            elif layout:
                errors += audit_rebuilt(layout, old, new, texts.get(stem, {}), system, used, entry[0])
            else:
                errors += fail_list(new == old, f"{entry[0]}: changed, and nothing should change it")
        a.seek(extract.ELF_LBA * 2048)
        b.seek(listing["/" + exe.NAME.upper()][0] * 2048)
        errors += audit_exe(a.read(extract.ELF_SIZE), b.read(extract.ELF_SIZE), system, texts.get("exe", {}), work, used)
        errors += audit_system(system_old, system, system_texts, work, used)  # last: every long text has been read
    return errors, len(changed)


if __name__ == "__main__":
    errors, count = audit(build.OUT, ROOT / "build/work/audit")
    print("\n".join(errors[:40]) or f"audit: ok ({count} IMAGE.BIN entries and {exe.NAME} changed, every byte accounted for)")
    sys.exit(bool(errors))
