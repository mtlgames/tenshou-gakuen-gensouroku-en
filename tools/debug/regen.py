"""The debug-tool check: every scene in scenes.tsv from a cold boot, and every stress save loads.

    python -X utf8 tools/debug/regen.py [ISO] [--jobs N]     (default: the original disc; states in work/states)

The base save is written by the game itself (chapter-end save screen) on first use, then edited by save.py.
"""
import argparse
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ORIGINAL = "rom/Tenshou Gakuen Gensouroku (Japan) (v2.01).iso"
WARP = "tools/debug/warp.lua"
SAVES = ROOT / "work/saves"
# title, memory-card slot, 続きから, slot 1, confirm
LOAD = ("900 -;8 start;150 -;8 start;150 -;8 circle;500 -;8 down;60 -;8 circle;300 -;8 circle;150 -;8 up;40 -;"
        "8 circle;900 -")
FORMAT = ("900 -;8 start;150 -;8 start;150 -;8 circle;100 -;8 up;40 -;8 circle;400 -;8 circle;300 -;8 circle;400 -;"
          "8 circle;300 -")
# from the chapter-end menu: 記録, slot 1, はい
SAVE = ("{{'-',600},{'circle',8},{'-',300},{'circle',8},{'-',300},{'up',8},{'-',40},{'circle',8},{'-',600}}")
MONEY_AT_9999999 = "0x1db160=0x7f"


def skill(script, *args):
    subprocess.run([sys.executable, "-X", "utf8", "tools/run_skill.py", script, *args], cwd=ROOT, check=True)


def base_save(iso):
    base = SAVES / "base.ps2"
    if base.exists():
        return base
    out = ROOT / "work/qa/base_save"
    skill("emu.py", iso, "--out", str(out / "format"), "--route-str", FORMAT, "--frames", "3000", "--timeout", "900")
    skill("emu.py", iso, "--out", str(out / "save"), "--sav", str(out / "format/memcard1.ps2"), "--script", WARP,
          "--var", "CARD=1", "--var", "SCENE='ops:260200'", "--var", "AFTER=" + SAVE, "--frames", "6000",
          "--timeout", "900")
    SAVES.mkdir(parents=True, exist_ok=True)
    shutil.copy(out / "save/memcard1.ps2", base)
    return base


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("iso", nargs="?", default=ORIGINAL)
    ap.add_argument("--jobs", default="4")
    ap.add_argument("--resume", action="store_true", help="skip scenes already proven with this ISO and warp.lua")
    a = ap.parse_args()
    base = base_save(a.iso)
    # widest names and most money; save.py refuses a base whose slot or checksum it doesn't recognise
    subprocess.run([sys.executable, "-X", "utf8", "tools/debug/save.py", str(base), str(SAVES / "stress_max.ps2"),
                    "--money", "9999999", "--family", "鬱鬱鬱", "--given", "鬱鬱鬱", "--nick", "鬱鬱鬱鬱鬱"],
                   cwd=ROOT, check=True)
    skill("scene_states.py", "regen", "tools/debug/scenes.tsv", "--rom", a.iso, "--warp", WARP, "--out",
          "work/states", "--jobs", a.jobs, "--sav-cases", "work/saves/stress_*.ps2", "--sav-route", LOAD,
          "--sav-flag", MONEY_AT_9999999, *(["--resume"] if a.resume else []))


if __name__ == "__main__":
    try:
        main()
    except subprocess.CalledProcessError as e:
        sys.exit(e.returncode)
