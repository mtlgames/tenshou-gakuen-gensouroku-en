"""English text in the movies (RES/BATTLE/MOVIE/*.PSS), from the recipes in gfx/movies/*.json ("styles" are per file).

    python -X utf8 tools/movies.py still NAME FRAME...   work/gfx/movies/NAME.png: those frames, Japanese | English
    python -X utf8 tools/movies.py make [NAME...]        work/gfx/movies/NAME.PSS (only when the recipe changed)
    python -X utf8 tools/movies.py check                 every movie has a recipe or a reason to keep it; self-test

NAME is the path without .PSS, such as SUMMON/024. A recipe is {"keep": reason}, {"same": NAME} (the same file on the disc) or
    "still"  a frame before the fade to white at the end of a skill movie: the text joins that fade
    "erase"  [{"box": [x, y, w, h], "from": F, "to": F, "at": F (the frame that shows the letters), "ink": [[r, g, b], ...],
             "near": 60, "grow": 3}]: fills in the pixels of those colours; without "ink" the whole box.
             "at": "each" looks for the colours in every frame anew (letters that move; mind what else has those colours).
             "ground": F takes them from that frame instead (a ground that stands still); "fill": [r, g, b] paints them
    "text"   [{"from": F, "full": F, "to": F, "gone": F, and the text options of tools/gfx.py}]: fades in and out
Frames count from 0. Colours and boxes are those of the 640x448 picture (shown at 4:3)."""
import hashlib
import json
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor
from functools import lru_cache
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

import gfx
import pss

ROOT = Path(__file__).resolve().parents[1]
RECIPES, OUT = ROOT / "gfx/movies", ROOT / "work/gfx/movies"
W, H = pss.W, pss.H
SIZE = W * H * 3 // 2


def decode(name, out, only=None):
    """name's pictures as a file of yuv420p frames (only: the first and last wanted)."""
    pick = ["-vf", f"select=between(n\\,{only[0]}\\,{only[1]})"] if only else []
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "mpeg", "-i", str(pss.MOVIES / f"{name}.PSS"), *pick,
                    "-f", "rawvideo", "-pix_fmt", "yuv420p", "-fps_mode", "passthrough", str(out)], check=True)


