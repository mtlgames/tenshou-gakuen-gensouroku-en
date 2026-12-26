"""The gate of phase 7: every test, the phase-6 check, the width gate, the polish list, then a build that reads itself
back (only meant files changed), has every changed byte accounted for (tools/audit.py), holds no unexplained Japanese
(tools/leftover.py) and boots. About 4 GB in build/.

usage: python -X utf8 tools/gate.py"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = [["tools/check.py"], ["tools/batches.py", "check"], ["tools/width_gate.py"], ["tools/build.py"],
         ["tools/audit.py"], ["tools/leftover.py"],
["tools/smoke.py", "build/gensouroku_en.iso"]]

if "- [ ]" in (ROOT / "docs/polish.md").read_text(encoding="utf-8"):
    sys.exit("docs/polish.md has open items")
for step in STEPS:
    print(f"== {' '.join(step)}", flush=True)
    if code := subprocess.run([sys.executable, "-X", "utf8", *step], cwd=ROOT).returncode:
        sys.exit(code)
