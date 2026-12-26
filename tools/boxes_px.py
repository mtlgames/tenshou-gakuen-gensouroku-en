"""Which box each string is drawn in, and how much English fits there.

    python -X utf8 tools/boxes_px.py     every group: strings, widest Japanese, box (docs/boxes.tsv has the shots)

Widths are in units: 26 = one full-width character of the box's font size, so a width holds for any size
(font.measure(text, 26))."""
import json
import re
from collections import defaultdict
from pathlib import Path
from typing import NamedTuple

ROOT = Path(__file__).resolve().parents[1]


class Box(NamedTuple):
    group: str
    units: int        # width of one line
    lines: int = 0    # 0 = as many as the Japanese has
    chars: int = 999  # characters per line the engine can hold
    wraps: bool = False  # the engine breaks the lines itself, at spaces: no [n]


FORMAT = re.compile(r"%(?:[-.0-9]*[a-z]|\d)")  # filled in by the game: number, name; %1 = who can use the item


def jp_units(jp):
    """Width of the widest line of the Japanese: its half cells, 13 units each."""
    return max(13 * len(re.sub(r"\[[^\]]*\]", "", part).encode("cp932")) for part in re.split(r"\[[nw]\]", jp))


DIALOGUE = Box("dialogue", 520, 2, 64)
BATTLE = Box("battle message", 520, 2, 36)
ONE_LINE = DIALOGUE._replace(lines=1)  # another string follows on the second line

# Width of each other box: at least its widest Japanese line.
WIDTH = {
    "choice": 468, "place name": 290, "battle condition": 572, "speaker name": 136,
    "character name": 146, "item name": 182, "skill name": 182,
    "album title": 468, "extras sound title": 468, "extras character name": 220, "extras text": 520,
    "ranking name": 260, "hero name": 104, "hero nickname": 130, "save slot": 130, "save chapter": 160, "save place": 208, "save time": 140,
    "save money": 175, "save yes or no": 78,
    "memory card message": 650, "battle popup": 520, "battle reward": 520, "battle command": 108,
    "battle menu": 104, "battle turn": 130, "form of address": 104, "battle result": 182, "battle result label": 86, "bonus effect": 156,
    "rank": 104, "battle bonus": 156, "confirm": 468, "yes or no": 78, "formation menu": 108, "formation count": 56, "party count": 160,
    "name label": 62, "nickname label": 104, "error message": 494, "map place": 300, "map menu": 104, "map heading": 156, "map message": 520,
    "map question": 468,
    "training rules": 624,"training result": 468,"training ranking": 76, "ranking unit": 34, "shop menu": 108, "shop number": 26,
    "shop count": 52, "extras help": 286, "extras locked": 208,"extras sound menu": 78,
    "config help": 468,
}
SMALL = {"skill name": 234}  # a wider one, up to this, is drawn at three quarters of the size (tools/fields.py)
BANNER = 800  # a description is also shown whole in battle, on one line across the screen
CHARS = {"choice": 39,           # the game stops at a longer one
         "form of address": 15,  # copied to 16 bytes on the stack
         "hero name": 5, "hero nickname": 8,  # the game copies that many; never a long text: dialogue shows its code
         "training ranking": 6}  # changed in place, eight bytes: the game writes the rank over its first character

