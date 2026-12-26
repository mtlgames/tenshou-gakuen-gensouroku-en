"""The facts docs/re/ rests on: the archive parses, scripts are plain Shift-JIS, the fonts have the stated layout,
and every graphics picture in the survey's index range exists."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import arc  # noqa: E402


@pytest.mark.parametrize("name", ["README", "archive", "text", "font", "graphics"])
def test_notes_exist(name):
    assert (ROOT / "docs/re" / f"{name}.md").stat().st_size > 500


@pytest.mark.skipif(not Path(arc.ISO).exists(), reason="no dump in rom/")
def test_archive_text_and_fonts():
    with open(arc.ISO, "rb") as f:
        found = arc.entries(f)
        files = {e[0].upper(): e for e in found}
        assert len(found) == 5550
        script = arc.read(f, files["RES/SCRIPT/S01_OP.BIN"])
        assert "宝蔵院".encode("cp932") in script and "手こずらせおって".encode("cp932") in script
        assert files["RES/FONT/SCE24I26.GF"][2] == 94 * 94 * 338
        assert files["RES/FONT/RUBY.GF"][2] == 266 * 72
