"""The width gate: every text group has a box measured in game, and no English line is wider than its box.

    python -X utf8 tools/width_gate.py            export work/text.tsv, run the skill's boxes.py, lint the English
    python -X utf8 tools/width_gate.py --marker   also build build/marker.iso and boot it (~1 min)

The groups and widths are in tools/boxes_px.py; docs/boxes.tsv has one row and one shot for each group."""
import re
import subprocess
import sys

import boxes_px
import font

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


def main(marker=False):
    rows, bad = [], []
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
