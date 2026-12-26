"""Identity build: unpack and repack with no edits gives the original disc, byte for byte."""
import hashlib
import io
import shutil
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import arc  # noqa: E402
import build  # noqa: E402


def test_pack_moves_later_files_when_one_grows():
    head = struct.pack("<4sIII", b"ARC ", 2, 52, 0) + struct.pack("<8I", 48, 1, 1, 0, 50, 2, 1, 0) + b"a\0b\0"
    src = io.BytesIO(head.ljust(2048, b"\0") + b"A".ljust(2048, b"\0") + b"B".ljust(2048, b"\0"))
    dst = io.BytesIO()
    arc.pack(src, dst, {"a": b"x" * 3000})
    found = arc.entries(dst, 0)
    assert found == [("a", 1, 3000), ("b", 3, 1)]
    assert [arc.read(dst, e, 0) for e in found] == [b"x" * 3000, b"B"]
    assert len(dst.getvalue()) == 4 * 2048
    with pytest.raises(AssertionError):
        arc.pack(src, io.BytesIO(), {"c": b""})


@pytest.mark.skipif(not Path(arc.ISO).exists(), reason="no dump in rom/")
def test_identity_build():
    work = ROOT / "build/test_identity"
    work.mkdir(parents=True, exist_ok=True)
    try:
        build.build(work, work / "out.iso", replace={})
        with open(work / "out.iso", "rb") as f:
            got = hashlib.file_digest(f, "sha1").hexdigest()
        listing = (ROOT / "rom.sha1").read_text(encoding="utf-8").splitlines()
        assert got == next(line.split()[0].lower() for line in listing if line.strip() and not line.startswith("#"))
    finally:
        shutil.rmtree(work)
