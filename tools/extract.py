"""Extract every translatable string to script/ and put it back.

    python -X utf8 tools/extract.py dump     # script/**.json from the original disc; keeps existing English

A source is one file of the game. layout(kind, data) gives its text spans and the fields that point across them;
rebuild() swaps the spans for new text and fixes the pointers. tests/test_extract.py checks that rebuilding with the
extracted Japanese gives the original bytes, and that no Japanese is left outside the spans.
"""
import json
import re
import struct
import sys
from pathlib import Path
from typing import NamedTuple

import arc
import batl
import scr
import textfmt

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "script"
ELF_LBA, ELF_SIZE = 286, 903612


class Span(NamedTuple):
    start: int
    end: int
    jp: str
    kind: str            # dlg, choice, place, name, menu, system, text, condition
    speaker: str = ""
    form: str = "scn"    # textfmt kind
    wrap: str = ""       # how the bytes are stored: "" as is, "len8" / "len32" length-prefixed, "fixed" zero-padded, "csv" no commas
    joined: str = ""     # "before" / "after" / "both": other text or a line break of the script shares its window


JAPANESE = re.compile(r"[぀-ヿ一-鿿]")

# Developer leftovers no game code loads (docs/re/text.md).
SKIP_SCRIPT = re.compile(r"SCR[12]_|S02_OP_")
SKIP_BATTLE = {"YTEST_001.BIN"}

# Speaker ids of the window commands (ff 50, ff 56): the name shown is pair <id> of ADVMODE/ADVLIST.BIN.
SPEAKERS = dict(enumerate("""伊波 紫上 九条 伽月 若林 那須乃 琴音 宝蔵院 榊原 飛河 御神 姫宮 京羅樹 鳳翔 榊原 風間 榊原 イズナ 法眼 安倍
    玉依 詩月 大津 石見 山吹 菊宮 橘 森 呉 嘉瀬 男 卒業生 ？ 長老 若い男 アル 月詠生 生徒 審判 女生徒 女優 男優 重役 解説 教師 少女 禰宜
    中学生 謎の男 少年 修験者 ？""".split()))
UNNAMED = 30  # from here on the names are roles: the folder of the voice file says who it is
VOICES = {"那須野": "那須乃", "一ノ瀬": "詩月", "宗近": "菊宮"}  # folders spelled unlike the name shown


# Battle scripts: character record of SYSTEM.DAT + 1.
FIGHTERS = {n + 1: SPEAKERS[n] for n in range(14)} | {20: "風間", 21: "風間", 22: "榊原", 23: "榊原", 24: "イズナ", 25: "イズナ",
                                                      26: "法眼", 27: "法眼", 58: "月詠生", 59: "月詠生",
                                                      62: "謎の男(宝蔵院)", 78: "？", 79: "森"}


def who(ident, voice):
    voice = VOICES.get(voice, voice)
    name = SPEAKERS.get(ident, "")
    return f"{name}({voice})" if name and voice and ident >= UNNAMED and voice != name else name or voice

# Commands that sit inside a sentence; any other command ends the string.
INLINE = {0x32, 0x33, 0x34, 0x49, 0x4B, 0x4C, 0x58, 0x69, 0x6A, 0x78, 0x79}

# Executable text (file offsets). Left out: the name-entry keyboard grid at 0xC2700-0xC50B0 (kana rows and the kanji
# table, replaced by engine work) and the names of voice files and their folders.
EXE_TEXT = ((0xA8A80, 0xA8AA0), (0xAD000, 0xAD200), (0xBEB18, 0xBEB28), (0xBF5C0, 0xC2700), (0xC50B0, 0xC9800),
            (0xD9750, 0xD9CB0), (0xDA470, 0xDB690))
EXE_LEFT_OUT = ((0xC2700, 0xC50B0),                        # keyboard
                (0xC9800, 0xD4280), (0xD9CB0, 0xDA470))   # voice files; folders of the battle voices
