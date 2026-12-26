"""Build the disc image: dump the original, repack IMAGE.BIN, rebuild the ISO with mkps2iso.

usage: python -X utf8 tools/build.py      # -> build/gensouroku_en.iso

build() with no changes gives the original byte for byte (tests/test_build.py); run as a program it puts in the
English of script/, the English font (tools/font.py), the engine patch (tools/exe.py), and the pictures and movies of
gfx/ (tools/gfx.py, tools/movies.py)."""
import binascii
import json
import os
import shutil
import struct
import subprocess
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import arc
import boxes_px
import check_rom
import exe
import extract
import fields
import font
import gfx
import iso9660
import movies

ROOT = Path(__file__).resolve().parents[1]
MKPS2ISO = ROOT / "tools/mkps2iso/mkps2iso-1.1.1-win64"
OUT = ROOT / "build/gensouroku_en.iso"


def fix_udf_dummy(path):
    """The original names the padding file "DUMMY." in ISO9660 but "dummy" in UDF; mkps2iso has one name for both."""
    with open(path, "r+b") as f:
        head = bytearray(f.read(285 * 2048))  # the file systems end where SYSTEM.CNF starts
        name = b"\x10" + "dummy.".encode("utf-16-be")
        at = head.find(name) - 38  # start of the File Identifier Descriptor (no implementation use)
        assert at >= 0 and head.count(name) == 1 and head[at:at + 2] == b"\x01\x01", "UDF entry of dummy not found"
        fid = head[at:at + 52]
        fid[19] = len(name) - 2
        fid[38:51] = (name[:-2]).ljust(13, b"\0")
        crc_len = struct.unpack_from("<H", fid, 10)[0]
        struct.pack_into("<H", fid, 8, binascii.crc_hqx(bytes(fid[16:16 + crc_len]), 0))
        fid[4] = (sum(fid[:16]) - fid[4]) & 0xFF
        f.seek(at)
        f.write(fid)


def build(work, out, replace=None, elf=None):
    """replace: {IMAGE.BIN entry name: new bytes}; elf: new executable. work holds about 4 GB of intermediates."""
    check_rom.check()
    files = work / "files"
    shutil.rmtree(files, ignore_errors=True)
    subprocess.run([MKPS2ISO / "dumps2iso.exe", "-q", "-n", "-o", files, arc.ISO], check=True)
    with open(files / "image.bin", "rb") as src, open(work / "image.bin", "wb") as dst:
        arc.pack(src, dst, replace)
    os.replace(work / "image.bin", files / "image.bin")
    if elf:
        (files / exe.NAME).write_bytes(elf)
    # disc.xml is dumps2iso's own listing, with the trailing dot of "DUMMY." that it drops put back.
    shutil.copy(ROOT / "tools/disc.xml", work / "disc.xml")
    subprocess.run([MKPS2ISO / "mkps2iso.exe", "-q", "-y", "-o", out.resolve(), work / "disc.xml"], check=True)
    fix_udf_dummy(out)


def verify(out, replace, elf):
    """Reads the built disc back: every file and IMAGE.BIN entry is the original's, except those in replace and the
    executable, which are exactly what was asked for."""
    with open(arc.ISO, "rb") as a, open(out, "rb") as b:
        old, new = ({path: (lba * 2048, size) for path, lba, size, _ in iso9660.listing(f)} for f in (a, b))
        assert old.keys() == new.keys(), f"files differ: {sorted(old.keys() ^ new.keys())}"
        for path, (at, size) in old.items():
            if path == "/IMAGE.BIN":
                was, got = arc.entries(a, at), arc.entries(b, new[path][0])
                assert [e[0] for e in was] == [e[0] for e in got], "IMAGE.BIN names differ"
                assert set(replace) <= {e[0] for e in was}
                for e, f in zip(was, got):
                    want = replace[e[0]] if e[0] in replace else arc.read(a, e, at)
                    assert arc.read(b, f, new[path][0]) == want, f"IMAGE.BIN {e[0]} is not what was meant"
                continue
            a.seek(at)
            want = elf if elf and path == "/" + exe.NAME.upper() else a.read(size)
            b.seek(new[path][0])
            assert b.read(new[path][1]) == want, f"{path} is not what was meant"
    print(f"verified: {len(replace)} IMAGE.BIN entries and {exe.NAME} changed, nothing else")


def english(texts, work):
    """(replace, elf) for build(): the changed files with texts ({script/ stem: {id: text}}) and the engine patch."""
    jobs, longs, places = [], fields.LongTexts(), defaultdict(list)
    for stem, e in boxes_px.entries():
        if e["kind"] == "place":
            places[stem].append(e["id"])
    for name, layout, stem, data in extract.sources():
        if layout == "exe":
            elf = fields.executable(exe.assemble(data, work), extract.executable(data)[0], texts.get(stem, {}), longs)
        elif layout == "system":
            system = name, data, extract.system(data)[0], texts.get(stem, {})
        elif texts.get(stem):
            found = fields.speakers(texts[stem], longs) if layout == "advlist" else texts[stem]
            found = found | fields.shortened({i: found[i] for i in places[stem] if i in found},
                                             extract.LEN8_ROOM["place"], longs)
            jobs.append((name, layout, data, found))
    names, *args = zip(*jobs) if jobs else ((), (), (), ())
    with ProcessPoolExecutor(4) as pool:
        replace = dict(zip(names, pool.map(extract.rebuild, *args, chunksize=8)))
    with open(arc.ISO, "rb") as f:
        entry = next(e for e in arc.entries(f) if e[0].upper().replace("\\", "/") == "RES/FONT/SCE24I26.GF")
        replace[entry[0]] = font.patch(arc.read(f, entry))
    name, data, spans, found = system
    replace[name] = fields.system(data, spans, found, longs)
    return replace, elf


def script_texts():
    """{script/ stem: {id: English}} of everything translated so far."""
    out = {}
    for path in extract.SCRIPT.rglob("*.json"):
        found = {e["id"]: e["en"] for e in json.loads(path.read_text(encoding="utf-8"))["entries"] if e["en"]}
        if found:
            out[path.relative_to(extract.SCRIPT).with_suffix("").as_posix()] = found
    return out


if __name__ == "__main__":
    WORK = ROOT / "build/work"
    changed, elf = english(script_texts(), WORK)
    changed |= gfx.patches(changed)
    changed |= movies.made()
    build(WORK, OUT, changed, elf)
    verify(OUT, changed, elf)
    print(f"built {OUT.relative_to(ROOT)}")
