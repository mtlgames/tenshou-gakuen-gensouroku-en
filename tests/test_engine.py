"""The English engine: font widths, fields that grow, the assembled patch."""
import json
import struct
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import arc  # noqa: E402
import audit  # noqa: E402
import boxes_px  # noqa: E402
import build  # noqa: E402
import exe  # noqa: E402
import extract  # noqa: E402
import fields  # noqa: E402
import font  # noqa: E402
import leftover  # noqa: E402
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
def test_a_string_copied_by_length_keeps_its_end(originals):
    data = originals["exe"]
    start, room = 0xC90C0, fields.COPIED[0xC90C0]
    out = fields.executable(data, extract.executable(data)[0], {f"{start:06x}": "Training Over"}, fields.LongTexts())
    assert b"\0" in out[start:start + room + 1]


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
    assert extract.stored(long._replace(jp="聞く\0"), "Listen") == b"\x07Listen\0"  # else old text shows after it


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
def test_widest_calls_are_the_games_table(originals):
    """width_gate.CALLS against the two tables of the game (messages, battle messages) and the English suffixes."""
    data = originals["exe"]
    said = {e["jp"]: e["en"] for e in json.loads((ROOT / "script/exe.json").read_text(encoding="utf-8"))["entries"]}
    word = lambda at: struct.unpack_from("<I", data, at - extract.EXE_BASE)[0]
    for types, strings in ((0x1C4E50, 0x1ABCE8), (0x1C0268, 0x1A8AC8)):
        for speaker in range(1, 14):
            found = set()
            for state in (8, 4):
                at = word(strings + speaker * 8 - state) - extract.EXE_BASE
                suffix = data[at:data.index(0, at)].decode("cp932")
                suffix = said[suffix] if suffix else ""
                F, G, N = width_gate.FAMILY, width_gate.GIVEN, width_gate.NICK
                kind = word(types + speaker * 8 - state)
                found.add([F, G, N, f"{G} {F}", ""][kind] + suffix)
            assert found == set(width_gate.CALLS[speaker]), speaker


def test_widest_names_use_the_widest_key():
    widths = font.widths()
    assert width_gate.FAMILY == "WWWWWW" and width_gate.NICK == "W" * 10
    assert all(widths[ord(c)] <= widths[ord("W")] for c in width_gate.KEYBOARD)
    line = "Chosen Divine Child, [c:ff340100] [c:ff340000]-kun..."
    assert font.measure(width_gate.shown(line), font.CELL) == font.measure("Chosen Divine Child, WWWWWW WWWWWW-kun...", font.CELL)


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
def test_audit_refuses_one_extra_byte(originals, tmp_path):
    """The executable, SYSTEM.DAT and a script as built pass; a byte no writer meant fails each."""
    texts = {"exe": {"0c12d8": "Darling"}, "system": {}, "omake/bgm": {"00000f": "Kikumiya-do Store"}}
    replace, elf = build.english(texts, tmp_path)
    system = replace["RES\\SYSTEM.DAT"] if "RES\\SYSTEM.DAT" in replace else replace["RES/SYSTEM.DAT"]
    old = originals["exe"]

    def flipped(data, at):
        out = bytearray(data)
        out[at] ^= 1
        return bytes(out)

    check = lambda new: audit.audit_exe(old, new, system, texts["exe"], tmp_path, set())
    assert not check(elf)
    assert any("021000" in e for e in check(flipped(elf, 0x21000)))        # 0x120000: code no hook touches
    assert check(flipped(elf, 0x1C2900 - extract.EXE_BASE))                  # past the cave
    was = originals["system"]
    check = lambda new: audit.audit_system(was, new, {}, tmp_path, set())
    assert not check(system)
    assert check(flipped(system, 0x100)) and check(flipped(system, len(system) - 20))


@needs_disc
@needs_armips
def test_audit_refuses_a_byte_inside_a_long_text_field(originals, tmp_path):
    texts = build.script_texts()["exe"]
    replace, elf = build.english({"exe": texts}, tmp_path)
    system = next(v for n, v in replace.items() if n.upper().endswith("SYSTEM.DAT"))
    bad = bytearray(elf)
    assert bad[0xBF858] == 1 and bad[0xBF85B] == 0  # the save prompt is a long text
    bad[0xBF85B] = 0x58
    errors = audit.audit_exe(originals["exe"], bytes(bad), system, texts, tmp_path, set())
    assert any("0xbf858" in e for e in errors)


@needs_disc
def test_every_battle_window_fits_with_the_widest_names():
    assert not list(width_gate.battle_problems())
    for stem, at in (("battle/map_10", "1e197a"), ("battle/map_25", "133cfe")):
        data = next(d for _, _, s, d in extract.sources() if s == stem)
        english = {e["id"]: e["en"] for e in json.loads((ROOT / f"script/{stem}.json").read_text(encoding="utf-8"))["entries"]}
        english[at] = "Long enough to overflow once the name is in. " + english[at]
        assert any(list(width_gate.window_problems(p)) for _, p in width_gate.windows(data, english))


