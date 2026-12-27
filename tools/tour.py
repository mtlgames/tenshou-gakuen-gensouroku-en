"""Shows every line of the scripts of a build in the game's own windows, one shot per different page.

    python -X utf8 tools/tour.py state          the states the viewer starts from (again after a change of code, font or
                                                SYSTEM.DAT; the scripts are read from the disc each time)
    python -X utf8 tools/tour.py play [REGEX]   tools/debug/viewer.lua on every page (scripts whose name matches REGEX)
    python -X utf8 tools/tour.py sheets         work/qa/tour/<kind>/*.png: 14 windows each, for the reviewers

The kinds: scenario scripts, battle scripts, and the redrawn pictures scripts put on the screen. Pauses, portraits, voices and jumps are left out; the scenes of tools/debug/scenes.tsv show those. A run whose playlist
and state are unchanged is skipped."""
import csv
import hashlib
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from pathlib import Path

from PIL import Image, ImageChops, ImageStat

import arc
import batl
import extract
import iso9660
import scr

ROOT = Path(__file__).resolve().parents[1]
ISO = ROOT / "build/gensouroku_en.iso"
OUT = ROOT / "work/qa/viewer"
SHEETS = ROOT / "work/qa/tour"
RUN = 400                        # pages per emulator run
WAIT, PLACE, CHOICE = "16:1", "45:0", "40:1"
CLOSE = b"\xff\x57\x07\xff\x49\x0a\x00"  # else a window the same speaker still has open keeps the text of the last one
# kind of script -> (scene of warp.lua, frames, buttons to press after the state is loaded)
STATES = {"scenario": ("ops:491e00ff00f6ffffff", "3400", ""),  # pause 30 frames, jump back to the start
          "battle": ("ops:2000", "3700", "8 start;80 -;8 up;40 -;8 circle"),  # formation of map 1, then its opening script
          "picture": ("ops:491e00ff00f6ffffff", "3400", "")}


def scripts(kind, iso=ISO):
    """{script name: bytes} of the scenario or battle scripts on a disc."""
    with open(iso, "rb") as f:
        at = next(lba * 2048 for path, lba, *_ in iso9660.listing(f) if path == "/IMAGE.BIN")
        found = ((extract.classify(e[0]), e) for e in arc.entries(f, at))
        return {c[1].split("/")[1]: arc.read(f, e, at) for c, e in found if c and c[0] == kind}


def choice(data, i):
    """A choice list whose answers all go on after it, every label shown."""
    out, r = bytearray(b"\xff"), scr.Reader(data, i.at + 1)
    op = r.u8()
    while 0x16 <= op <= 0x18:
        if op == 0x18:
            scr.condition(r)
        if op != 0x17:
            r.string()
            at, _, end = r.strings[-1]
            out += b"\x16" + data[at:end] + b"JUMP"
        r.jump()
        op = r.u8()
    out.append(op)
    while (at := out.find(b"JUMP")) >= 0:
        out[at:at + 4] = (len(out) - at - 4).to_bytes(4, "little")
    return bytes(out)


class Pieces:
    """Collects [(bytes, window, [(offset, wait, first string, text)])]: each window of a script with its pages."""

    def __init__(self, window):
        self.found, self.window, self.prefix = [], window, b""
        self.begin()

    def begin(self):
        self.raw, self.pages = bytearray(self.prefix + self.window), []
        self.text, self.start = bytearray(), None

    def add(self, code, at, draws):
        self.raw += code
        self.text += code
        if draws and self.start is None:
            self.start = at

    def page(self):
        self.raw.append(0x0A)
        self.pages.append((len(self.raw), WAIT, self.start, bytes(self.text)))
        self.text, self.start = bytearray(), None

    def close(self):
        if self.start is not None:
            self.page()
        if self.pages:
            self.found.append((bytes(self.raw), self.window, self.pages))
        self.begin()

    def open(self, window, prefix):
        self.close()
        self.window, self.prefix = window, prefix
        self.begin()


