"""The redrawn movies for the reviewers: frames of each new PSS where its recipe rubs out or draws something.

    python -X utf8 tools/moviesheets.py     work/qa/tour/movie/<name>_<n>.png, the original's in work/qa/tour_jp/movie/

(Not in movies.py: a change there makes every movie anew.)"""
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
from PIL import Image

import movies
import pss
import tour


def moments(recipe):
    """Frames in the middle of each fade, once a text is up, before it goes; three of every rubbed out stretch."""
    end = recipe.get("still", 1 << 30)
    want = [end - 1] if "still" in recipe else []
    for t in recipe["text"]:
        full = t.get("full", t["from"])
        want += [(t["from"] + full) // 2, full + 1, t.get("to") or full + 1]
    for s in recipe.get("erase", []):
        last = s.get("to") or min(end - 1, s["from"] + 20)
        want += [s["from"] + 1, (s["from"] + last) // 2, last - 1]
    kept = []
    for n in sorted(set(want)):
        if not kept or n - kept[-1] > 2:
            kept.append(n)
    return kept


def frames(path, numbers, out):
    """Shots of those frames, by number; the movie is read once."""
    shots, last = [], max(numbers)
    with subprocess.Popen(["ffmpeg", "-v", "error", "-f", "mpeg", "-i", str(path), "-frames:v", str(last + 1), "-f", "rawvideo",
                           "-pix_fmt", "yuv420p", "-fps_mode", "passthrough", "-"], stdout=subprocess.PIPE) as movie:
        for n in range(last + 1):
            frame = movie.stdout.read(movies.SIZE)
            if len(frame) < movies.SIZE:
                break
            if n in numbers:
                shots.append(out / f"{n:05d}.png")
                Image.fromarray(movies.rgb(np.frombuffer(frame, np.uint8))).resize((640, 480)).save(shots[-1])
    return shots


def sheets(job):
    (name, recipe), numbers = job, moments(job[1])
    for path, target in ((movies.OUT / f"{name}.PSS", tour.SHEETS), (pss.MOVIES / f"{name}.PSS", tour.SHEETS.parent / "tour_jp")):
        with tempfile.TemporaryDirectory() as tmp:
            shots = frames(path, numbers, Path(tmp))
            for n in range(0, len(shots), 9):
                tour.sheet(target / "movie" / f"{name.replace('/', '_').lower()}_{n // 9 + 1:02d}.png", shots[n:n + 9], tour.PICTURE)
    return f"{name}: {len(shots)} of {len(numbers)} frames"


if __name__ == "__main__":
    movies.make([])
    for kind in ("tour", "tour_jp"):
        for old in (tour.SHEETS.parent / kind / "movie").glob("*.png"):
            old.unlink()
    with ThreadPoolExecutor(4) as pool:
        for line in pool.map(sheets, [(n, r) for n, r in movies.recipes().items() if "keep" not in r and "same" not in r]):
            print(line, flush=True)