# Executable strings by file offset: from, up to, group (a Box for the message window; None: not translated).
EXE = (
    (0xA8A80, 0xA8AA0, None),               # save title in the console's own browser (full-width only)
    (0xAD000, 0xAD200, "ranking name"),
    (0xBEB18, 0xBEB28, "hero nickname"),
    (0xBF5C0, 0xBF5E8, "save slot"),
    (0xBF5E8, 0xBF5F8, "save time"),
    (0xBF5F8, 0xBF608, "save money"),
    (0xBF608, 0xBFD78, "memory card message"),
    (0xBFD78, 0xC01B0, None),               # test mode
    (0xC01B8, 0xC01C8, "battle popup"),
    (0xC04B8, 0xC0AD0, None),               # test mode: battle list
    (0xC0AD8, 0xC0B38, "battle reward"),
    (0xC0F68, 0xC1010, "battle command"),
    (0xC1018, 0xC1048, "battle menu"),
    (0xC1048, 0xC1058, "battle turn"),
    (0xC12D8, 0xC12E8, "form of address"),
    (0xC12E8, 0xC1400, "error message"),
    (0xC17A8, 0xC1AF0, None),               # battle debug viewer, never switched on
    (0xC1AF8, 0xC1B18, "battle result"),
    (0xC1B68, 0xC1B98, "battle reward"),
    (0xC1C18, 0xC1C80, "bonus effect"),
    (0xC1CA0, 0xC2098, "rank"),
    (0xC2208, 0xC2260, "battle bonus"),
    (0xC2310, 0xC2320, "party count"),
    (0xC2320, 0xC2338, "confirm"),
    (0xC50B0, 0xC50C0, "hero nickname"),
    (0xC5120, 0xC5138, "confirm"),
    (0xC5EC0, 0xC5ED0, "form of address"),
    (0xC6090, 0xC6270, "error message"),
    (0xC6AF8, 0xC6DB8, DIALOGUE),
    (0xC6DB8, 0xC6DE0, None),               # replaced in code by C8518
    (0xC6DE0, 0xC7230, DIALOGUE),
    (0xC7230, 0xC7260, None),               # replaced in code by C8538
    (0xC7260, 0xC8408, DIALOGUE),
    (0xC8408, 0xC8458, ONE_LINE),
    (0xC8458, 0xC8580, DIALOGUE),
    (0xC8580, 0xC85A8, "error message"),
    (0xC85A8, 0xC8670, DIALOGUE),
    (0xC8670, 0xC86F0, "map place"),
    (0xC8898, 0xC88C0, "error message"),
    (0xC8928, 0xC8958, "map menu"),
    (0xC8968, 0xC8978, "map heading"),
    (0xC8978, 0xC89A0, "map message"),
    (0xC89A0, 0xC89B8, "map question"),     # starts at a fixed x, so that the Japanese is centred
    (0xC8A00, 0xC8A38, "error message"),
    (0xC8A58, 0xC8AF8, "save place"),
    (0xC8AF8, 0xC8B18, "save chapter"),
    (0xC8B98, 0xC8FB0, "training rules"),
    (0xC9010, 0xC9218, "training result"),
    (0xC9478, 0xC94B0, None),               # column names of the extras' CSV files
    (0xC94B0, 0xC94C8, "extras help"),
    (0xC94C8, 0xC9500, "extras locked"),
    (0xC9518, 0xC9538, None),               # no code reads them
    (0xC9538, 0xC9568, None),               # debug page of the extras, never switched on (gp-0x5DB8)
    (0xC9670, 0xC9698, "config help"),
    (0xC96D8, 0xC9730, None),               # test mode
    (0xD9A20, 0xD9A30, "hero name"),
    (0xD9C70, 0xD9C90, "save yes or no"),
    (0xDA478, 0xDA4B0, "battle popup"),
    (0xDA4B8, 0xDA690, None),               # test mode
    (0xDA6E0, 0xDA720, "battle command"),
    (0xDA7F0, 0xDA818, "form of address"),
    (0xDA870, 0xDA9A0, None),               # battle debug viewer
    (0xDA9B0, 0xDA9C0, "battle result label"),  # a number follows 91 pixels after its start
    (0xDA9C0, 0xDA9D8, "battle result"),
    (0xDA9D8, 0xDA9E0, "battle result label"),
    (0xDAA40, 0xDAA50, "bonus effect"),
    (0xDAA50, 0xDAB28, "rank"),
    (0xDAB28, 0xDAC30, "formation menu"),
    (0xDAC38, 0xDAC40, "formation count"),
    (0xDAC40, 0xDAC50, "yes or no"),
    (0xDAE68, 0xDAE78, "hero name"),
    (0xDAE78, 0xDAE88, "yes or no"),
    (0xDAE90, 0xDAE98, "name label"),
    (0xDAE98, 0xDAEA0, "nickname label"),
    (0xDAED8, 0xDAF58, None),               # digits, copied two bytes at a time
    (0xDAF58, 0xDAF80, "form of address"),
    (0xDAFB0, 0xDAFB8, None),               # minus sign, the same
    (0xDB128, 0xDB148, "shop menu"),
    (0xDB148, 0xDB178, "shop number"),
    (0xDB178, 0xDB1F0, "shop count"),
    (0xDB200, 0xDB210, ONE_LINE),
    (0xDB258, 0xDB268, "yes or no"),
    (0xDB2A0, 0xDB328, "map place"),
    (0xDB348, 0xDB358, "yes or no"),
    (0xDB380, 0xDB3D8, "save chapter"),
    (0xDB3F8, 0xDB400, "training ranking"),
    (0xDB408, 0xDB420, "training result"),
    (0xDB420, 0xDB440, "ranking unit"),
    (0xDB458, 0xDB4B0, None),               # column names of the extras' CSV files
    (0xDB4B0, 0xDB4C8, "extras sound menu"),
    (0xDB4C8, 0xDB4D8, None),               # column names
    (0xDB4E8, 0xDB4F8, None),               # the same debug page
    (0xDB4F8, 0xDB500, None),               # column names
    (0xDB670, 0xDB690, None),               # test mode
)
SYSTEM = ((0, 0x7D00, "character name"), (0x7D00, 0xC800, "item name"), (0xC800, 0x1B260, "skill name"),
          (0x1B260, 0x1BA00, "item name"), (0x1BA00, 0x20449, None),  # enemy AI types, only in the debug viewer
          (0x20449, 0x21211, Box("description", 208, 4, wraps=True)),   # items: the shop's box holds four lines
          (0x21211, 0x30000, Box("description", 208, 5, wraps=True)))   # skills: only in the party setup