def scenario(data):
    ins = scr.parse(data)
    targets, p = {t for i in ins for _, t in i.jumps}, Pieces(b"\xff\x56\xff\x0a")
    p.open(p.window, CLOSE)
    for i in ins:
        code, op = data[i.at:i.end], i.op if i.kind == "cmd" else None
        if i.at in targets or i.kind == "end" or i.jumps and op not in (0x16, 0x18):
            p.close()
        # a name needs the command before it (whose form of address)
        if i.kind == "char" or op in (0x34, 0x4B, 0x4C) or op == 0x32 and data[i.at + 2] == 3:
            p.add(code, i.at, i.kind == "char" or op == 0x34)
        elif i.kind == "nl":
            p.page()
        elif op == 0x56:
            p.open(code, CLOSE)
        elif op in (0x16, 0x18):  # the question stays above its answers
            p.add(choice(data, i), i.at, True)
            p.pages.append((-1, CHOICE, p.start, bytes(p.text)))
            p.start = None
            p.raw += CLOSE  # the answers' own scripts would empty the window
            p.close()
        elif op == 0x59 and i.strings:
            p.close()
            p.found.append((code + b"\xff\x49\x5a\x00\xff\x59\x05\xff\x49\x1e\x00", b"", [(len(code) + 4, PLACE, i.at, code)]))
    p.close()
    return p.found


def battle(data):
    ins = batl.parse(data)
    targets, p = {t for i in ins for _, t in i.jumps}, Pieces(bytes.fromhex("ff8408000200ffff0000"))
    for i in ins:
        code, op = data[i.at:i.end], i.op if i.kind == "cmd" else None
        if i.at in targets or i.jumps:
            p.close()
        if i.kind in ("char", "nl") or op in (0x66, 0x75, 0x76) or op == 0x64 and data[i.at + 6] == 3:
            p.add(code, i.at, i.kind == "char" or op == 0x66)
        elif i.kind == "end":
            p.page()
        elif op == 0x84:
            p.open(code, b"")
    p.close()
    return p.found


SHOW, LOAD = {0x51, 0x52, 0x53, 0x55}, {0x51: 0x6F, 0x52: 0x6F, 0x53: 0x70, 0x55: 0x71}


def showing(data, ins, k):
    """The commands that put a picture on the screen: ins[k] and the ones that belong to it, their files loaded first."""
    group = []
    for i in ins[k:k + 14]:
        if i.kind != "cmd" or i.jumps or i.op == 0x54:
            break
        if i.op in SHOW | {0x49}:
            group.append(i)
    names = dict.fromkeys((LOAD[i.op], data[slice(i.strings[0][0], i.strings[0][2])]) for i in group if i.strings)
    loads = b"".join(b"\xff" + bytes([op, 0]) + name for op, name in names)
    return loads + b"\xff\x49\x3c\x00" + b"".join(data[i.at:i.end] for i in group)


def pictures(only=""):
    """[(picture, bytes, waits)]: every picture with text that scripts can show, twelve shots of it over six seconds."""
    with open(ROOT / "gfx/rows.tsv", encoding="utf-8") as f:
        wanted = {Path(r["file"]).stem.lower(): r["group"] for r in csv.DictReader(f, delimiter="\t")
                  if r["file"].split("/")[1] in ("BG", "EFFECT", "OBJ") and r["group"] != "unused" and not r["keep"]}
    # the episode 0 title is one line of three pictures, shown with the first; no script shows TIT04-08
    wanted = {name: group for name, group in wanted.items() if group != "ep0" or name == "tit01"}
    found, like = {}, {}
    for data in scripts("scenario").values():
        ins = scr.parse(data)
        for k, i in enumerate(ins):
            if i.op in SHOW and i.strings:
                name = data[slice(*i.strings[0][1:])].decode("cp932").split(".")[0].lower()
                if name in wanted and name not in found:
                    found[name] = showing(data, ins, k)
                    like.setdefault(wanted[name], (name, found[name]))
    for name in wanted.keys() - found.keys():  # no script shows it: put in the place of another of its group
        old, code = like[wanted[name]]
        assert len(old) == len(name) or wanted[name] in ("end", "scenery"), name
        at = code.index(old.encode())
        while at >= 0:
            length = code[at - 1] + len(name) - len(old)
            code = code[:at - 1] + bytes([length]) + name.encode() + code[at + len(old):]
            at = code.find(old.encode(), at + len(name))
        found[name] = code
    jobs = []
    for name, code in sorted(found.items()):
        if re.search(only, name):
            code += b"\xff\x49\x1e\x00" * 13
            # the first pause waits for the files; a short one ends before a shot of the last can
            pauses = [m for m in re.finditer(rb"\xff\x49(.)\x00", code, re.S) if m[1][0] >= 28][1:]
            # half-way through a long pause: a name card fades out at its end
            jobs.append((name, code, [f"{m.end()}:{m[1][0] - 10 if m[1][0] < 60 else m[1][0] // 2}:0={name}_{n:02d}"
                                      for n, m in enumerate(pauses, 1)]))
    return jobs, {name: ("", "") for name in found}


