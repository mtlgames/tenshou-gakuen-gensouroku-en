"""The width gate: every text group has a box measured in game, and no English line is wider than its box.

    python -X utf8 tools/width_gate.py            export work/text.tsv, run the skill's boxes.py, lint the English
    python -X utf8 tools/width_gate.py --marker   also build build/marker.iso and boot it (~1 min)

The groups and widths are in tools/boxes_px.py; docs/boxes.tsv has one row and one shot for each group."""
import json
import re
import subprocess
import sys

import batl
import boxes_px
import extract
import font
import scr

ROOT = boxes_px.ROOT
TEXT, BOXES = "work/text.tsv", "docs/boxes.tsv"
NAME = re.compile(r"\[c:ff34(..)[^\]]*\]")  # family (00), given name (01), nickname (02), form of address (03)
CALL = re.compile(r"\[c:ff320300(..)000000\]\[c:ff340300\]")  # what speaker XX calls the hero
COMMAND = re.compile(r"\[[^\]]*\]")

# The widest names the player can type: W is the widest key of the Latin page (KEYBOARD), 6 + 6 + 10 letters (D11).
KEYBOARD = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789.-' "
FAMILY = GIVEN = max(KEYBOARD, key=lambda c: font.widths()[ord(c)]) * 6
NICK = FAMILY[0] * 10
# Speaker -> what the game may print for them, in either affinity state (its own table; tests/test_engine.py).
CALLS = {1: (f"{FAMILY}-kun", f"{GIVEN}-kun"), 2: (GIVEN,), 3: (GIVEN, NICK), 4: (f"{FAMILY}-san", f"{GIVEN}-san"),
         5: (f"{GIVEN} {FAMILY}", GIVEN), 6: (f"{GIVEN}-chan", NICK), 7: (FAMILY, GIVEN), 8: (f"{FAMILY}-san",),
         9: ("you", f"{FAMILY}-kun"), 10: (NICK, FAMILY), 11: (f"{FAMILY}-chan", "Darling"), 12: (f"{FAMILY}-chan", NICK),
         13: (FAMILY, NICK)}


def call(speaker=None):
    """The widest form of address of a speaker (of anyone, if unknown)."""
    return max(CALLS.get(speaker) or (c for calls in CALLS.values() for c in calls),
               key=lambda s: font.measure(s, font.CELL))


