"""Look at screens of a build quickly: warp once, keep a savestate, then try button sequences from it.

    python -X utf8 tools/debug/explore.py ISO state NAME SCENE[@FRAMES[@AFTER]] ...      -> work/qa/explore/NAME.p2s
    python -X utf8 tools/debug/explore.py ISO try OUT STATE "SEQ" ["SEQ" ...]            -> work/qa/explore/OUT_<n>/

`state` takes pairs (NAME SCENE). SCENE and AFTER are those of warp.lua. SEQ is warp.lua's form: a number waits, a
button is pressed, button*N/GAP is pressed N times; "shot" takes a picture (one is always taken at the end).
A state belongs to the build that made it. Four emulators at a time; a run that hangs at launch is retried once."""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "work/qa/explore"
PRESS, PAUSE = 8, 40


def emu(iso, out, *args):
    cmd = [sys.executable, "-X", "utf8", "tools/run_skill.py", "emu.py", iso, "--out", str(out), "--timeout", "240", *args]
    out.mkdir(parents=True, exist_ok=True)
    for _ in range(2):
        with open(out / "run.txt", "w", encoding="utf-8") as log:
            rc = subprocess.run(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT).returncode
        if rc == 0:
            break
    return rc


def route(seq):
    """warp.lua's sequence form as an emu.py route, and the frames of its shots."""
    steps, frame, shots = [], 0, []
    for word in seq.split():
        if word == "shot":
            shots.append(frame)
            continue
        if word.isdigit():
            parts = [(int(word), "-")]
        elif "*" in word:
            button, _, rest = word.partition("*")
            n, _, gap = rest.partition("/")
            parts = [(PRESS, button), (int(gap or PAUSE), "-")] * int(n)
        else:
            parts = [(PRESS, word), (PAUSE, "-")]
        steps += [f"{n} {b}" for n, b in parts]
        frame += sum(n for n, _ in parts)
    return ";".join(steps), shots


def make_state(iso, name, spec):
    scene, frames, after = (spec.split("@", 2) + ["", ""])[:3]
    args = ["--script", "tools/debug/warp.lua", "--var", f"SCENE='{scene}'", "--frames", frames or "3700",
            "--state-out", str(OUT / f"{name}.p2s")]
    if after:
        args += ["--var", f"AFTER='{after}'"]
    return f"{name}: exit {emu(iso, OUT / name, *args)}"


def attempt(iso, out, state, seq):
    steps, shots = route(seq)
    args = ["--state-in", str(OUT / f"{state}.p2s"), "--route-str", steps]
    if shots:
        args += ["--shots", ",".join(map(str, shots))]
    return f"{out.name}: exit {emu(iso, out, *args)}  {seq}"


def main(iso, what, *rest):
    with ThreadPoolExecutor(4) as pool:
        if what == "state":
            jobs = [pool.submit(make_state, iso, n, s) for n, s in zip(rest[::2], rest[1::2])]
        else:
            out, state, *seqs = rest
            jobs = [pool.submit(attempt, iso, OUT / f"{out}_{i}", state, s) for i, s in enumerate(seqs)]
        lines = [j.result() for j in jobs]
    print("\n".join(lines))
    return any(": exit 0" not in x for x in lines)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
