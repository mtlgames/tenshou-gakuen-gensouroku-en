"""Build the disc image: dump the original, repack IMAGE.BIN, rebuild the ISO with mkps2iso.

usage: python -X utf8 tools/build.py      # -> build/gensouroku_en.iso

No edits yet (phase 3): the output is byte-identical to the original (tests/test_build.py)."""
import binascii
import os
import shutil
import struct
import subprocess
from pathlib import Path

import arc
import check_rom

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


def build(work, out, replace=None):
    """replace: {IMAGE.BIN entry name: new bytes}. work holds about 4 GB of intermediates."""
    check_rom.check()
    files = work / "files"
    shutil.rmtree(files, ignore_errors=True)
    subprocess.run([MKPS2ISO / "dumps2iso.exe", "-q", "-n", "-o", files, arc.ISO], check=True)
    with open(files / "image.bin", "rb") as src, open(work / "image.bin", "wb") as dst:
        arc.pack(src, dst, replace)
    os.replace(work / "image.bin", files / "image.bin")
    # disc.xml is dumps2iso's own listing, with the trailing dot of "DUMMY." that it drops put back.
    shutil.copy(ROOT / "tools/disc.xml", work / "disc.xml")
    subprocess.run([MKPS2ISO / "mkps2iso.exe", "-q", "-y", "-o", out.resolve(), work / "disc.xml"], check=True)
    fix_udf_dummy(out)


if __name__ == "__main__":
    build(ROOT / "build/work", OUT)
    print(f"built {OUT.relative_to(ROOT)}")
