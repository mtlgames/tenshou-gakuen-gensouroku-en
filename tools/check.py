"""The one-command check (the pre-commit hook runs it): every test file in tests/, four at a time.
Only what failed is printed in full."""
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PY = [sys.executable, "-X", "utf8"]


def run(step):
    r = subprocess.run(PY + step, cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
    lines = (r.stdout + r.stderr).strip().splitlines() or ["(no output)"]
    print(f"{step[-1]}: " + ("\n".join(lines) + f"\nexit {r.returncode}" if r.returncode else lines[-1]), flush=True)
    return r.returncode


tests = sorted((ROOT / "tests").glob("test_*.py"))
assert tests, "no tests found"
# tests that run beside the rest of their file
SLOW = {"test_extract.py": ("no_other_file", "longer_text and even", "longer_text and odd")}


def parts(name):
    slow = SLOW.get(name)
    return [["-k", k] for k in (*slow, " and ".join(f"not ({k})" for k in slow))] if slow else [[]]


steps = [["-m", "pytest", "-q", *only, f.relative_to(ROOT).as_posix()] for f in tests for only in parts(f.name)]
steps.sort(key=lambda s: "-k" not in s)  # the long ones first
with ThreadPoolExecutor(4) as pool:
    sys.exit(int(any(list(pool.map(run, steps)))))