@needs_disc
@pytest.mark.parametrize("stem, at, broken, cut", [
    ("scenario/S04_13SATOOSA", "000484", "00043c", "[w]"),  # follows its row's first half after a voice command
    ("scenario/S03_03DOUGU", "000ab1", "000ab1", "[w]"),    # shared text that other branches jump to
])
def test_a_row_shared_by_several_strings_fits(stem, at, broken, cut):
    data = next(d for _, _, s, d in extract.sources() if s == stem)
    english = {e["id"]: e["en"] for e in json.loads((ROOT / f"script/{stem}.json").read_text(encoding="utf-8"))["entries"]}
    assert not list(width_gate.row_problems(data, english))
    # without the new page between them, nor the line break after that
    english[broken] = english[broken].removeprefix(cut).removesuffix(cut).replace("[n]", " ", 1)
    found = {f"{offset:06x}" for offset, message in width_gate.row_problems(data, english) if "a row holds" in message}
    assert at in found


@needs_disc
def test_a_string_that_goes_on_in_a_row_needs_a_space():
    data = next(d for _, _, s, d in extract.sources() if s == "scenario/S02_OP")
    english = {e["id"]: e["en"] for e in json.loads((ROOT / "script/scenario/S02_OP.json").read_text(encoding="utf-8"))["entries"]}
    at = next(k for k, v in english.items() if v.endswith("on my side![p:20] ") or v.endswith("on my side! "))
    english[at] = english[at].rstrip(" ")
    assert any(f"{offset:06x}" == at and "no space" in message for offset, message in width_gate.row_problems(data, english))


def test_widest_typed_names_are_drawn_small_enough():
    assert not list(width_gate.name_problems())
    for letters, pixels, size in width_gate.NAME_FIELDS.values():
        name = width_gate.FAMILY[0] * letters
        fitted = width_gate.name_size(name, pixels, size)
        assert font.measure(name, fitted) <= pixels < font.measure(name, size)


@needs_disc
def test_battle_full_name_puts_the_given_name_first():
    _, layout, _, data = next(s for s in extract.sources() if s[2] == "battle/map_33")
    texts = build.script_texts()["battle/map_33"]
    new = extract.rebuild(layout, data, texts)
    given, family = new.index(extract.GIVEN_NAME + b" "), new.index(b" " + extract.FAMILY_NAME)
    assert family == given + len(extract.GIVEN_NAME)
    assert not audit.audit_rebuilt(layout, data, new, texts, b"", set(), "map_33")


@needs_disc
def test_audit_follows_a_rebuilt_script():
    name, layout, stem, data = next(s for s in extract.sources() if s[1] == "scenario")
    span = next(s for s in extract.scenario(data)[0] if s.kind == "dlg")
    texts = {extract.ident(span): "A much longer line, so that every pointer after it has to move."}
    new = extract.rebuild(layout, data, texts)
    check = lambda new: audit.audit_rebuilt(layout, data, new, texts, b"", set(), name)
    assert len(new) != len(data) and not check(new)
    for at in (8, span.start - 1, len(new) - 1):
        bad = bytearray(new)
        bad[at] ^= 1
        assert check(bytes(bad)), at


@needs_disc
def test_japanese_outside_the_extractors_list_fails(originals):
    """A string the extractor never listed, in the executable or a script, is reported; a ruled line passes."""
    old = originals["exe"]
    kept = leftover.kept_spans("exe", "exe", old)
    before = set(leftover.hits("exe", old, kept))
    at = 0xC2700 - 64                                                    # no text span: zeros before the kanji page
    assert not any(a <= at < b for a, b in kept)
    new = bytearray(old)
    new[at:at + 8] = "残り文字".encode("cp932")
    found = [("exe", a, t) for a, t in set(leftover.hits("exe", bytes(new), kept)) - before]
    assert [t for _, _, t in found] and "残り文字" in found[0][2]
    assert leftover.report(found, set()) and not leftover.report(found, set(found))
    name, layout, _, data = next(s for s in extract.sources() if s[1] == "scenario")
    span = next(s for s in extract.scenario(data)[0] if s.kind == "dlg")
    english = extract.rebuild(layout, data, {extract.ident(span): "English"})
    was, left = ([t for _, t in leftover.hits(layout, d, [])] for d in (data, english))
    assert 0 < len(left) < len(was)     # every other line of the file is still Japanese, and reported


@needs_armips
def test_the_patch_is_pinned_and_jumps_into_code(tmp_path):
    written = audit.asm_writes(tmp_path)
    zeros = bytes(extract.ELF_SIZE)
    assert not audit.asm_log(zeros, written)[1]
    assert "differ" in audit.asm_log(zeros, written | {0x120000: 0x31})[1][0]
    jump = dict(zip(range(0x109ACC, 0x109AD0), struct.pack("<I", 0x0C000000 | 0x1F00000 >> 2)))
    assert any("jumps to" in e for e in audit.asm_log(zeros, written | jump)[1])


@needs_disc
@needs_armips
def test_english_build_replaces_only_what_it_names(tmp_path):
    replace, elf = build.english({"omake/bgm": {"00000f": "Kikumiya-do Store"}}, tmp_path)
    assert sorted(n.upper().replace("\\", "/") for n in replace) == \
        ["RES/FONT/SCE24I26.GF", "RES/OMAKE/BGM.CSV", "RES/SYSTEM.DAT"]
    assert len(elf) == extract.ELF_SIZE
