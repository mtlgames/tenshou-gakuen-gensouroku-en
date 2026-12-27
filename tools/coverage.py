"""Which English lines the tours put on the screen, for the skill's textcover.py.

    python -X utf8 tools/coverage.py      work/qa/coverage/strings.tsv and log.txt from the last tours, then textcover.py with
                                          docs/text_unshown.tsv; exits 1 if a line was never shown and has no reason there

A script line was shown when every piece of its text is in a page of tools/tour.py that has its shot; any other line when
every piece is in a string the screens of tools/menus.py and tools/records.py drew (tools/debug/drawn.lua). The game has no string ids, so the
addresses textcover.py wants are the numbers of the lines."""
import re
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor

import arc
import batches
import extract
import fields
import iso9660
import textfmt
import tour

OUT, WAIVED = tour.ROOT / "work/qa/coverage", tour.ROOT / "docs/text_unshown.tsv"
LONG = re.compile(rb"\x01([\x80-\xff])([\x80-\xff])")
# commands and printf conversions break a line into pieces; so do the marks of the extras' lists (/ ` @)
CUT = re.compile(r"\[[^\]]*\]|%\d|%[.\d]*[a-z]|[/,`]")


def system():
    with open(tour.ISO, "rb") as f:
        at = next(lba * 2048 for path, lba, *_ in iso9660.listing(f) if path == "/IMAGE.BIN")
        entry = next(e for e in arc.entries(f, at) if (extract.classify(e[0]) or ("",))[0] == "system")
        return arc.read(f, entry, at)


def whole(text, data):
    """The text with its long texts read from SYSTEM.DAT."""
    def long(m):
        at = fields.LONG_BASE + 4 * ((m[1][0] & 0x7F) | (m[2][0] & 0x7F) << 7)
        return data[at:data.index(b"\0", at)] if at < len(data) else m[0]
    return LONG.sub(long, text)


def drawn(data, mark="DRAWN "):
    """Every string the menus drew (mark "OFFSCREEN ": those beside the screen, never seen)."""
    found = set()
    for log in (tour.ROOT / "work/qa/menus").glob("*/log.txt"):
        for line in log.read_text(encoding="utf-8", errors="replace").splitlines():
            if line.startswith(mark):
                found.add(whole(bytes.fromhex(line[len(mark):]), data))
    if mark != "DRAWN ":
        return found
    for run in (tour.ROOT / "work/qa/menus").glob("record_*/list.txt"):  # a dialogue window's text is drawn letter by letter
        for line in run.read_text(encoding="ascii").splitlines():
            name, _, text = line.partition("\t")
            if text and (run.parent / f"{name}.png").exists():
                found.add(whole(bytes.fromhex(text), data))
    return found


def paged(kind):
    """The text of every page the tour has a shot of."""
    shots = {p.stem for p in tour.OUT.glob("*/*.png")}
    return {text for shot, (_, text) in tour.plan(kind)[1].items() if shot in shots}


def main():
    data = system()
    with ProcessPoolExecutor(2) as pool:
        pages = {whole(text, data) for found in pool.map(paged, ("scenario", "battle")) for text in found}
    drew = drawn(data)
    ground = {"script": b"\n".join(pages), "menu": b"\n".join(re.sub(rb"[/,`]", b"\n", d) for d in drew)}
    ids, seen = [], []
    for i, u in sorted(batches.index().items()):
        if not u["en"]:
            continue
        ids.append(i)
        _, e = u["places"][0]
        stem = str(u["stem"])  # a battle's title, aims and choices are drawn like a menu
        script = stem.startswith("scenario") or stem.startswith("battle") and e["kind"] not in ("condition", "choice")
        where = ground["script" if script else "menu"]
        pieces = [p.strip() for p in CUT.split(e["en"]) if p.strip()]
        if all(textfmt.encode(p, "exe") in where for p in pieces):
            seen.append(len(ids))
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "strings.tsv").write_text("".join(f"{i}\t{n:06x}\n" for n, i in enumerate(ids, 1)), encoding="utf-8")
    (OUT / "log.txt").write_text("".join(f"TEXT {n:06x}\n" for n in seen), encoding="utf-8")
    print(f"{len(seen)} of {len(ids)} lines shown", flush=True)
    beside = sorted(drawn(data, "OFFSCREEN "))
    for text in beside:
        print("OFFSCREEN ", text)
    return subprocess.run([sys.executable, "-X", "utf8", "tools/run_skill.py", "textcover.py", str(OUT), str(OUT / "strings.tsv"),
                           "--waive", str(WAIVED)], cwd=tour.ROOT).returncode or bool(beside)


if __name__ == "__main__":
    sys.exit(main())
