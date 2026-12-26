"""The English engine: font widths, fields that grow, the assembled patch."""
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import arc  # noqa: E402
import boxes_px  # noqa: E402
import build  # noqa: E402
import exe  # noqa: E402
import extract  # noqa: E402
import fields  # noqa: E402
import font  # noqa: E402
import width_gate  # noqa: E402

needs_disc = pytest.mark.skipif(not Path(arc.ISO).exists(), reason="no dump in rom/")
needs_armips = pytest.mark.skipif(not exe.ARMIPS.exists(), reason="no tools/armips")


@pytest.fixture(scope="module")
def originals():
    return {stem: data for _, _, stem, data in extract.sources() if stem in ("system", "exe")}


def test_font_measures_like_the_engine():
    widths = font.widths()
    assert len(widths) == 128 and max(widths) <= font.CELL
    assert {widths[ord(c)] for c in "0123456789"} == {13}, "number columns need half-cell digits"
    assert font.measure("iW漢", 24) == font.advance(ord("i")) + font.advance(ord("W")) + 24


def follow(raw, system):
    """What long_text of asm/vwf.asm reads for a field."""
    if raw[0] != 1:
        return raw
    at = fields.LONG_BASE + 4 * ((raw[1] & 0x7F) | (raw[2] & 0x7F) << 7)
    return system[at:system.index(b"\0", at)]


@needs_disc
def test_fields_grow(originals):
    data = originals["system"]
    spans = extract.system(data)[0]
    texts = {extract.ident(s): f"{extract.ident(s)} a name far too long for its field" for s in spans}
    longs = fields.LongTexts()
    # the long texts go last, as build.english does it
    elf_spans = extract.executable(originals["exe"])[0]
    elf_texts = {extract.ident(s): f"{extract.ident(s)} longer than the Japanese it replaces was" for s in elf_spans}
    elf = fields.executable(originals["exe"], elf_spans, elf_texts, longs)
    new = fields.system(data, spans, texts, longs)
    assert len(elf) == len(originals["exe"])
    for s in elf_spans:
        raw = elf[s.start:elf.index(b"\0", s.start)]
        assert follow(raw, new).decode() == elf_texts[extract.ident(s)]
    pointed = {}
    for table, step, count, field in fields.POINTERS:
        for at in range(table + field, table + step * count, step):
            pointed[struct.unpack_from("<I", data, at)[0]] = struct.unpack_from("<I", new, at)[0]
    for s in spans:
        at = pointed[s.start] if s.start >= fields.POOL else s.start
        raw = new[at:new.index(b"\0", at)]
        wide = "\x02" if 0xC800 <= s.start < 0x1B260 else ""     # a skill name wider than its field is drawn smaller
        assert follow(raw, new).decode() == wide + texts[extract.ident(s)]
    # nothing but the names and pointers changed in the records
    names = {i for s in spans for i in range(s.start, s.start + fields.system_room(s.start, s.end - s.start) + 1)}
    pointers = {i for t, step, n, f in fields.POINTERS for at in range(t + f, t + step * n, step) for i in range(at, at + 4)}
    assert not [i for i in range(fields.POOL) if new[i] != data[i] and i not in names and i not in pointers]


def test_long_place_names_become_long_texts():
    longs = fields.LongTexts()
    out = fields.shortened({"a": "Old Shrine", "b": "Tsukuyomi Memorial Tower"}, extract.LEN8_ROOM["place"], longs)
    assert out["a"] == "Old Shrine" and out["b"].startswith("[x:01")
    long = extract.Span(0, 0, "", "choice", form="exe", wrap="len8")
    with pytest.raises(ValueError):
        extract.stored(long, "x" * 40)


