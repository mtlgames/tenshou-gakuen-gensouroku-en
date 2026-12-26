"""Marker build: every string replaced by its id and filler text up to its budget, to see which box shows what.

usage: python -X utf8 tools/marker.py [STEM ...]   # -> build/marker.iso; STEM: only these script/ files (prefix)

A string's id is written <id>. printf conversions stay, in order. The budgets are the boxes of tools/boxes_px.py."""
import json
import re
import sys

import boxes_px
import build
import extract
import font

OUT = build.ROOT / "build/marker.iso"
FILLER = "Quick wizards jump over the lazy dogs, mixing five boxes of quality ink while kids laugh and play".split()
FORMAT = re.compile(r"%[-.0-9]*[a-z]")


def line(start, room, chars, seed):
    """start plus filler words up to room units wide (26 = one full-width character) and chars characters."""
    out, room, chars = start, room - font.measure(start, font.CELL), chars - len(start.encode("cp932"))
    for i in range(200):
        word = (" " if out else "") + FILLER[(seed + i) % len(FILLER)]
        width = font.measure(word, font.CELL)
        if width > room or len(word) > chars:
            break
        out, room, chars = out + word, room - width, chars - len(word)
    # single letters up to the edge, so the shot shows the last usable pixel
    return out + "x" * max(0, min(room // font.widths()[ord("x")], chars))


def marker(stem, e):
    box = boxes_px.box(stem, e)
    name = f"<{e['id'].lstrip('0') or '0'}>"
    if font.measure(name, font.CELL) > box.units:
        name = name.strip("<>")
    first = " ".join([name, *FORMAT.findall(e["jp"])])
    lead = "　" * (len(e["jp"]) - len(e["jp"].lstrip("　"))) if stem == "exe" else ""  # room for a picture
    seed, text = int(e["id"], 16) % len(FILLER), []
    for page, lines in enumerate(boxes_px.pages(e, box)):
        text.append("[n]".join(line(lead + first if page == i == 0 else "", box.units, box.chars, seed + 7 * i)
                               for i in range(lines)))
    text = "[w]".join(text)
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
    build.build(work, OUT, *build.english(texts(sys.argv[1:]), work))
    print(f"built {OUT.relative_to(build.ROOT)}")
