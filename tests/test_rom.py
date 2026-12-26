"""The dump is the disc the notes describe (fast: the full SHA-1 is tools/check_rom.py's job)."""
from pathlib import Path

import pytest

ISO = Path(__file__).resolve().parents[1] / "rom/Tenshou Gakuen Gensouroku (Japan) (v2.01).iso"


@pytest.mark.skipif(not ISO.exists(), reason="no dump in rom/")
def test_dump_is_v201():
    assert ISO.stat().st_size == 2056945664
    with ISO.open("rb") as f:
        f.seek(285 * 2048)
        assert b"SLPM_655.98" in f.read(57)
        f.seek(286 * 2048)
        assert f.read(4) == b"\x7fELF"
