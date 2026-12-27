"""Extraction: every string round-trips to the original bytes, pointers survive longer text, script/ matches the
disc, and no Japanese text is left outside what tools/extract.py takes."""
import bisect
import json
import os
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT / "tools"))
import arc  # noqa: E402
import batl  # noqa: E402
import extract  # noqa: E402
import scr  # noqa: E402
import textfmt  # noqa: E402
import tim2  # noqa: E402

needs_disc = pytest.mark.skipif(not Path(arc.ISO).exists(), reason="no dump in rom/")


@pytest.fixture(scope="module")
def sources():
    return [(name, layout, stem, data, extract.LAYOUT[layout](data)[0])
            for name, layout, stem, data in extract.sources()]


def test_tokens_round_trip():
    text = "[r:み]神様[w]よし[p:30][c:ff6a030100]……[n]A"
    for kind in ("scn", "btl"):
        raw = textfmt.encode(text, kind)
        assert textfmt.encode("[x:8740]", kind) == b"\x87\x40"
        assert raw.endswith(textfmt.NEWLINE[kind] + b"A")
    with pytest.raises(ValueError):
        textfmt.encode("[q]", "scn")


@needs_disc
def test_script_folder_matches_the_disc(sources):
    wanted = {stem: [(extract.ident(s), s.jp) for s in spans] for _, _, stem, _, spans in sources if spans}
    have = {p.relative_to(extract.SCRIPT).with_suffix("").as_posix():
            [(e["id"], e["jp"]) for e in json.loads(p.read_text(encoding="utf-8"))["entries"]]
            for p in extract.SCRIPT.rglob("*.json")}
    assert have == wanted, "run: python -X utf8 tools/extract.py dump"


@needs_disc
def test_round_trip(sources):
    for name, layout, _, data, spans in sources:
        same = extract.rebuild(layout, data, {extract.ident(s): s.jp for s in spans})
        assert same == data, name


def shape(layout, data):
    """A script's instructions without the text, with jumps as instruction numbers."""
    ins = scr.parse(data) if layout == "scenario" else batl.parse(data)
    ins = [i for i in ins if i.kind == "cmd" or i.kind == "end"]
    starts = sorted(i.at for i in ins)
    return [(i.kind, i.op, [bisect.bisect_left(starts, target) for _, target in i.jumps]) for i in ins]


@needs_disc
@pytest.mark.parametrize("half", (0, 1), ids=("even", "odd"))  # tools/check.py runs them side by side
def test_longer_text_keeps_every_jump(sources, half):
    """Grow every string, parse again: same commands, every jump still reaching the same one."""
    for name, layout, _, data, spans in sources[half::2]:
        if layout not in ("scenario", "battle") or not spans:
            continue
        limit = {"len8"}
        texts = {extract.ident(s): s.jp + ("" if s.wrap in limit else "ＡＢＣ") for s in spans}
        grown = extract.rebuild(layout, data, texts)
        assert len(grown) > len(data) or all(s.wrap for s in spans), name
        assert shape(layout, grown) == shape(layout, data), name
        again = extract.LAYOUT[layout](grown)[0]
        assert [s.jp for s in again] == [texts[extract.ident(s)] for s in spans], name
        if layout == "battle":
            assert batl.header(grown, batl.END) % 16 == 0, name


@needs_disc
def test_scripts_are_fully_covered(sources):
    """Every character of every script is in a string, and no command argument holds Japanese we skip."""
    for name, layout, _, data, spans in sources:
        if layout not in ("scenario", "battle"):
            continue
        ins = scr.parse(data) if layout == "scenario" else batl.parse(data)
        starts = {i.at for i in ins} | ({len(data)} if layout == "scenario" else {s for _, s in batl.scripts(data)})
        assert all(target in starts for i in ins for _, target in i.jumps), f"{name}: jump into a command"
        inside = set()
        for s in spans:
            inside.update(range(s.start, s.end))
        missed = [hex(i.at) for i in ins if i.kind == "char" and i.at not in inside]
        assert not missed, (name, missed[:5])
        for i in ins:
            if i.kind != "cmd" or i.at in inside:
                continue
            # ff 4b: ruby reading; ff 7a: voice file path
            if i.op not in (0x4B, 0x7A):
                for at, start, end in i.strings:
                    assert at in inside or data[start:end].isascii(), (name, hex(i.at))
                if not i.strings:
                    assert not re.search(rb"(?:\x82[\x9f-\xf1]){3}", data[i.at:i.end]), (name, hex(i.at))


