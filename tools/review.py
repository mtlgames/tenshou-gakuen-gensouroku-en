"""Independent review of translated batches by the review agent (docs/decisions.md D9), several at once.

    python -X utf8 tools/review.py b012 b013+b014 ...     one review per argument -> work/tl/review/<argument>.md

A review whose pairs haven't changed since is skipped. The findings are printed as a count; read the files."""
import hashlib
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "work/tl/review"
AGENT = "codex"


def review(name):
    pairs, out, note = OUT / f"{name}.pairs", OUT / f"{name}.md", OUT / f"{name}.sha1"
    subprocess.run([sys.executable, "-X", "utf8", "tools/batches.py", "pairs", *name.split("+"), "--out", str(pairs)],
                   cwd=ROOT, check=True, capture_output=True)
    prompt = "\n\n".join(["Review this batch. Everything you need is below; don't look for other files. Give every finding with its id.",
                          *(f"===== {p} =====\n" + (ROOT / p).read_text("utf-8")
                            for p in ("docs/reviewer-brief.md", "glossary.md", "docs/style-reference.md", "docs/synopsis.md")),
                          "===== pairs file =====\n" + pairs.read_text("utf-8")])
    stamp = hashlib.sha1(pairs.read_bytes()).hexdigest()
    if out.exists() and note.exists() and note.read_text() == stamp:
        return f"{name}: reviewed before"
    r = subprocess.run([sys.executable, "-X", "utf8", "tools/run_skill.py", "review_agent.py", AGENT, "--out", str(out)],
                       cwd=ROOT, input=prompt.encode(), capture_output=True)
    if r.returncode:
        return f"{name}: FAILED {r.stderr.decode('utf-8', 'replace')[-300:]}"
    note.write_text(stamp)
    text = out.read_text("utf-8")
    return f"{name}: {len(re.findall(r'^[-*\d.]+ .*[0-9a-f]{6}', text, re.M))} findings"


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(5) as pool:
        for line in pool.map(review, sys.argv[1:]):
            print(line, flush=True)
            if "FAILED" in line:
                sys.exitcode = 1
    sys.exit(getattr(sys, "exitcode", 0))