EXE_BASE = 0xFF000  # address = file offset + this
PATH = re.compile(r"[^ ]*/[0-9A-Za-z_.%]+$")
KANA = re.compile(r"[぀-ヿ]")


def draws(i, form="scn"):
    """A character, or the command that prints one of the hero's names."""
    return i.kind == "char" or (form == "scn" and i.kind == "cmd" and i.op == 0x34)


def script_units(data, instructions, form, inline):
    """(start, end, instructions) of each run of characters and inline codes."""
    targets = {j[1] for i in instructions for j in i.jumps}
    unit = []

    def ruby(i):
        return i.op == 0x76 if form == "btl" else i.op == 0x4B and data[i.at + 2] == 3

    def close():
        last = max((k for k, i in enumerate(unit) if draws(i, form)), default=None)
        if last is not None:
            first = next(k for k, i in enumerate(unit) if draws(i, form))
            # the reading is written before its kanji, the character who speaks before the hero's name
            while first and (ruby(unit[first - 1]) or unit[first].op == 0x34 and unit[first - 1].op == 0x32):
                first -= 1
            yield unit[first].at, unit[last].end, unit[first:last + 1]
        unit.clear()

    for i in instructions:
        if i.at in targets:
            yield from close()
        if i.kind in ("char", "nl") or (i.kind == "end" and form == "btl") or (i.kind == "cmd" and i.op in inline):
            unit.append(i)
        else:
            yield from close()
    yield from close()


def joined_at(instructions, line, page, form):
    """{(start, end) of a unit: Span.joined}. line, page: does this instruction break the line / start a fresh window?"""
    marks = [(i.at, i.end, "text" if draws(i, form) or line(i) else "page") for i in instructions
             if draws(i, form) or line(i) or page(i)]
    first = {at: k for k, (at, _, _) in enumerate(marks)}
    last = {end: k for k, (_, end, _) in enumerate(marks)}

    def joined(start, end):
        # a unit may start with a command (a reading): the first mark inside it
        k = next(first[at] for at in range(start, end) if at in first)
        before = k > 0 and marks[k - 1][2] == "text"
        after = last[end] + 1 < len(marks) and marks[last[end] + 1][2] == "text"
        return {(0, 0): "", (1, 0): "before", (0, 1): "after", (1, 1): "both"}[before, after]
    return joined


def unit_text(data, unit, form):
    out, run = [], bytearray()
    for i in unit:
        if i.kind == "char":
            run += data[i.at:i.end]
            continue
        out.append(textfmt.chars(bytes(run)))
        run.clear()
        if i.kind == "nl":
            out.append("[w]" if form == "scn" else "[n]")
        elif i.kind == "end":
            out.append("[w]")
        else:
            out.append(textfmt.command(data[i.at:i.end]))
    return "".join(out) + textfmt.chars(bytes(run))


def scenario(data):
    ins = scr.parse(data)
    spans, refs = [], [(at, at + 4, target) for i in ins for at, target in i.jumps]
    speaker_at, ident, voice = [], None, ""  # ff 56 opens a line of ident (ff: nobody); ff 50 only moves portraits
    for i in ins:
        if i.kind == "cmd" and i.op == 0x56:
            ident, voice = data[i.at + 2], ""
        elif i.kind == "cmd" and i.op == 0x7A and i.strings:
            _, start, end = i.strings[0]
            voice = data[start:end].decode("cp932").split("/")[0]
        speaker_at.append((i.at, who(ident, voice)))
        for at, start, end in i.strings:
            if i.op in (0x16, 0x18, 0x59):
                kind = "place" if i.op == 0x59 else "choice"
                spans.append(Span(at, end, textfmt.plain(data[start:end], "exe"), kind, "", "exe", "len8"))
    speaker_at = dict(speaker_at)
    joined = joined_at(ins, lambda i: i.op == 0x4C and i.kind == "cmd",
                       lambda i: i.kind != "cmd" or i.op in (0x14, 0x16, 0x18, 0x50, 0x53, 0x56), "scn")
    for start, end, unit in script_units(data, ins, "scn", INLINE):
        spans.append(Span(start, end, unit_text(data, unit, "scn"), "dlg", speaker_at[unit[0].at],
                          joined=joined(start, end)))
    return sorted(spans), refs