KANA = re.compile(rb"(?:\x82[\x9f-\xf1]|\x83[\x40-\x96]){3}")


@needs_disc
def test_tables_and_executable_are_fully_covered(sources):
    for name, layout, _, data, spans in sources:
        if layout not in ("system", "exe"):
            continue
        inside = set()
        for s in spans:
            inside.update(range(s.start, s.end))
        left_out = extract.EXE_LEFT_OUT if layout == "exe" else ()
        for m in KANA.finditer(data, 0xA0000 if layout == "exe" else 0):
            whole = data[data.rfind(b"\0", 0, m.start()) + 1:data.find(b"\0", m.start())]
            voice_path = layout == "exe" and extract.PATH.match(whole.decode("cp932", "replace"))
            if not (any(low <= m.start() < high for low, high in left_out) or voice_path):
                assert m.start() in inside, (name, hex(m.start()), data[m.start():m.end()].decode("cp932"))


@needs_disc
def test_lists_and_csv_are_fully_covered(sources):
    """What stays outside the strings: a CSV's header row and file paths ("伊波/ina001"); nothing in a name list."""
    for name, layout, _, data, spans in sources:
        if layout not in ("advlist", "csv", "text"):
            continue
        rest = bytearray(data)
        for s in spans:
            rest[s.start:s.end] = bytes(s.end - s.start)
        if layout == "csv":
            rows = bytes(rest).split(b"\n", 1)[1]
            rest = b",".join(f for f in re.split(rb"[,\r\n]", rows) if b"/" not in f)
        assert not KANA.search(bytes(rest)), name


# hiragana runs or katakana words between other Japanese: text, where image and model data give noise
RUN = re.compile(rb"(?:\x81[\x40-\xac]|\x82[\x4f-\xf1]|\x83[\x40-\x96]|[\x88-\x9f\xe0-\xea][\x40-\xfc]|[\x20-\x7e\r\n])+")


def looks_japanese(raw):
    try:
        s = raw.decode("cp932")
    except UnicodeError:
        return False
    wide = sum(ord(c) > 0x2000 for c in s)
    return bool(wide >= 0.7 * len(s.strip()) and re.search(r"[ぁ-ん]{3}|[一-鿿][ぁ-ん][一-鿿]|[一-鿿]{2}[のをにがは]", s))


def without_pictures(data):
    out = bytearray(data)
    for _, _, o in tim2.pictures(data):
        n = int.from_bytes(out[o:o + 4], "little")
        out[o:o + n] = bytes(len(out[o:o + n]))
    return out


@needs_disc
def test_battle_maps_hold_no_other_text(sources):
    """The map data around the scripts too: event scripts at the end of the file were missed once."""
    found = []
    for name, layout, _, data, spans in sources:
        if layout == "battle":
            rest = without_pictures(data)
            for s in spans:
                rest[s.start:s.end] = bytes(s.end - s.start)
            found += [(name, hex(m.start())) for m in RUN.finditer(bytes(rest)) if looks_japanese(m.group())]
    assert not found


@needs_disc
def test_no_other_file_holds_text():
    """Every other IMAGE.BIN file (pictures blanked, media and developer files skipped) has no Japanese sentence."""
    skip = re.compile(r"(?i)\.(tm2|pss|ads|jpg|gf|exe|bat)$|[\\/](dir|readme|log)\.txt$|[\\/](script|battle[\\/]map|stream|sound)[\\/]")
    found = []
    with open(arc.ISO, "rb") as f:
        for entry in arc.entries(f):
            name = entry[0]
            if skip.search(name) or extract.classify(name):
                continue
            data = without_pictures(arc.read(f, entry))
            if any(looks_japanese(m.group()) for m in RUN.finditer(bytes(data))):
                found.append(name)
    assert not found
