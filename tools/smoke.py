"""Boot smoke test: python -X utf8 tools/smoke.py [ISO]   (default: the original disc). Exit 0 = the title screen drew.

pcsx2-headless qa-1 now and then hangs at launch: log.txt stays empty and no frame runs (docs/skill-gotchas.md).
Only that case is retried, once; a game that boots and then fails or freezes is never retried."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "work/qa/smoke"
PROBE = "tools/lua/alive.lua"


def main(iso):
    cmd = [sys.executable, "-X", "utf8", "tools/run_skill.py", "emu.py", iso, "--out", str(OUT),
           "--route", "tools/routes/boot.txt", "--script", PROBE, "--smoke", "--timeout", "120"]
    for last in (False, True):
        rc = subprocess.run(cmd, cwd=ROOT).returncode
        log = OUT / "log.txt"
        never_ran = rc == 124 and not (log.exists() and log.read_text(encoding="utf-8", errors="replace").strip())
        if last or not never_ran:
            return rc
        print("smoke: the emulator hung at launch, before frame 1; retrying once", flush=True)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else "rom/Tenshou Gakuen Gensouroku (Japan) (v2.01).iso"))