def battle(data):
    ins = batl.parse(data)
    spans, refs = [], [(at, at + 4, target) for i in ins for at, target in i.jumps]
    speaker_at, speaker = {}, ""
    for i in ins:
        if i.kind == "cmd" and i.op == 0x84:
            ident = struct.unpack_from("<H", data, i.at + 6)[0]
            speaker = "" if ident == 0xFFFF else FIGHTERS.get(ident, f"#{ident}")
        speaker_at[i.at] = speaker
        for at, start, end in i.strings:
            spans.append(Span(at, end, textfmt.plain(data[start:end], "exe"), "choice", "", "exe", "len8"))
    joined = joined_at(ins, lambda i: i.kind == "nl", lambda i: i.kind == "end" or i.op in (0x14, 0x84), "btl")
    for start, end, unit in script_units(data, ins, "btl", {0x75, 0x76}):  # colour, reading
        spans.append(Span(start, end, unit_text(data, unit, "btl"), "dlg", speaker_at[unit[0].at], "btl",
                          joined=joined(start, end)))
    for _, start, end in batl.strings(data):
        if end > start:
            spans.append(Span(start, end, textfmt.plain(data[start:end], "exe"), "condition", "", "exe"))
    refs += [(4 * i, 0, batl.header(data, i)) for i in (*batl.STRINGS, batl.END)]
    refs += [(at, 0, target) for at, target in batl.events(data)]
    return sorted(spans), refs


# cp932 text up to its NUL. A field may follow binary data with no NUL between (SYSTEM.DAT "タイプ19" after a byte
# array, ELF "シナリオの開始に..." after a table), so a run starts wherever the bytes stop being text.
NUL_TEXT = re.compile(rb"(?:[\x81-\x9f\xe0-\xfc][\x40-\x7e\x80-\xfc]|[\x20-\x7e\x0a\x0d])+(?![^\x00])")


def nul_strings(data, low, high, pointed=frozenset()):
    """(start, end) of each NUL-terminated run in data[low:high] that is Japanese text.
    pointed: offsets the file's pointer words name, which mark the real start of a string glued to binary data."""
    for m in NUL_TEXT.finditer(data, low, high):
        start, end = m.span()
        if start and data[start - 1]:  # glued: the first bytes may be the tail of a number that reads as text
            named = next((at for at in range(start, end) if at in pointed), None)
            if named is None:
                while start < end and data[start] < 0x80:
                    start += 1
                if not KANA.search(data[start:end].decode("cp932", "replace")):
                    continue
            else:
                start = named
        try:
            s = data[start:end].decode("cp932")
        except UnicodeError:
            continue
        if re.search(r"[\ue000-\uf8ff]", s) or not re.search(r"[^\x00-\x7f]", s):
            continue
        yield start, end


def system(data):
    spans = [Span(a, b, textfmt.plain(data[a:b], "exe"), "system", "", "exe", "fixed")
             for a, b in nul_strings(data, 0, len(data))]
    return spans, []