def widest(m):
    """What the game can put in place of a printf conversion, or of %1 (who can use the item)."""
    if m[0].endswith("s"):
        return "m" * (182 // font.widths()[ord("m")])  # an item or skill name (a SMALL one only in "Learned %s": room enough)
    if m[0].endswith("d"):
        return "0" * {"%.2d": 2, "%.5d": 7}.get(m[0], 3)
    return FAMILY  # %1: who can use the item, which may be the hero


def shown(line):
    """The line as drawn, with the widest names and forms of address the player can get."""
    line = boxes_px.FORMAT.sub(widest, line)
    line = CALL.sub(lambda m: call(int(m[1], 16)), line)
    line = NAME.sub(lambda m: {"00": FAMILY, "01": GIVEN, "02": NICK}.get(m[1]) or call(), line)
    return COMMAND.sub("", line)


def wrapped(text, units):
    """Lines as wrap_line of asm/vwf.asm breaks them."""
    lines = [""]
    for word in text.split(" "):
        longer = f"{lines[-1]} {word}".lstrip()
        if font.measure(longer, font.CELL) > units and lines[-1]:
            lines.append(word)
        else:
            lines[-1] = longer
    return lines


def script_codes(text):
    """The hero's names (English may leave one out or repeat it) and the other commands (all must stay, in order: one
    of them, ff32, sets whose form of address the next name uses)."""
    found = re.findall(r"\[c:[^\]]*\]", text)
    return [c for c in found if NAME.match(c)], [c for c in found if not NAME.match(c)]


def problems(stem, e):
    """What is wrong with the English of an entry."""
    box, where = boxes_px.box(stem, e), f"{stem} {e['id']}"
    if not e["en"]:
        return
    if box is None:
        yield f"{where}: must stay Japanese (tools/boxes_px.py says why)"
        return
    if boxes_px.frame(e["en"], box) != boxes_px.frame(e["jp"], box):
        yield f"{where}: line ends differ from the Japanese (boxes_px.frame)"
    if boxes_px.FORMAT.findall(e["en"]) != boxes_px.FORMAT.findall(e["jp"]):
        yield f"{where}: %-codes differ from the Japanese"
    if box.group == "training ranking" and e["en"][0] != e["jp"][0]:
        yield f"{where}: must begin with {e['jp'][0]}, the game writes the rank there"
    (names, codes), (jp_names, jp_codes) = map(script_codes, (e["en"], e["jp"]))
    if codes != jp_codes or not set(names) <= set(jp_names):
        yield f"{where}: [c:..] codes differ from the Japanese: {codes + names}, not {jp_codes + jp_names}"
    allowed, pages = boxes_px.pages(e, box), e["en"].removesuffix("[n]").split("[w]")
    pages[0] = pages[0].removeprefix(boxes_px.join_break(e))
    if len(pages) != len(allowed):  # more pages may be added: the first and last keep the limits they had
        allowed = [allowed[0], *[box.lines or 1] * (len(pages) - 2), allowed[-1]] if len(pages) > 1 else [min(allowed)]
    for page, most in zip(pages, allowed):
        if box.wraps and "[" in page:
            yield f"{where}: no codes in a text that wraps by itself"
        if box.wraps and (units := font.measure(shown(page), font.CELL)) > boxes_px.BANNER:
            yield f"{where}: {units} units in all, the line across the battle screen holds {boxes_px.BANNER}"
        lines = wrapped(page, box.units) if box.wraps else page.split("[n]")
        if len(lines) > most:
            yield f"{where}: {len(lines)} lines, room for {most}"
        for line in map(shown, lines):
            if box.group == "extras text":
                line = line.removesuffix("/")
            if (units := font.measure(line, font.CELL)) > (most_units := boxes_px.SMALL.get(box.group, box.units)):
                yield f"{where}: {units} units wide, {box.group} holds {most_units}: {line}"
            if len(line) > box.chars:
                yield f"{where}: {len(line)} characters, {box.group} holds {box.chars}: {line}"


def windows(data, english):
    """Each battle message window of a script as [(offset, pieces)]. A piece is a string of script/ (english: {id: text})
    or a name command ff66 as (type, speaker): the game prints the hero's name there, outside every string."""
    spans = {s.start: s for s in extract.battle(data)[0] if s.form == "btl"}
    pieces, where, speaker, skip = [], 0, None, 0
    for i in batl.parse(data):
        if i.at < skip:
            continue
        if i.at in spans:
            span, skip = spans[i.at], spans[i.at].end
            where = where or span.start
            pieces.append(english.get(extract.ident(span)) or span.jp)
        elif i.kind == "end" or i.kind == "cmd" and i.op in (0x14, 0x84):
            if pieces:
                yield where, pieces
            pieces, where = [], 0
        elif i.kind == "nl":
            pieces.append("[n]")
        elif i.kind == "cmd" and i.op == 0x64 and data[i.at + 6] == 3:  # whose form of address the next name is
            speaker = data[i.at + 8]
        elif i.kind == "cmd" and i.op == 0x66:
            pieces.append((data[i.at + 6], speaker))
    if pieces:
        yield where, pieces


def window_problems(pieces):
    """A message as the battle window draws it: 2 rows, each of 36 bytes and 520 units, with the widest names. A row
    that is too long wraps in mid-word and pushes the rest down. Strings that meet in a row need a space between them."""
    drawn = [re.sub(r"\[(?![nw]\]).*?\]", "", p) if isinstance(p, str) else "\0" for p in pieces]  # \0: a name
    for a, b in zip(drawn, drawn[1:]):
        if re.search(r"[\w,.!?;:\0]$", a) and re.match(r"[\w\0]", b) and not (a.endswith("...") and b == "\0"):
            yield f"no space between {a!r} and {b!r}"
    for measure, most, unit in ((lambda s: len(s.encode("cp932")), boxes_px.BATTLE.chars, "bytes"),
                                (lambda s: font.measure(s, font.CELL), boxes_px.BATTLE.units, "units")):
        def name(kind, speaker):
            found = {0: (FAMILY,), 1: (GIVEN,), 2: (NICK,)}.get(kind) or CALLS.get(speaker) or (call(),)
            return max(found, key=measure)

        text = "".join(p if isinstance(p, str) else name(*p) for p in pieces)
        for window in text.removesuffix("[w]").split("[w]"):
            lines = COMMAND.sub("", window.replace("[n]", "\n")).removesuffix("\n").split("\n")
            if len(lines) > boxes_px.BATTLE.lines:
                yield f"{len(lines)} rows, the window holds {boxes_px.BATTLE.lines}: {lines}"
            for line in lines:
                if measure(line) > most:
                    yield f"{measure(line)} {unit}, a row holds {most}: {line}"


def battle_problems():
    """window_problems of every translated battle window, names included."""
    for _, layout, stem, data in extract.sources():
        if layout != "battle":
            continue
        doc = json.loads((ROOT / f"script/{stem}.json").read_text(encoding="utf-8"))
        english = {e["id"]: e["en"] for e in doc["entries"] if e["en"]}
        for at, pieces in windows(data, english):
            if any(p in english.values() for p in pieces if isinstance(p, str)):
                yield from (f"{stem} {at:06x}: {p}" for p in window_problems(pieces))


# Commands after which the next character starts a row: line break, new window, choice list. Every other command
# (pause, voice, jump, portrait, ...) leaves the cursor where it is.
ROW_ENDS = {0x16, 0x17, 0x18, 0x4C, 0x56}
BREAK = re.compile(r"\[([nw])\]")


def successors(i):
    """Where the scenario script goes after an instruction."""
    if i.kind == "end":
        return []
    targets = [target for _, target in i.jumps]
    return targets if i.op == 0x00 and i.kind == "cmd" else [*targets, i.end]


def walk_rows(ins, spans, english, measure, most):
    """Every row of the scenario window along every path through the script: a string goes on in the row the one
    before it left unless a row ends in between. -> ({offset of a string: (width, row) widest row it makes with the
    strings before it that is over most}, {offset of a string that draws a third row: the row})."""
    wide, third = {}, {}
    widest_row, todo = {}, []  # (offset, row number) -> (width, text) of the widest row that reaches it

    def reach(at, number, row):
        key, width = (at, number), measure(shown(row))
        # ponytail: a loop that prints without a row end stops at 4 rows' width, it is reported by then
        if at in ins and (key not in widest_row or widest_row[key][0] < width <= most * 4):
            widest_row[key] = width, row
            todo.append(key)

    for start in ins:
        if (start, 0) in widest_row:
            continue
        reach(start, 0, "")
        while todo:
            at, number = todo.pop()
            i, row = ins[at], widest_row[at, number][1]
            if span := spans.get(at):
                parts = BREAK.split(english.get(extract.ident(span)) or span.jp)
                if row and parts[0] and measure(shown(row + parts[0])) > most:
                    wide[at] = max(wide.get(at, (0, "")), (measure(shown(row + parts[0])), shown(row + parts[0])))
                for k in range(0, len(parts), 2):
                    if k:
                        row, number = "", 0 if parts[k - 1] == "w" else min(number + 1, 4)
                    row += parts[k]
                    if parts[k] and number > 1:
                        third[at] = shown(row)
                reach(span.end, number, row)
                continue
            if i.kind == "nl" or (i.kind == "cmd" and i.op in ROW_ENDS):
                row, number = "", min(number + 1, 4) if i.op == 0x4C and i.kind == "cmd" else 0
            for target in successors(i):
                reach(target, number, row)
    return wide, third


def missing_spaces(ins, spans, english):
    """{offset of a string: message}: it ends a sentence or word, and another string goes on in its row without a space."""
    todo, seen, found = [(at, "", None) for at in ins], set(), {}
    while todo:
        at, row, last = todo.pop()  # last: the string that ended in this row
        if at not in ins or (at, last) in seen:
            continue
        seen.add((at, last))
        i = ins[at]
        if span := spans.get(at):
            text = english.get(extract.ident(span)) or span.jp
            before, after = shown(row), shown(BREAK.split(text)[0])
            if last is not None and re.search(r"[A-Za-z!?]", before) and re.match(r"[A-Za-z.\"]", after) \
                    and not before.endswith((" ", "--")):
                found[last] = f"no space at its end, the row goes on: {before[-20:]}{after[:20]}"
            parts = BREAK.split(text)
            todo.append((span.end, parts[-1] if len(parts) > 1 else row + text, at))
            continue
        if i.kind == "nl" or (i.kind == "cmd" and i.op in ROW_ENDS | {0x57}):  # 57 closes the window
            row, last = "", None
        todo += [(target, row, last) for target in successors(i)]
    return found


def row_problems(data, english):
    """Rows that several translated strings share and are too long, and translated strings that draw a third row
    where the Japanese draws two (the first scrolls away unread). Yields (offset of the string, message)."""
    ins = {i.at: i for i in scr.parse(data)}
    spans = {s.start: s for s in extract.scenario(data)[0] if s.form == "scn"}
    found = []
    for measure, most, unit in ((len, boxes_px.DIALOGUE.chars, "characters"),
                                (lambda s: font.measure(s, font.CELL), boxes_px.DIALOGUE.units, "units")):
        wide, third = walk_rows(ins, spans, english, measure, most)
        found += [(at, f"{width} {unit}, a row holds {most}: {row}") for at, (width, row) in wide.items()]
    japanese = walk_rows(ins, spans, {}, len, 10 ** 6)[1]
    found += [(at, f"a third row, the window holds 2: {row}") for at, row in third.items() if at not in japanese]
    found += missing_spaces(ins, spans, english).items()
    yield from sorted((at, m) for at, m in found if extract.ident(spans[at]) in english)


def scenario_problems():
    """row_problems of every translated scenario script."""
    for _, layout, stem, data in extract.sources():
        if layout != "scenario" or not (ROOT / f"script/{stem}.json").exists():
            continue
        doc = json.loads((ROOT / f"script/{stem}.json").read_text(encoding="utf-8"))
        english = {e["id"]: e["en"] for e in doc["entries"] if e["en"]}
        yield from (f"{stem} {at:06x}: {message}" for at, message in row_problems(data, english))


# Fields of a typed name: (most letters, the pixels of asm/name_entry.asm, the size it is drawn at when it fits).
NAME_PX = {k: int(v) for k, v in re.findall(r"^NAME_(\w+)_PX\s+equ\s+(\d+)",
                                            (ROOT / "asm/vwf.asm").read_text(encoding="utf-8"), re.M)}
NAME_FIELDS = {"family name": (6, NAME_PX["FAMILY"], 24), "given name": (6, NAME_PX["GIVEN"], 24),
               "nickname": (10, NAME_PX["NICK"], 24), "ranking name": (20, NAME_PX["RANK"], 24),
               "ranking list": (20, NAME_PX["LIST"], 26)}
SMALLEST_NAME = 12  # a size still read on a TV


def name_size(name, pixels, size):
    """The size a name is drawn at (name_fit of asm/vwf.asm)."""
    while font.measure(name, size) > pixels:
        size -= 1
    return size


def name_problems():
    """The widest names the player can type, in the fields that draw them."""
    for field, (letters, pixels, size) in NAME_FIELDS.items():
        if (fitted := name_size(FAMILY[0] * letters, pixels, size)) < SMALLEST_NAME:
            yield f"{field}: {letters} of {FAMILY[0]!r} need size {fitted} to fit {pixels} pixels"


def main(marker=False):
    rows, bad = [], [*battle_problems(), *scenario_problems(), *name_problems()]
    for stem, e in boxes_px.entries():
        bad += problems(stem, e)
        if box := boxes_px.box(stem, e):
            rows.append("\t".join((f"{stem}:{e['id']}", box.group, *(e[k].replace("[n]", "\\n") for k in ("jp", "en")))))
    (ROOT / "work").mkdir(exist_ok=True)
    (ROOT / TEXT).write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
    print("\n".join(bad[:50]) or f"English lines: ok ({len(rows)} strings)")
    steps = [["tools/run_skill.py", "boxes.py", TEXT, BOXES]]
    if marker:
        steps += [["tools/marker.py"], ["tools/smoke.py", "build/marker.iso"]]
    failed = [s for s in steps if subprocess.run([sys.executable, "-X", "utf8", *s], cwd=ROOT).returncode]
    return bool(bad or failed)


if __name__ == "__main__":
    sys.exit(main("--marker" in sys.argv[1:]))