def plan(kind, only=""):
    """[(script, bytes, waits)] that show every different page of the scripts once, and {shot: (window, text)}."""
    if kind == "picture":
        return pictures(only)
    seen, jobs, shown = set(), [], {}
    for name, data in sorted(scripts(kind).items()):
        if not re.search(only, name):
            continue
        for raw, window, pages in {"scenario": scenario, "battle": battle}[kind](data):
            waits, new = [], False
            for offset, wait, start, text in pages:
                shot = ""
                if start is not None and (window, text) not in seen:
                    seen.add((window, text))
                    shot, new = f"{name}_{start:06x}", True
                    shown[shot] = window, text
                waits.append(f"{offset}:{wait}={shot}")
            if new:
                jobs.append((name, raw, waits))
    return jobs, shown


def runs(jobs):
    """Playlists of about RUN pages. One ends only where a script does, so a changed line replays one run."""
    group, count, last = [], 0, None
    for name, raw, waits in jobs:
        if last and name != last and (count >= RUN or raw[:1] == b"\xff" and raw[1] in LOAD.values()):  # a picture: alone
            yield "".join(group)
            group, count = [], 0
        group.append(f"{raw.hex()}\t{','.join(waits)}\n")
        count, last = count + len(waits), name
    if group:
        yield "".join(group)


def emu(out, *args, iso=ISO):
    """One emulator run; a second try if it fails (it hangs at launch now and then)."""
    out.mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, "-X", "utf8", "tools/run_skill.py", "emu.py", str(iso), "--out", str(out), "--timeout", "1500", *args]
    env = {"EMU_PS2_RENDERER": "dx11", **os.environ}  # twice as fast as the software renderer, the same picture
    for _ in range(2):
        with open(out / "run.txt", "w", encoding="utf-8") as log:
            if not subprocess.run(cmd, cwd=ROOT, env=env, stdout=log, stderr=subprocess.STDOUT).returncode:
                return True
    return False


def state(kind):
    scene, frames, _ = STATES[kind]
    ok = emu(OUT / kind, "--script", "tools/debug/warp.lua", "--var", f"SCENE='{scene}'", "--frames", frames,
             "--state-out", str(OUT / f"{kind}.p2s"))
    return f"{kind}: state ok" if ok else f"{kind}: state FAILED"


def play(kind, out, playlist, start):
    key = hashlib.sha1(playlist.encode() + start).hexdigest()
    done = out / "done.txt"
    if done.exists() and done.read_text() == key:
        return f"{out.name}: unchanged"
    done.unlink(missing_ok=True)
    for old in out.glob("*.png"):
        old.unlink()
    out.mkdir(parents=True, exist_ok=True)
    (out / "playlist.txt").write_text(playlist, encoding="ascii", newline="\n")
    route = ["--route-str", STATES[kind][2]] if STATES[kind][2] else []
    if kind == "battle":  # the opening script is short and battle data follows it; the event scripts end the file
        (opening, _), (events, _), *_ = batl.scripts(scripts(kind)["map_01"])
        route += ["--var", f"SHIFT={events - opening}"]
    ok = emu(out, "--state-in", str(OUT / f"{kind}.p2s"), "--script", "tools/debug/viewer.lua", "--var", f"KIND='{kind}'",
             "--var", f"PLAYLIST=[[{(out / 'playlist.txt').as_posix()}]]", "--frames", "400000", *route)
    log = (out / "log.txt").read_text(encoding="utf-8", errors="replace")
    shots, want = len(re.findall("^SHOT", log, re.M)), len(re.findall(r"=\w", playlist))
    if not ok or "VIEWER done" not in log or shots != want:
        return f"{out.name}: FAILED, {shots} of {want} pages"
    done.write_text(key)
    return f"{out.name}: {shots} pages"


