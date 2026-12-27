"""Texts of SYSTEM.DAT and the executable the menu tour cannot reach one by one: a viewer puts each on a screen that shows its kind.

    python -X utf8 tools/records.py [KIND ...]      work/qa/tour/record/<kind>_<n>.png

skill, item, character: names and descriptions (tools/debug/records.lua); message: what the shop, the fortune teller, the
trials and the training say; card: the memory card's messages; banner, training: the line at the top of a battle or a training;
saved, episode: the list of saves; effect, condition: a soul god's bonus; rank; place (tools/debug/messages.lua). Starts from the
states of the menu tour. A run is skipped while the disc, its viewer and its row below are unchanged."""
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor

import menus
import textfmt
import tour
from menus import explore

DEBUG = tour.ROOT / "tools/debug"
# kind: (offsets of the first and last text, {variables of the viewer}, menus.tsv scene, buttons to get there, (cut, columns, rows))
# records.lua: WORDS of a record that hold text, TARGETS: the records the page shows; messages.lua: PLACE, ROW
RECORDS = {
    "skill": ([(0xC800, 0x20448)], {"WORDS": "{0,4,8,12,0x38}", "TARGETS": "{0x16C4C}"}, "formation@3700",
              "200 circle 60 down down down circle 100", ((408, 45, 628, 445), 8, 3)),
    "item": ([(0x7D00, 0xC7FF)], {"WORDS": "{0,4,8,12,0x3C}", "TARGETS": "{0x8080}"}, "shop@3700", "300 circle 150",
             ((345, 75, 610, 460), 7, 3)),
    "character": ([(0x140, 0x7CFF)], {"WORDS": "{0,4}", "TARGETS": "{0xB40,0x1B80,0x1CC0}"}, "formation@3700", "200 right 100",
                  ((0, 200, 220, 270), 8, 12))}
SAVES = "900 start 150 start 150 circle 500 down 60 circle 300"  # the list of saves; its first is episode 1, "Episode End"
STRINGS = {
    "message": ([(0xC6AF8, 0xC85FF)], {"PLACE": 0x1ED120, "ROW": 65}, "fortune@3700", "300 circle 300", ((0, 284, 640, 480), 2, 7)),
    "card": ([(0xBF5C0, 0xBFC40)], {"PLACE": 0x1BE858}, "formation@3700", "200 circle 60 down down down down down circle 200 circle 200",
             ((0, 180, 640, 220), 2, 24)),
    "banner": ([(0xC01B8, 0xC01BF), (0xC0AD8, 0xC0B2F), (0xDA478, 0xDA4AF)], {"PLACE": 0x1E54E8}, "battle_command@8600", "100",
               ((0, 0, 640, 60), 2, 24)),
    "training": ([(0xC9010, 0xC91FF)], {"PLACE": 0x1F05C8}, "ops:2300@3700", "200 circle 200 circle*20/8 1660",
                 ((0, 30, 640, 90), 2, 24)),
    "saved": ([(0xC8A58, 0xC8AD7)], {"PLACE": 0x1C7AB8}, "sav:stress_wide", SAVES, ((0, 55, 640, 160), 2, 12)),
    "episode": ([(0xDB380, 0xDB3DF)], {"PLACE": 0x1DA380}, "sav:stress_wide", SAVES, ((0, 55, 640, 160), 2, 12)),
    "effect": ([(0xC1C18, 0xC1C6F), (0xDAA40, 0xDAA4F)], {"PLACE": 0x1C0C28}, "ops:2010@3700 POKE={{3000,0x12F048,0x240F0001}}",
               "200 circle 60 down circle 100", ((400, 45, 640, 460), 4, 3)),
    "condition": ([(0xC2208, 0xC224F)], {"PLACE": 0x1C1238},
                  "ops:2010@4200 SOUL=3500 POKE={{3000,0x12F12C,0x240F0004},{3800,0x12E9E0,0x24100008}}",
                  "200 circle 60 down circle 100", ((400, 90, 640, 320), 4, 3)),
    "rank": ([(0xC1CA0, 0xC20FF), (0xDAA50, 0xDAB2F)],{"PLACE": 0x1D9A58}, "formation@3700", "200", ((0, 200, 220, 240), 8, 16)),
    "place": ([(0xC8670, 0xC86EF), (0xDB2A0, 0xDB32F)], {"PLACE": 0x1DA2A0}, "map@4400", "100 l2 100", ((100, 35, 640, 65), 3, 16))}
WIDE = "Trailokyavijaya"  # a wide name


def shown(entry):
    text = re.sub(r"%[.\d]*d", "99", entry["en"]).replace("%s", WIDE)
    return f"{entry['id']}\t{textfmt.encode(text, 'exe').hex()}"


def view(kind):
    file, viewer = ("system", DEBUG / "records.lua") if kind in RECORDS else ("exe", DEBUG / "messages.lua")
    row = (RECORDS | STRINGS)[kind]
    ranges, given, scene, buttons, look = row
    entries = json.loads((tour.ROOT / f"script/{file}.json").read_text(encoding="utf-8"))["entries"]
    entries = [e for e in entries if e.get("en") and any(a <= int(e["id"], 16) <= b for a, b in ranges)]
    listed = "".join((e["id"] if kind in RECORDS else shown(e)) + "\n" for e in entries)
    out = tour.ROOT / "work/qa/menus" / f"record_{kind}"  # tools/coverage.py reads the logs there
    key = f"{menus.shown(tour.ISO, scene)} {row}{viewer.read_bytes() + menus.DRAWN.read_bytes()} {listed}"
    if not menus.done(out, key):
        state = menus.make_state(tour.ISO, out.parent, scene)
        for old in out.glob("*.png"):
            old.unlink()
        out.mkdir(parents=True, exist_ok=True)
        (out / "list.txt").write_text(listed, encoding="ascii", newline="\n")
        steps, _ = explore.route(buttons)
        up = sum(int(s.split()[0]) for s in steps.split(";"))
        given = {"LIST": f"[[{(out / 'list.txt').as_posix()}]]", "FROM": up, **given}
        if not tour.emu(out, "--sav" if state.suffix == ".ps2" else "--state-in", str(state), "--script", str(menus.DRAWN), "--script", str(viewer), "--route-str", steps,
                        *(a for name, value in given.items() for a in ("--var", f"{name}={value}")), "--frames", "400000") \
                or "RECORDS done" not in (out / "log.txt").read_text("utf-8"):
            return f"{kind}: FAILED"
        (out / "done.txt").write_text(key, encoding="utf-8")
    shots = [out / f"{e['id']}.png" for e in entries]
    folder, each = tour.SHEETS / "record", look[1] * look[2]
    for old in folder.glob(f"{kind}_*.png"):
        old.unlink()
    for n in range(0, len(shots), each):
        tour.sheet(folder / f"{kind}_{n // each + 1:02d}.png", shots[n:n + each], look)
    return f"{kind}: {len(shots)} texts"


if __name__ == "__main__":
    menus.shown(tour.ISO, "")  # reads the disc once, before the threads ask
    with ThreadPoolExecutor() as pool:
        lines = [print(x, flush=True) or x for x in pool.map(view, sys.argv[1:] or RECORDS | STRINGS)]
    sys.exit(any("FAILED" in x for x in lines))