def rgb(frame):
    return cv2.cvtColor(np.asarray(frame).reshape(H * 3 // 2, W), cv2.COLOR_YUV2RGB_I420)


@lru_cache(None)
def letters(text):
    return np.asarray(gfx.lettering(json.loads(text)), np.float32)


def mask(shown, step):
    x, y, w, h = step["box"]
    if step.get("at") == "each":
        return None
    return gfx.ink_mask(shown[step.get("at", step["from"])][y:y + h, x:x + w], {"grow": 3, **step})


def ramp(n, a, b):
    return float(n >= b) if a == b else min(1, max(0, (n - a + 1) / (b - a + 1)))


def edit(frame, n, recipe, masks, shown):
    """The new yuv420p frame number n, or None where the recipe changes nothing."""
    old = rgb(frame)
    new, last, white = old.copy(), 1 << 30, 0
    if (still := recipe.get("still")) is not None and n > still:
        dark, was = (np.percentile(f.max(2), 1) for f in (old, shown[still]))
        white = max(0, (dark - was) / (255 - was))
    for step, m in zip(recipe.get("erase", []), masks):
        if step["from"] <= n <= step.get("to", last):
            x, y, w, h = step["box"]
            if step.get("at") == "each":
                m = gfx.ink_mask(old[y:y + h, x:x + w], {"grow": 3, **step})
            if "ground" in step:
                new[y:y + h, x:x + w][m > 0] = shown[step["ground"]][y:y + h, x:x + w][m > 0]
            elif "fill" in step:
                new[y:y + h, x:x + w][m > 0] = [round(c + (255 - c) * white) for c in step["fill"]]
            else:
                b = 8                                       # the filling looks at the pixels round the box too
                x0, y0, x1, y1 = max(0, x - b), max(0, y - b), min(W, x + w + b), min(H, y + h + b)
                whole = np.zeros((H, W), np.uint8)
                whole[y:y + h, x:x + w] = m
                new[y0:y1, x0:x1] = cv2.inpaint(new[y0:y1, x0:x1], whole[y0:y1, x0:x1], 4, cv2.INPAINT_TELEA)
    for t in recipe.get("text", []):
        gone = t.get("gone", t.get("to", last))
        a = ramp(n, t["from"], t.get("full", t["from"])) * (1 - ramp(n, t.get("to", gone) + 1, gone) if n > t.get("to", gone) else 1)
        if n < t["from"] or n > gone or a <= 0:
            continue
        x, y, w, h = t["box"]
        ink = letters(json.dumps({k: v for k, v in t.items() if k not in ("from", "full", "to", "gone")}))
        area = new[y:y + h, x:x + w].astype(np.float32)
        color = ink[:, :, :3] + (255 - ink[:, :, :3]) * white
        cover = ink[:, :, 3:] / 255 * a
        new[y:y + h, x:x + w] = np.clip(area + (color - area) * cover + .5, 0, 255).astype(np.uint8)
    if (new == old).all():
        return None
    changed = cv2.dilate((new != old).any(2).astype(np.uint8), np.ones((3, 3), np.uint8))
    out, made = np.array(frame).reshape(H * 3 // 2, W), cv2.cvtColor(new, cv2.COLOR_RGB2YUV_I420)
    out[:H][changed > 0] = made[:H][changed > 0]
    small = changed.reshape(H // 2, 2, W // 2, 2).max((1, 3)).reshape(-1)
    for k in range(2):
        plane, fresh = (p[H + k * H // 4:H + (k + 1) * H // 4].reshape(-1) for p in (out, made))
        plane[small > 0] = fresh[small > 0]
    return out.reshape(-1)


def recipes():
    out = {}
    for path in sorted(RECIPES.glob("*.json")):
        found = json.loads(path.read_text("utf-8"))
        styles = found.pop("styles", {})
        for r in found.values():
            r["text"] = [{**gfx.DEFAULT, **(styles[t["style"]] if "style" in t else {}), **{k: v for k, v in t.items() if k != "style"}}
                         for t in r.get("text", [])]
        out |= found
    return out


def frames_of(recipe):
    """The frames whose picture the recipe reads besides the one it changes."""
    want = {recipe["still"]} if "still" in recipe else set()
    for s in recipe.get("erase", []):
        want |= ({s.get("at", s["from"])} - {"each"}) | ({s["ground"]} if "ground" in s else set())
    return want


def ready(name, recipe):
    """({frame: picture}, masks) for edit."""
    shown = {}
    with tempfile.TemporaryDirectory() as tmp:
        for f in frames_of(recipe):
            decode(name, Path(tmp) / "f", (f, f))
            shown[f] = rgb(np.fromfile(Path(tmp) / "f", np.uint8))
    return shown, [mask(shown, s) for s in recipe.get("erase", [])]


def still(name, numbers):
    recipe = recipes().get(name, {})
    shown, masks = ready(name, recipe)
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for n in numbers:
            decode(name, Path(tmp) / "f", (n, n))
            f = np.fromfile(Path(tmp) / "f", np.uint8)
            new = edit(f, n, recipe, masks, shown)
            rows.append(np.hstack([rgb(f), rgb(f if new is None else new)]))
    path = OUT / f"{name}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.vstack(rows)).save(path)
    print(path, "frames", *numbers)


def part(job):
    path, lo, hi, recipe, masks, shown = job
    raw = np.memmap(path, np.uint8, "r+").reshape(-1, SIZE)
    changed = set()
    for n in range(lo, hi):
        if (new := edit(raw[n], n, recipe, masks, shown)) is not None:
            raw[n] = new
            changed.add(n)
    raw.flush()
    return changed


def stamp(name, recipe):
    code = Path(__file__).read_bytes() + Path(gfx.__file__).read_bytes() + Path(pss.__file__).read_bytes()
    return hashlib.sha1(json.dumps([name, recipe], sort_keys=True).encode() + code).hexdigest()


def make(names):
    all_ = recipes()
    with ProcessPoolExecutor(6) as pool:
        for name in names or all_:
            recipe = all_[name]
            out, note = OUT / f"{name}.PSS", OUT / f"{name}.sha1"
            if "keep" in recipe or "same" in recipe or out.exists() and note.exists() and note.read_text() == stamp(name, recipe):
                continue
            out.parent.mkdir(parents=True, exist_ok=True)
            data = (pss.MOVIES / f"{name}.PSS").read_bytes()
            shown, masks = ready(name, recipe)
            with tempfile.TemporaryDirectory() as tmp:
                raw = Path(tmp) / "raw"
                decode(name, raw)
                count = raw.stat().st_size // SIZE
                step = max(20, count // 24)
                jobs = [(str(raw), a, min(a + step, count), recipe, masks, shown) for a in range(0, count, step)]
                changed = set().union(*pool.map(part, jobs))
                out.write_bytes(pss.replace(data, pss.encode(data, raw, changed)))
            note.write_text(stamp(name, recipe))
            print(f"{name}: {len(changed)} of {count} frames changed")


def movies():
    return sorted(p.relative_to(pss.MOVIES).with_suffix("").as_posix() for p in pss.MOVIES.rglob("*.PSS"))


def made():
    """{IMAGE.BIN entry name: bytes} of every movie with new pictures, for the build; makes those that aren't up to date."""
    make([])
    all_, out, entries = recipes(), {}, gfx.entries()
    for name, r in all_.items():
        source = r.get("same", name)
        if "keep" not in all_[source]:
            out[entries[f"RES/BATTLE/MOVIE/{name}.PSS"][0]] = (OUT / f"{source}.PSS").read_bytes()
    return out


def check():
    all_, bad = recipes(), []
    bad += [f"{n}: no recipe" for n in movies() if n not in all_]
    for name, r in all_.items():
        if "same" in r and (pss.MOVIES / f"{name}.PSS").read_bytes() != (pss.MOVIES / f"{r['same']}.PSS").read_bytes():
            bad.append(f"{name}: not the same file as {r['same']}")
        for t in r["text"]:
            gfx.lettering(t)                                # raises when the text doesn't fit
    grey = np.full(SIZE, 128, np.uint8)
    step = {"box": [10, 10, 40, 20], "from": 3, "fill": [255, 0, 0]}
    rec, m = {"erase": [step]}, [np.ones((20, 40), np.uint8)]
    r, g, b = rgb(edit(grey, 3, rec, m, {}))[15, 15]
    assert edit(grey, 2, rec, m, {}) is None and r > 245 and g < 10 and b < 10
    print("\n".join(bad) or f"movies: OK, {len(all_)} recipes")
    return not bad


if __name__ == "__main__":
    what, args = sys.argv[1], sys.argv[2:]
    if what == "still":
        still(args[0], [int(a) for a in args[1:]])
    elif what == "make":
        make(args)
    else:
        sys.exit(not check())
