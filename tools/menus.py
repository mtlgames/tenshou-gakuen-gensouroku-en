"""The menu tour: walks the menus and scenes of tools/debug/menus.tsv and puts the screen before each button on a sheet.

    python -X utf8 tools/menus.py [REGEX]        the English build: work/qa/tour/menu/<name>_<n>.png
    python -X utf8 tools/menus.py --jp [REGEX]   the original disc: work/qa/tour_jp/menu/..., for the reviewers to compare

A row: name, scene (warp.lua, with the frames of the cold boot after @, and more of its variables after a space), buttons
in warp.lua's form (`circle*3/60 down 200`). A scene `sav:NAME` is a cold boot with work/saves/NAME.ps2. A run is skipped while the row, warp.lua and the files
of the disc its scene can show are unchanged (a savestate: while the disc is)."""
import hashlib
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageChops, ImageStat

import arc
import extract
import iso9660
import tour

sys.path.append(str(tour.ROOT / "tools/debug"))
import explore  # noqa: E402

LIST, WARP = tour.ROOT / "tools/debug/menus.tsv", tour.ROOT / "tools/debug/warp.lua"
DRAWN = tour.ROOT / "tools/debug/drawn.lua"  # logs what is drawn, for tools/coverage.py


def rows(only=""):
    lines = [line.split("\t") for line in LIST.read_text(encoding="utf-8").splitlines() if line and line[0] != "#"]
    assert all(len(r) == 3 for r in lines), [r for r in lines if len(r) != 3]
    assert len({r[0] for r in lines}) == len(lines), "two rows with one name"
    return [r for r in lines if re.search(only, r[0])]


def stamp(iso):
    st = iso.stat()
    return f"{st.st_size} {st.st_mtime_ns} {hashlib.sha1(WARP.read_bytes()).hexdigest()}"


@lru_cache
def files(iso, _changed):
    """(layout of tools/extract.py or None, name, hash) of every file of the disc's archive, and of the executable."""
    found = []
    with open(iso, "rb") as f:
        listing = {path: (lba * 2048, size) for path, lba, size, *_ in iso9660.listing(f)}
        base = listing["/IMAGE.BIN"][0]
        for entry in arc.entries(f, base):
            found.append(((extract.classify(entry[0]) or (None,))[0], entry[0], hashlib.sha1(arc.read(f, entry, base)).hexdigest()))
        at, size = listing["/SLPM_655.98"]
        f.seek(at)
        return [*found, ("exe", "exe", hashlib.sha1(f.read(size)).hexdigest())]


def shown(iso, scene):
    """Hash of what a scene can show: without the story scripts for a menu, without the extras' texts outside the extras."""
    skip = set()
    if re.match(r"(map|shop|formation|battle_command|titlemenu|name|config|mode)\b|map_", scene):
        skip = {"scenario"} if scene.startswith("mode") else {"scenario", "csv", "text"}
    kept = [x for x in files(iso, iso.stat().st_mtime_ns) if x[0] not in skip]
    return hashlib.sha1(repr(kept).encode() + WARP.read_bytes()).hexdigest()


def done(out, key):
    """Was this run already made with this key? Forgets the old one if not."""
    mark = out / "done.txt"
    if mark.exists() and mark.read_text(encoding="utf-8") == key:
        return True
    mark.unlink(missing_ok=True)
    return False


def make_state(iso, out, scene):
    """The savestate of a scene, from a cold boot."""
    if scene.startswith("sav:"):
        return tour.ROOT / f"work/saves/{scene[4:]}.ps2"
    name, _, more = scene.partition(" ")
    name, _, frames = name.partition("@")
    folder = out / f"state_{re.sub(r'\W+', '_', scene)[:40]}_{hashlib.sha1(scene.encode()).hexdigest()[:6]}"
    key = f"{stamp(iso)} {scene}"
    if not done(folder, key):
        args = [a for v in more.split() for a in ("--var", v)]
        if tour.emu(folder, "--script", str(WARP), "--var", f"SCENE='{name}'", *args, "--frames", frames or "3700",
                    "--state-out", str(folder / "state.p2s"), iso=iso):
            (folder / "done.txt").write_text(key, encoding="utf-8")
    return folder / "state.p2s"


def moments(steps):
    """The frame just before each button, when the screen has settled, and the last one. `900 -` waits: every 150."""
    frame, found = 0, []
    for step in steps.split(";"):
        length, button = step.split()
        if button == "-":
            found += range(frame + 150, frame + int(length) - 149, 150)
        elif frame:
            found.append(frame - 1)
        frame += int(length)
    return [*found, frame - 1]


def different(shots):
    """Without the shots of a screen that was shown before."""
    kept = []
    for shot in shots:
        small = Image.open(shot).convert("L").resize((320, 240))
        if small.getextrema()[1] > 40 and all(ImageStat.Stat(ImageChops.difference(small, k)).mean[0] > 0.15 for k, _ in kept):
            kept.append((small, shot))
    return [shot for _, shot in kept]


def walk(iso, out, row, state):
    name, scene, buttons = row
    folder = out / name
    key = f"{shown(iso, scene)} {row}"
    if not done(folder, key):
        state = state.result()
        for old in folder.glob("*.png"):
            old.unlink()
        steps, _ = explore.route(buttons + " 60")
        ok = tour.emu(folder, "--sav" if state.suffix == ".ps2" else "--state-in", str(state), "--script", str(DRAWN), "--route-str", steps, "--shots", ",".join(map(str, moments(steps))), iso=iso)
        if not ok:
            return f"{name}: FAILED"
        (folder / "done.txt").write_text(key, encoding="utf-8")
    shots = different(sorted(folder.glob("f0*.png")))
    sheets = tour.SHEETS if iso == tour.ISO else tour.ROOT / "work/qa/tour_jp"
    for old in (sheets / "menu").glob(f"{name}_[0-9][0-9].png"):
        old.unlink()
    for n in range(0, len(shots), 9):
        tour.sheet(sheets / "menu" / f"{name}_{n // 9 + 1:02d}.png", shots[n:n + 9], tour.PICTURE)
    return f"{name}: {len(shots)} screens"


def main(argv):
    iso = arc.ISO if "--jp" in argv else tour.ISO
    out = tour.ROOT / ("work/qa/menus_jp" if "--jp" in argv else "work/qa/menus")
    wanted = rows(*[a for a in argv if a != "--jp"])
    sheets, named = tour.SHEETS if iso == tour.ISO else tour.ROOT / "work/qa/tour_jp", {r[0] for r in rows()}
    for old in (sheets / "menu").glob("*.png"):  # of rows that are gone
        if old.stem.rpartition("_")[0] not in named:
            old.unlink()
    with ThreadPoolExecutor(8) as pool:
        iso = Path(iso)
        stale = [r[1] for r in wanted if not done(out / r[0], f"{shown(iso, r[1])} {r}")]
        states = {scene: pool.submit(make_state, iso, out, scene) for scene in dict.fromkeys(stale)}  # before the walks
        work = [pool.submit(walk, iso, out, r, states.get(r[1])) for r in wanted]
        lines = [print(w.result(), flush=True) or w.result() for w in work]
    return any("FAILED" in x for x in lines)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
