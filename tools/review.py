"""Independent review of the translation by the review agent (docs/decisions.md D9), several at once.

    python -X utf8 tools/review.py b012 b013+b014 ...     one review per argument -> work/tl/review/<argument>.md
    python -X utf8 tools/review.py story [CHAPTER ...]    story pass of the chapters (work/qa/story/chapters/<CHAPTER>.txt; none
                                                          named: all) without a current verdict -> work/qa/story/reports/, verdicts/

A review whose pairs haven't changed since is skipped. The findings are printed as a count; read the files. A chapter that
was reviewed before gets its last report back, to judge whether its findings are settled."""
import hashlib
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "work/tl/review"
STORY = ROOT / "work/qa/story"
AGENT = "codex"


def run(*args, **more):
    return subprocess.run([sys.executable, "-X", "utf8", *map(str, args)], cwd=ROOT, capture_output=True, **more)


def ask(task, brief, kind, text, out):
    """The agent's report in the file out; an error message if there is none."""
    prompt = "\n\n".join([task + " Everything you need is below; don't look for other files. Give every finding with its id.",
                          *(f"===== {p} =====\n" + (ROOT / p).read_text("utf-8")
                            for p in (brief, "glossary.md", "docs/style-reference.md", "docs/synopsis.md")),
                          f"===== {kind} =====\n" + text])
    r = run("tools/run_skill.py", "review_agent.py", AGENT, "--out", out, input=prompt.encode())
    return f"FAILED {r.stderr.decode('utf-8', 'replace')[-300:]}" if r.returncode else ""


def review(name):
    pairs, out, note = OUT / f"{name}.pairs", OUT / f"{name}.md", OUT / f"{name}.sha1"
    run("tools/batches.py", "pairs", *name.split("+"), "--out", pairs, check=True)
    stamp = hashlib.sha1(pairs.read_bytes()).hexdigest()
    if out.exists() and note.exists() and note.read_text() == stamp:
        return f"{name}: reviewed before"
    if bad := ask("Review this batch.", "docs/reviewer-brief.md", "pairs file", pairs.read_text("utf-8"), out):
        return f"{name}: {bad}"
    note.write_text(stamp)
    text = out.read_text("utf-8")
    return f"{name}: {len(re.findall(r'^[-*\d.]+ .*[0-9a-f]{6}', text, re.M))} findings"


def chapter(name):
    old = sorted((STORY / "reports").glob(f"{name}.*.md"))
    out = STORY / "reports" / f"{name}.{len(old) + 1}.md"
    task = "Review this chapter."
    if old:
        task = ("Second look at a chapter whose review follows; its findings were checked against the Japanese and settled, by the "
                "suggested wording or another. Report a finding again only if it is still a Critical or Important fault, and new ones "
                "only if they are Critical or Important.\n\n===== last review =====\n" + old[-1].read_text("utf-8") + "\n===== end =====\n\n")
        if (why := STORY / f"reports/{name}.settled.txt").exists():     # written by hand: findings turned down, and why
            task += "===== turned down =====\n" + why.read_text("utf-8") + "\n===== end =====\n\n"
    if bad := ask(task, "docs/story-reviewer-brief.md", "chapter file", (STORY / f"chapters/{name}.txt").read_text("utf-8"), out):
        out.unlink(missing_ok=True)
        return f"{name}: {bad}"
    r = run("tools/run_skill.py", "qa_gate.py", "verdict", out, STORY / f"verdicts/{name}.tsv")
    return f"{name}: " + ("FAILED " if r.returncode else "") + r.stdout.decode("utf-8", "replace").strip()


def stale():
    """The chapters without a current verdict, from the script as it is now."""
    run("tools/batches.py", "chapters", check=True)
    run("tools/run_skill.py", "qa_gate.py", "init", STORY / "manifest.tsv", STORY / "chapters", "--glob", "*.txt", check=True)
    (STORY / "reports").mkdir(exist_ok=True)
    listed = run("tools/run_skill.py", "qa_gate.py", "todo", STORY / "manifest.tsv", STORY / "verdicts", "--size", 1).stdout.decode("utf-8")
    return [p.stem for p in sorted((STORY / "chapters").glob("*.txt")) if re.search(rf"\b{p.stem}\b", listed)]


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    names, job = sys.argv[1:], review
    if names[:1] == ["story"]:
        names, job = [n for n in stale() if n in names or not names[1:]], chapter
    failed = False
    with ThreadPoolExecutor(5) as pool:
        for line in pool.map(job, names):
            print(line, flush=True)
            failed |= "FAILED" in line
    sys.exit(failed)