# kind of shot -> (what to cut out of it, columns, rows) on a sheet
DIALOGUE, CHOICES, PLACES, PICTURE = ((0, 284, 640, 480), 2, 7), ((0, 100, 640, 480), 2, 4), ((0, 20, 640, 80), 2, 12), ((0, 0, 640, 480), 3, 3)


def sheet(target, shots, look):
    """A contact sheet. An unchanged one gets the same bytes, so it keeps its verdict (qa_gate.py)."""
    (x, y, right, bottom), columns, rows = look
    w, h = right - x + 4, bottom - y + 4
    page = Image.new("RGB", (w * min(columns, len(shots)), h * -(-len(shots) // columns)), (96, 0, 96))
    for n, shot in enumerate(shots):
        with Image.open(shot) as im:
            page.paste(im.convert("RGB").crop((x, y, right, bottom)), (n % columns * w, n // columns * h))
    target.parent.mkdir(parents=True, exist_ok=True)
    page.save(target)


def changing(shots):
    """Of a picture's shots, those that differ from the one before and are not black; nine at most."""
    small = [Image.open(s).convert("L").resize((64, 48)) for s in shots]
    kept = [0] + [n for n in range(1, len(shots)) if ImageStat.Stat(ImageChops.difference(small[n - 1], small[n])).mean[0] > 0.5]
    lit = [shots[n] for n in kept if small[n].getextrema()[1] > 12]
    if not lit:
        raise SystemExit(f"{shots[0].stem}: nothing was drawn")
    return lit[:9]


def sheets():
    """work/qa/tour/<kind>/<run>_<n>.png of every finished run."""
    made, moments = {}, []
    for kind in STATES:
        for run in sorted(OUT.glob(f"{kind}[0-9]*")):
            if not (run / "done.txt").exists():
                raise SystemExit(f"{run.name} is not finished: tools/tour.py play")
            shots = re.findall(r"(-?\d+):\d+:(\d)=(\w+)", (run / "playlist.txt").read_text())
            groups = {"": ([], DIALOGUE), "choice": ([], CHOICES), "place": ([], PLACES)}
            for offset, press, name in shots:
                groups["choice" if offset == "-1" else "" if press == "1" else "place"][0].append(run / f"{name}.png")
            if kind == "picture":
                moments += changing(groups["place"][0])
                groups = {}
            for label, (found, look) in groups.items():
                size = look[1] * look[2]
                for n in range(0, len(found), size):
                    target = SHEETS / kind / f"{run.name}{label and '_' + label}_{n // size + 1:02d}.png"
                    made[target] = found[n:n + size], look
    for n in range(0, len(moments), 9):
        target = SHEETS / "picture" / f"{moments[n].stem[:-3]}_{moments[n:n + 9][-1].stem[:-3]}_{n // 9:02d}.png"
        made[target] = moments[n:n + 9], PICTURE
    with ProcessPoolExecutor(8) as pool:
        list(pool.map(sheet, made, *zip(*made.values()), chunksize=8))
    for old in set(SHEETS.glob("*/*.png")) - made.keys():
        if old.parent.name in STATES:
            old.unlink()
    print(f"{len(made)} sheets")


def main(what, only=""):
    if what == "sheets":
        return sheets()
    with ThreadPoolExecutor(8) as pool:
        if what == "state":
            work = [pool.submit(state, kind) for kind in STATES]
        elif what == "play":
            work = []
            for kind in STATES:
                jobs, shown = plan(kind, only)
                start, lists = hashlib.sha1((OUT / f"{kind}.p2s").read_bytes()).digest(), list(runs(jobs))
                print(f"{kind}: {len(shown)} pages in {len(jobs)} windows, {len(lists)} runs", flush=True)
                work += [pool.submit(play, kind, OUT / f"{kind}{n:03d}", text, start) for n, text in enumerate(lists)]
                if not only:  # runs of a longer list from before would get sheets too
                    for old in OUT.glob(f"{kind}[0-9]*"):
                        if int(old.name[len(kind):]) >= len(lists):
                            shutil.rmtree(old)
        else:
            raise SystemExit(__doc__)
        lines = [print(w.result(), flush=True) or w.result() for w in work]
    return any("FAILED" in x for x in lines)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