def pointers(data):
    """File offsets named by an aligned pointer word of the executable."""
    words = struct.unpack(f"<{len(data) // 4}I", data[:len(data) // 4 * 4])
    return {w - EXE_BASE for w in words if EXE_BASE <= w < EXE_BASE + len(data)}


def executable(data):
    spans, pointed = [], pointers(data)
    for low, high in EXE_TEXT:
        for a, b in nul_strings(data, low, high, pointed):
            if low >= 0xBE000:  # strings are 8-aligned here; bytes before that are a float
                a = -(-a // 8) * 8
            if a >= b:
                continue
            jp = textfmt.plain(data[a:b], "exe")
            if not PATH.match(jp) and "[x:" not in jp:  # [x:: float data that happens to decode
                spans.append(Span(a, b, jp, "menu", "", "exe", "fixed"))
    return spans, []


def advlist(data):
    """Character names, each with a u32 byte length before it, between numbers and .bin file names."""
    spans = []
    for m in re.finditer(rb"(?:[\x81-\x9f\xe0-\xfc][\x40-\xfc])+", data):
        a, b = m.span()
        if a >= 4 and struct.unpack_from("<I", data, a - 4)[0] == b - a:
            spans.append(Span(a - 4, b, textfmt.plain(m.group(), "exe"), "name", "", "exe", "len32"))
    return spans, []


def csv(data):
    """First column of each row after the header: the title or name. The other columns are ids and file paths."""
    spans, at = [], data.index(b"\n") + 1
    for line in data[at:].split(b"\n"):
        field = line.split(b",")[0].rstrip(b"\r")
        if JAPANESE.search(field.decode("cp932")):
            spans.append(Span(at, at + len(field), textfmt.plain(field, "exe"), "name", "", "exe", "csv"))
        at += len(line) + 1
    return spans, []


def text_file(data):
    return [Span(0, len(data), textfmt.plain(data, "txt"), "text", "", "txt")], []


LAYOUT = {"scenario": scenario, "battle": battle, "system": system, "exe": executable, "advlist": advlist,
          "csv": csv, "text": text_file}


def classify(name):
    """(layout, script/ path without .json) of an IMAGE.BIN entry, or None."""
    upper = name.upper().replace("\\", "/")
    folder, _, file = upper.rpartition("/")
    stem, _, ext = file.rpartition(".")
    if folder == "RES/SCRIPT" and ext == "BIN" and not SKIP_SCRIPT.match(file):
        return "scenario", f"scenario/{stem}"
    if folder == "RES/BATTLE/MAP" and ext == "BIN" and file not in SKIP_BATTLE:
        return "battle", f"battle/map_{stem}"
    if upper == "RES/SYSTEM.DAT":
        return "system", "system"
    if file == "ADVLIST.BIN":
        return "advlist", f"advlist_{folder.split('/')[-1].lower()}"
    if folder == "RES/OMAKE" and file in ("ALBUM.CSV", "BGM.CSV", "CHARACTER.CSV", "SE.CSV", "VOICE.CSV"):
        return "csv", f"omake/{stem.lower()}"
    if folder == "RES/OMAKE/TEXT" and ext == "TXT":  # BU*.TXT, and TEST.TXT: the dog's
        return "text", f"omake/{stem.lower()}"
    return None


def sources(iso=arc.ISO):
    """(game file name, layout, script/ stem, original bytes) of every file with text; the executable last."""
    with open(iso, "rb") as f:
        for entry in arc.entries(f):
            found = classify(entry[0])
            if found:
                yield (entry[0], *found, arc.read(f, entry))
        f.seek(ELF_LBA * 2048)
        yield "SLPM_655.98", "exe", "exe", f.read(ELF_SIZE)


def ident(span):
    return f"{span.start:06x}"


LEN8_ROOM = {"choice": 39, "place": 14}  # more: the game stops (checks at 0x140D00, 0x142D9C)


def stored(span, text):
    """The bytes that replace data[span.start:span.end] for this text."""
    raw = textfmt.encode(text, span.form)
    if span.wrap == "len8":
        if span.jp.endswith("\0") and not raw.endswith(b"\0"):  # a battle's choices bring their end mark: the game copies the bytes as they are
            raw += b"\0"
        most = LEN8_ROOM[span.kind]
        if len(raw) > most:
            raise ValueError(f"{ident(span)}: {len(raw)} bytes, a {span.kind} holds {most}")
        return bytes([len(raw)]) + raw
    if span.wrap == "len32":
        return struct.pack("<I", len(raw)) + raw
    if span.wrap == "csv":
        return raw.replace(b",", b"`")                      # a comma would end the column; tools/font.py draws ` as one
    if span.wrap == "fixed":
        room = span.end - span.start
        if len(raw) > room:
            raise ValueError(f"{ident(span)}: {len(raw)} bytes in a {room}-byte field")
        return raw + bytes(room - len(raw))
    return raw


# ff 66 prints one of the hero's names in a battle message: type 0 the family name, 1 the given name
FAMILY_NAME, GIVEN_NAME = bytes.fromhex("ff66060001000000"), bytes.fromhex("ff66060001000100")


def name_swaps(data, spans, texts):
    """[(start, end, new)] that put the given name first (D1) where a battle prints family, a space, given."""
    out = []
    for s in spans:
        if texts.get(ident(s), s.jp) != s.jp and data[s.start - 8:s.start] == FAMILY_NAME and data[s.end:s.end + 8] == GIVEN_NAME:
            out += [(s.start - 2, s.start, GIVEN_NAME[6:]), (s.end + 6, s.end + 8, FAMILY_NAME[6:])]
    return out


def rebuild(layout, data, texts):
    """data with each span named in texts ({id: text}) replaced, and every pointer across a change updated."""
    spans, refs = LAYOUT[layout](data)
    unknown = set(texts) - {ident(s) for s in spans}
    if unknown:
        raise ValueError(f"no such string: {sorted(unknown)[:5]}")
    edits = [(s.start, s.end, stored(s, texts[ident(s)])) for s in spans if ident(s) in texts]
    if layout == "battle":  # the map data and each event script keep their alignment
        for start in sorted({batl.header(data, batl.END), *(target for _, target in batl.events(data))}):
            grown = sum(len(new) - (b - a) for a, b, new in edits if b <= start)
            edits.append((start, start, bytes(-grown % 64)))
        edits += name_swaps(data, spans, texts)
        edits.sort(key=lambda e: e[:2])
    out, at = bytearray(), 0
    for start, end, new in edits:
        assert start >= at, f"overlap at {start:#x}"
        out += data[at:start] + new
        at = end
    out += data[at:]

    def moved(x):
        assert not any(a < x < b for a, b, _ in edits), f"a pointer lands inside a string at {x:#x}"
        return x + sum(len(new) - (b - a) for a, b, new in edits if b <= x)

    for where, base, target in refs:
        new_base = moved(base) if base else 0
        struct.pack_into("<I", out, moved(where), (moved(target) - new_base) & 0xFFFFFFFF)
    return bytes(out)


def entry(span):
    out = {"id": ident(span), "kind": span.kind}
    if span.speaker:
        out["speaker"] = span.speaker
    if span.joined:
        out["joined"] = span.joined
    out.update(jp=span.jp, en="")
    return out


def dump():
    kept = 0
    total = 0
    for name, layout, stem, data in sources():
        spans, _ = LAYOUT[layout](data)
        if not spans:
            continue
        path = SCRIPT / f"{stem}.json"
        entries = [entry(s) for s in spans]
        if path.exists():
            old = {(e["id"], e["jp"]): e for e in json.loads(path.read_text(encoding="utf-8"))["entries"]}
            for e in entries:
                if (e["id"], e["jp"]) in old:
                    e["en"] = old.pop((e["id"], e["jp"]))["en"]
            lost = [e for e in old.values() if e.get("en") and JAPANESE.search(e["jp"])]  # "……" is refilled by batches.py auto
            assert not lost, f"{path}: dump would drop English of {[e['id'] for e in lost][:5]}"
        path.parent.mkdir(parents=True, exist_ok=True)
        doc = {"file": name.replace("\\", "/"), "layout": layout, "entries": entries}
        path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
        kept += 1
        total += len(entries)
    print(f"{total} strings in {kept} files under {SCRIPT.name}/")


if __name__ == "__main__":
    assert sys.argv[1:] == ["dump"], __doc__
    dump()
