"""Marker build: every string replaced by its id and filler text up to its budget, to see which box shows what.

usage: python -X utf8 tools/marker.py [STEM ...]   # -> build/marker.iso; STEM: only these script/ files (prefix)
       python -X utf8 tools/marker.py --torture    # -> build/torture.iso: every dialogue shows all ASCII characters

A string's id is written <id>. printf conversions and [c:..] commands (the hero's names, effects) stay, in order. The budgets are the boxes of tools/boxes_px.py."""
import json
import re
import sys

import boxes_px
import build
import extract
import font
import width_gate

TORTURE = "--torture" in sys.argv[1:]
OUT = build.ROOT / ("build/torture.iso" if TORTURE else "build/marker.iso")
FILLER = "Quick wizards jump over the lazy dogs, mixing five boxes of quality ink while kids laugh and play".split()


def line(start, room, chars, seed):
    """start plus filler words up to room units wide (26 = one full-width character) and chars characters."""
    drawn = width_gate.shown(start)
    out, room, chars = start, room - font.measure(drawn, font.CELL), chars - len(drawn.encode("cp932"))
    for i in range(200):
        word = (" " if out else "") + FILLER[(seed + i) % len(FILLER)]
        width = font.measure(word, font.CELL)
        if width > room or len(word) > chars:
            break
        out, room, chars = out + word, room - width, chars - len(word)
    # single letters up to the edge, so the shot shows the last usable pixel
    return out + "x" * max(0, min(room // font.widths()[ord("x")], chars))


def torture(box, first):
    """Every ASCII character, and a line with as many characters as the box can hold. first: lines free on page 1."""
    lines = ["!\"#$%&'()*+,-./0123456789:;<=>?@", "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz",
             "[x:5b]\\[x:5d]^_`{|}~ AVA To. fi ffl", "i" * box.chars, "l" * box.chars]
    pages = [lines[:first], *(lines[i:i + 2] for i in range(first, len(lines), 2))]
    return "[w]".join(map("[n]".join, pages)) + "[w]end"  # one line: the next text may join it


def marker(stem, e):
    box = boxes_px.box(stem, e)
    if TORTURE and e["kind"] == "dlg":
        return torture(box, boxes_px.pages(e, box)[0])
    name = f"<{e['id'].lstrip('0') or '0'}>"
    if font.measure(name, font.CELL) > box.units or len(name) > box.chars:
        name = name.strip("<>")
    if box.group == "training ranking":  # the rank goes over the first character
        return e["jp"][0] + e["id"][-3:]
    if box.group == "place name":  # each is a long text here (82 in English): wide letters keep the list short
        return name + "W" * int((box.units - font.measure(name, font.CELL)) // font.widths()[ord("W")])
    first = " ".join([name, *boxes_px.FORMAT.findall(e["jp"]), *filter(None, ["".join(re.findall(r"\[c:[^\]]*\]", e["jp"]))])])
    lead = "　" if box.group == "config help" else ""  # room for the picture of the button
    seed, text = int(e["id"], 16) % len(FILLER), []
    if box.group == "extras text":
        return "[n]".join(jp and line(first if i == 0 else "", box.units, box.chars, seed + 7 * i).replace(",", "")
                          + "/" * jp.endswith("/") for i, jp in enumerate(e["jp"].split("[n]")))
    for page, lines in enumerate(boxes_px.pages(e, box)):
        room = box.units - (lines * box.units - boxes_px.BANNER) // lines if box.wraps else box.units
        text.append("[n]".join(line(lead + first if page == i == 0 else "", room, box.chars, seed + 7 * i)
                               for i in range(lines)))
    if box.wraps:
        return text[0].replace("[n]", " ")
    text = "[w]".join(text) +"[n]" * e["jp"].endswith("[n]")
    return text.replace(",", "") if stem.startswith("omake/") else text  # a comma ends a CSV column


def texts(only=()):
    out = {}
    for path in extract.SCRIPT.rglob("*.json"):
        stem = path.relative_to(extract.SCRIPT).with_suffix("").as_posix()
        if only and not stem.startswith(tuple(only)):
            continue
        entries = json.loads(path.read_text(encoding="utf-8"))["entries"]
        out[stem] = {e["id"]: marker(stem, e) for e in entries if boxes_px.box(stem, e)}
    return out


if __name__ == "__main__":
    work = build.ROOT / "build/work"
    build.build(work, OUT, *build.english(texts([a for a in sys.argv[1:] if a != "--torture"]), work))
    print(f"built {OUT.relative_to(build.ROOT)}")