FILES = {"advlist_advmode": "speaker name", "advlist_bg": None, "omake/album": "album title",
         "omake/character": "extras character name", "omake/bgm": "extras sound title",
         "omake/se": "extras sound title", "omake/voice": "extras sound title"}
KINDS = {"choice": "choice", "place": "place name", "condition": "battle condition", "text": "extras text"}


def box(stem, e):
    """The Box of a script/ entry, or None for text that must stay Japanese (never shown, or a lookup key)."""
    if e["kind"] == "dlg":
        return BATTLE if stem.startswith("battle/") else DIALOGUE
    if stem in ("exe", "system"):
        at = int(e["id"], 16)
        found = [group for low, high, group in (EXE if stem == "exe" else SYSTEM) if low <= at < high]
        assert len(found) == 1, f"{stem} {e['id']} {e['jp']}: in {len(found)} groups"
        group = found[0]
    else:
        group = FILES[stem] if stem in FILES else KINDS[e["kind"]]
    return Box(group, WIDTH[group], chars=CHARS.get(group, 999)) if isinstance(group, str) else group


def pages(e, b):
    """Lines allowed on each page of the string ([w] starts a page). The window holds b.lines; a page that shares it
    with a neighbour (e["joined"]), and a box with no fixed number of lines, gets as many as the Japanese has."""
    japanese = [page.count("[n]") + 1 for page in e["jp"].removesuffix("[n]").split("[w]")]
    out = [b.lines or n for n in japanese]
    joined = e.get("joined", "")
    if joined in ("before", "both"):
        out[0] = japanese[0]
    if joined in ("after", "both"):
        out[-1] = japanese[-1]
    return out


def join_break(e):
    """The break a dialogue string may start with although the Japanese has none: it ends the row the string before it
    is in, so it adds no row of its own (width_gate.row_problems counts the window's rows)."""
    return "[n]" if e["kind"] == "dlg" and e.get("joined") in ("before", "both") else ""


def frame(text, b):
    """The parts English must keep. A last [n] (another string follows on the next line); in the extras' profiles, "/"
    ends a line, a line without it ends the page, and an empty line starts the next section."""
    if b.group != "extras text":
        return text.endswith("[n]")
    return [line[-1:] == "/" if line else None for line in text.split("[n]")]


def entries():
    """(stem, entry) of every string in script/."""
    for path in sorted((ROOT / "script").rglob("*.json")):
        stem = path.relative_to(ROOT / "script").with_suffix("").as_posix()
        for e in json.loads(path.read_text(encoding="utf-8"))["entries"]:
            yield stem, e


if __name__ == "__main__":
    groups = defaultdict(list)
    for stem, e in entries():
        b = box(stem, e)
        groups[b and b.group].append((jp_units(e["jp"]), b and b.units, stem, e["id"], e["jp"]))
    for group, rows in sorted(groups.items(), key=lambda g: str(g[0])):
        jp, units, stem, ident, text = max(rows)
        print(f"{group}\t{len(rows)}\tJP {jp}\tbox {units}\t{stem} {ident} {text[:40]}" + ("  OVER" if units and jp > units else ""))