@pytest.mark.parametrize("stem, kind, jp, joined, en, wrong", (
    ("scenario/A", "dlg", "あ", "", "Two lines[n]are fine", None),
    ("scenario/A", "dlg", "あ", "after", "Another string[n]follows", "2 lines"),
    ("scenario/A", "dlg", "あ[w]い", "after", "One[n]two[w]three", None),
    ("scenario/A", "dlg", "あ", "", "One[n]two[n]three", "3 lines"),
    ("scenario/A", "dlg", "あ", "", "More pages[w]are[n]fine", None),
    ("scenario/A", "dlg", "あ", "", "i" * 65, "65 characters"),
    ("scenario/A", "dlg", "あ", "", "W" * 40, "units wide"),
    ("scenario/A", "choice", "あ", "", "i" * 40, "40 characters"),
    ("scenario/A", "dlg", "[c:ff32030003000000][c:ff340300]！", "", "[c:ff32030003000000]Hey, [c:ff340300]!", None),
    ("scenario/A", "dlg", "[c:ff32030003000000][c:ff340300]！", "", "[c:ff32030003000000]Hey, you!", None),
    ("scenario/A", "dlg", "[c:ff32030003000000][c:ff340300]！", "", "Hey, [c:ff340300]!", "codes differ"),
    ("system", "system", "あ", "", "A wooden sword that deals steady damage. For Asuka only.", None),
    ("system", "system", "あ", "", "A wooden sword that deals steady damage. " * 3, "lines"),
    ("scenario/A", "place", "あ", "", "Tsukuyomi Memorial Tower", None),
    ("omake/bu01", "text", "あ/[n]い[n]", "", "A[n]b[n]", "line ends"),
    ("omake/bu01", "text", "あ/[n]い[n]", "", "A/[n]b[n]", None),
))
def test_width_gate(stem, kind, jp, joined, en, wrong):
    found = list(width_gate.problems(stem, {"id": "020449", "kind": kind, "jp": jp, "joined": joined, "en": en}))
    assert not found if wrong is None else any(wrong in f for f in found)


def test_wide_skill_name_fits_at_three_quarters():
    e = {"id": "00edf8", "kind": "system", "jp": "真降三世印　弐", "en": "True Trailokyavijaya II"}
    assert not list(width_gate.problems("system", e))
    assert "units wide" in next(width_gate.problems("system", {**e, "en": e["en"] + "I"}))
    assert boxes_px.SMALL["skill name"] * 17 <= boxes_px.WIDTH["skill name"] * 22      # drawn at 17 pixels instead of 22


def test_lookup_keys_stay_japanese():
    e = {"id": "0db488", "kind": "menu", "jp": "画像", "en": "Picture"}
    assert "must stay Japanese" in next(width_gate.problems("exe", e))


def test_description_fits_the_battle_banner():
    e = {"id": "020500", "kind": "description", "jp": "攻撃", "en": " ".join(["mmmmmmmm"] * 5)}
    four = {**e, "en": " ".join(["mmmmmmmm"] * 4)}
    assert not list(width_gate.problems("system", four))
    assert any("across the battle screen" in p for p in width_gate.problems("system", {**e, "en": e["en"] + " mmmmmmmm"}))


def test_rank_keeps_the_character_the_game_overwrites():
    e = {"id": "0db3f8", "kind": "menu", "jp": "１位", "en": "１."}
    assert not list(width_gate.problems("exe", e))
    assert "must begin with" in next(width_gate.problems("exe", {**e, "en": "No. 1"}))


@needs_disc
def test_comma_in_a_csv_title_keeps_the_columns():
    name, layout, _, data = next(s for s in extract.sources() if s[2] == "omake/bgm")
    first = extract.csv(data)[0][0]
    new = extract.rebuild(layout, data, {extract.ident(first): "One, two"})
    assert b"One` two" in new and new.count(b",") == data.count(b",")
    glyphs, widths = font.glyphs()
    assert glyphs[ord("`")] == glyphs[ord(",")] and widths[ord("`")] == widths[ord(",")]


@needs_disc
@needs_armips
def test_patch_assembles_inside_its_ranges(originals, tmp_path):
    old = originals["exe"]
    new = exe.assemble(old, tmp_path)
    changed = [i for i in range(len(old)) if old[i] != new[i]]
    code = [i + extract.EXE_BASE for i in changed]
    cave = [a for a in code if 0x1C1CE0 <= a < 0x1C2800]
    rows = [a for a in code if 0x1AB6F0 <= a < 0x1AB6F0 + 40]
    assert cave and rows
    assert all(0x100000 <= a < 0x1A6000 for a in set(code) - set(cave) - set(rows))


@needs_disc
@needs_armips
def test_english_build_replaces_only_what_it_names(tmp_path):
    replace, elf = build.english({"omake/bgm": {"00000f": "Kikumiya-do Store"}}, tmp_path)
    assert sorted(n.upper().replace("\\", "/") for n in replace) == \
        ["RES/FONT/SCE24I26.GF", "RES/OMAKE/BGM.CSV", "RES/SYSTEM.DAT"]
    assert len(elf) == extract.ELF_SIZE
