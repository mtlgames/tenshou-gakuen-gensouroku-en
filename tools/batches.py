"""Translation batches (docs/translator-brief.md): split untranslated text, check translator output, merge it back.

    python -X utf8 tools/batches.py split [--size 5000] [--only GLOB]   work/tl/bNNN.tsv and build/terms_bNNN.txt
    python -X utf8 tools/batches.py check [bNNN ...]      a batch's output; with no batch: phase 6's check (lint, story
                                                          pass, graphics list)
    python -X utf8 tools/batches.py merge bNNN ... [--overwrite]   check, then write the English into script/
    python -X utf8 tools/batches.py fix FILE [--dry] [--since PAIRS]   id<TAB>English rows from any batches: check, then
                                                          overwrite (--dry: check only); --since: skip rows whose English
                                                          changed after that pairs file (default: the work/review/ one
                                                          FILE is named after; `--since none` turns it off)
    python -X utf8 tools/batches.py auto                  English for the lines that hold no Japanese ("……！")
    python -X utf8 tools/batches.py lint                  whole script: check, and every line has English
    python -X utf8 tools/batches.py pairs bNNN ... --out FILE   reviewer pairs file, +-2 context lines
    python -X utf8 tools/batches.py chapters              one story-pass file per chapter of docs/synopsis.md
    python -X utf8 tools/batches.py fit "text" [--id ID]  how the text is laid out in the box, and every check with --id
    python -X utf8 tools/batches.py find TEXT             entries whose Japanese or English holds TEXT
    python -X utf8 tools/batches.py terms                 names in 2+ batches missing from glossary.md

From the skill's assets/batches.py. script/ holds most lines many times: a batch lists each (box, speaker, Japanese) once,
under the id of its first place, `file:offset`; merge writes the English to every place, laid out by tools/tlform.py.
Batch TSV: id, speaker, form, limit, Japanese (tlform's form). Output: work/tl/bNNN.out.tsv, id<TAB>English."""
import fnmatch
import hashlib
import json
import re
import subprocess
import sys
import tempfile
from collections import Counter
from pathlib import Path

import boxes_px
import tlform
import width_gate

ROOT = Path(__file__).resolve().parents[1]
TL = ROOT / "work/tl"
SCRIPT = ROOT / "script"
GLOSSARY = ROOT / "glossary.md"
MAX_ENTRIES = 220
JAPANESE = re.compile(r"[぀-ヿ一-鿿]")
TOKEN = re.compile(r"\[[^\]\n]*\]|\{[^}\n]*\}")
FREE = {"[n]", "[w]", "{FAMILY}", "{GIVEN}", "{NICK}", "{p:", "[r:"}  # may be placed freely; one ending in ":" frees every argument
SYMBOLS = set("♪★☆○×△□→←↑↓％１")  # ％: a plain % would start a conversion; １: the game writes the rank over it
HONORIFICS = {"さん": "-san", "君": "-kun", "くん": "-kun", "ちゃん": "-chan", "様": "-sama", "さま": "-sama",
              "先輩": "-senpai", "先生": "-sensei", "どの": "-dono", "殿": "-dono"}

# ---- this game's script ----


def story_key(stem):
    """Files in the order of the story: scenes, side stories, battles, the rest."""
    folder, _, name = stem.rpartition("/")
    m = re.match(r"S(\d\d)_(OP|TITLE)?", name)
    if folder == "scenario" and m:
        return (0, int(m[1]), {"OP": 0, "TITLE": 1}.get(m[2], 2), name)
    return ({"scenario": 1, "battle": 2, "omake": 3}.get(folder, 4), 0, 0, name)


def load():
    """[(stem, path, doc)] in story order."""
    found = [(p.relative_to(SCRIPT).with_suffix("").as_posix(), p) for p in SCRIPT.rglob("*.json")]
    return [(stem, p, json.loads(p.read_text(encoding="utf-8"))) for stem, p in sorted(found, key=lambda f: story_key(f[0]))]


def unique(files):
    """{key: entry}, key = (box, speaker, Japanese). An entry: id, speaker, box, jp and en in tlform's form, stem, places
    [(stem, script entry)]."""
    out = {}
    for stem, _, doc in files:
        for e in doc["entries"]:
            box = boxes_px.box(stem, e)
            if box is None:
                continue
            u = out.setdefault((box.group, e.get("speaker", ""), e["jp"]), {
                "id": f"{stem.removeprefix('scenario/')}:{e['id']}", "speaker": e.get("speaker", ""), "box": box,
                "jp": tlform.readable(e["jp"], e["jp"]), "stem": stem, "places": []})
            u["places"].append((stem, e))
    for u in out.values():
        done = next((e for _, e in u["places"] if e["en"]), None)
        u["en"] = tlform.readable(done["en"], done["jp"]) if done else ""
    return out


def index():
    return {u["id"]: u for u in unique(load()).values()}


def needs_english(u):
    return not u["en"] and bool(TOKEN.sub("", u["jp"]).strip(" 　"))


def limit_label(u):
    box = u["box"]
    if box.group == "dialogue" or box.group == "battle message":
        return f"~{sum(boxes_px.pages(u['places'][0][1], box)) * (50 if box.group == 'dialogue' else 34)}"
    return f"{min(box.chars, box.units * (box.lines or 1) // 12)}"


def width_problems(u, en):
    """What the width gate says of every place the line is used."""
    seen, out = set(), []
    for stem, e in u["places"]:
        if (e.get("joined"), e["jp"]) not in seen:
            seen.add((e.get("joined"), e["jp"]))
            new = {**e, "en": tlform.layout(en, stem, e)}
            out += [p.split(": ", 1)[1] for p in width_gate.problems(stem, new)]
    return list(dict.fromkeys(out))


def story(synopsis):
    """[(chapter, [entries])]: each `## heading` of the synopsis with a `scripts: GLOB ..` line (globs of the names under
    script/); a line used in several scenes of a chapter is listed once."""
    files, every = load(), unique(load())
    out, heading = [], None
    for line in synopsis.read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            heading = line[3:].strip()
        elif heading and line.lower().startswith("scripts:"):
            found = {}
            for g in line.split(":", 1)[1].split():
                for stem, _, doc in files:
                    if fnmatch.fnmatchcase(stem, g):
                        for e in doc["entries"]:
                            if box := boxes_px.box(stem, e):
                                u = every[box.group, e.get("speaker", ""), e["jp"]]
                                found.setdefault(u["id"], u)
            out.append((heading, list(found.values())))
    return out


def encodable(char):
    return " " <= char <= "~" or char in SYMBOLS

# ---- shared ----


def kind(char):
    if "぀" <= char <= "ゟ":
        return "hiragana"
    if "゠" <= char <= "ヿ":
        return "katakana"
    if "一" <= char <= "鿿" or char == "々":
        return "kanji"
    return "other"


def has_term(jp, term):
    """term occurs as a whole kana or kanji run: ミン isn't in タイミング, くも isn't in ぼくも."""
    for m in re.finditer(re.escape(term), jp) if term in jp else ():
        a, b = m.start(), m.end()
        if (a == 0 or kind(jp[a - 1]) != kind(term[0])) and (b == len(jp) or kind(jp[b]) != kind(term[-1])):
            return True
    return False


def glossary():
    """[(JP forms, EN forms, avoid forms)] from glossary.md's | JP | EN | max | notes | Avoid | tables. An EN cell that
    ends in "*" is for the translators' list only: not enforced."""
    rows = []
    for line in GLOSSARY.read_text(encoding="utf-8").splitlines() if GLOSSARY.exists() else []:
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if line.startswith("|") and len(cells) >= 2 and cells[0] not in ("JP", "") and not set(cells[0]) <= set("-: "):
            avoid = [x.strip() for x in re.split(r"[/,]", cells[4]) if x.strip()] if len(cells) > 4 else []
            rows.append(([x.strip() for x in cells[0].split("/")], [x.strip() for x in cells[1].split("/")], avoid))
    return rows


def free(token):
    return token in FREE or any(f.endswith(":") and token.startswith(f) for f in FREE)


def bare(text):
    """Without line breaks, pauses and markers that draw nothing; the hero's names stay."""
    return " ".join(TOKEN.sub(lambda m: " " if m[0] in ("[n]", "[w]") else m[0] if m[0][1].isupper() else "", text).split())


def problems(u, en, terms):
    """Every rule, on one line of English."""
    jp = u["jp"]
    if not en.strip():
        return ["empty English"] if TOKEN.sub("", jp).strip(" 　") else []
    out = []
    text = TOKEN.sub("", en)
    if JAPANESE.search(text):
        out.append("Japanese left in the English")
    if bad := sorted({c for c in text if not encodable(c) and not JAPANESE.match(c)}):
        out.append(f"characters the font lacks {bad}")
    if "\\" in en or "\t" in en or "{" in text or "}" in text:
        out.append("escape sequence, tab or stray brace")
    if re.search(r" {2,}", en.strip()):
        out.append("run of spaces")
    want, have = (Counter(t for t in TOKEN.findall(x) if not free(t)) for x in (jp, en))
    if want != have:
        out.append(f"markers differ: JP {dict(want)} EN {dict(have)}")
    if stray := {t for t in TOKEN.findall(en) if t in ("{FAMILY}", "{GIVEN}", "{NICK}")} - set(TOKEN.findall(jp)):
        out.append(f"names not in the JP: {sorted(stray)}")
    if re.search(r"%\.?\d*[ds](st|nd|rd|th)\b", en):
        out.append("ordinal suffix after a number the game fills in")
    jp_text, en_text = TOKEN.sub("", jp), bare(en).lower()
    jp_text = re.sub(r"【(・[^】]*|[^】]*・)】|￥￥.*|※.*（吉岡）", "", jp_text)    # the writers' placeholders for the hero's name, and notes
    for jps, ens, avoid in terms:
        hit = any(has_term(jp_text, j) for j in jps)
        if hit and not ens[0].endswith("*") and not any(e.lower() in en_text for e in ens):
            out.append(f"glossary: {jps[0]} -> {' / '.join(ens)}")
        if hit:
            out += [f"glossary Avoid: {a}" for a in avoid if re.search(rf"\b{re.escape(a)}\b", bare(en))]
    names = {j for jps, _, _ in terms for j in jps} | {"{FAMILY}", "{GIVEN}", "{NICK}"}
    for jp_form, en_form in HONORIFICS.items():
        for m in re.finditer(re.escape(jp_form) + "(?!か[しすせ])", jp):    # さんかする: to take part
            before = jp[:m.start()]
            if any(before.endswith(n) for n in names) and not any(n.endswith(jp_form) and jp[:m.end()].endswith(n) for n in names):
                if en_form not in en.lower():
                    out.append(f"honorific {jp_form} needs {en_form}")
                break
    return out + width_problems(u, en)


def read_tsv(path):
    return [line.split("\t") for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def existing():
    return sorted(TL.glob("b[0-9][0-9][0-9].tsv"))


def split(size, only="*"):
    """Numbers on from the last batch and leaves out ids already batched. A chapter starts a new batch."""
    TL.mkdir(parents=True, exist_ok=True)
    (ROOT / "build").mkdir(exist_ok=True)
    taken = {r[0] for p in existing() for r in read_tsv(p)}
    n = max((int(p.stem[1:]) for p in existing()), default=0)
    batches, chars, chapter = [], 0, None
    for u in index().values():
        if not needs_english(u) or u["id"] in taken or not fnmatch.fnmatchcase(u["stem"], only):
            continue
        c = len(TOKEN.sub("", u["jp"]))
        if not batches or story_key(u["stem"])[:2] != chapter or chars + c > size or len(batches[-1]) >= MAX_ENTRIES:
            batches.append([])
            chars, chapter = 0, story_key(u["stem"])[:2]
        batches[-1].append(u)
        chars += c
    terms = glossary()
    for batch in batches:
        n += 1
        rows = [f"{u['id']}\t{u['speaker']}\t{u['box'].group}\t{limit_label(u)}\t{u['jp']}" for u in batch]
        (TL / f"b{n:03d}.tsv").write_text("\n".join(rows) + "\n", encoding="utf-8", newline="\n")
        write_terms(f"b{n:03d}", batch, terms)
        print(f"b{n:03d}: {len(batch)} lines, {sum(len(TOKEN.sub('', u['jp'])) for u in batch)} characters, "
              f"{batch[0]['id']} .. {batch[-1]['id']}")
    return 0


def write_terms(name, batch, terms):
    jps = "\n".join(TOKEN.sub("", u["jp"]) + "\n" + u["speaker"] for u in batch)
    used = [(j, " / ".join(ens).rstrip("*")) for jpl, ens, _ in terms for j in jpl if j in jps]
    (ROOT / f"build/terms_{name}.txt").write_text("".join(f"{j}\t{e}\n" for j, e in used), encoding="utf-8", newline="\n")


def read_out(batch):
    """[(id, English)] from bNNN.out.tsv, else bNNN.out.json ({"id": "English"}); [] when neither exists."""
    tsv, js = TL / f"{batch}.out.tsv", TL / f"{batch}.out.json"
    if tsv.exists():
        return [(r[0], "\t".join(r[1:])) for r in read_tsv(tsv)]
    return list(json.loads(js.read_text(encoding="utf-8")).items()) if js.exists() else []


def check_batch(batch, entries, terms):
    want, rows, bad = [r[0] for r in read_tsv(TL / f"{batch}.tsv")], read_out(batch), []
    got = [r[0] for r in rows]
    if got != want:
        dup = sorted(i for i, c in Counter(got).items() if c > 1)
        bad.append(f"ids differ: missing {sorted(set(want) - set(got))[:8]} extra {sorted(set(got) - set(want))[:8]} "
                   f"duplicate {dup[:8]} (order must match too)")
    for eid, en in rows:
        if eid in entries:
            bad += [f"{eid}: {p}: {en!r}" for p in problems(entries[eid], en, terms)]
    return bad, dict(rows)


def merge(new, overwrite):
    """Writes English to every place of each line; refuses to replace different English unless told to."""
    files = load()
    changed, touched = 0, set()
    for u in unique(files).values():
        if u["id"] not in new:
            continue
        for stem, e in u["places"]:
            en = tlform.layout(new[u["id"]], stem, e)
            if e["en"] and e["en"] != en and not overwrite:
                sys.exit(f"{u['id']} would lose {e['en']!r}: pass --overwrite if that is meant")
            if e["en"] != en:
                e["en"] = en
                changed += 1
                touched.add(stem)
    for stem, path, doc in files:
        if stem in touched:
            path.write_text(json.dumps(doc, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(f"merged: {changed} places in {len(touched)} files")


def lint(entries, terms):
    """All English in script/, and every line that still has none."""
    bad = [f"{i}: {p}: {u['en']!r}" for i, u in entries.items() if u["en"] for p in problems(u, u["en"], terms)]
    bad += [f"{i}: no English" for i, u in entries.items() if needs_english(u)]
    for u in entries.values():
        if len({bool(e["en"]) for _, e in u["places"]}) > 1:
            bad.append(f"{u['id']}: some places have no English")
        # the chapter review reads one copy, so the others must say the same
        said = {}
        for stem, e in u["places"]:
            if e["en"]:
                said.setdefault(tlform.readable(e["en"], e["jp"]), f"{stem.removeprefix('scenario/')}:{e['id']}")
        if len(said) > 1:
            bad.append(f"{u['id']}: copies differ: " + "; ".join(f"{i} {en!r}" for en, i in said.items()))
    print(f"{len(entries)} lines, {len(bad)} problems")
    print("\n".join(bad[:200]))
    return 1 if bad else 0


def unreviewed(manifest, synopsis=ROOT / "docs/synopsis.md"):
    """The chapters whose text in script/ now isn't the text in the story manifest; lines in no chapter count too."""
    with tempfile.TemporaryDirectory() as tmp:
        lost = chapters(synopsis, Path(tmp))
        now = {p.stem: hashlib.sha1(p.read_bytes()).hexdigest() for p in Path(tmp).glob("*.txt")}
    seen = {r[0]: r[2] for r in read_tsv(manifest)} if manifest.exists() else {}
    return ["lines in no chapter"] * bool(lost) + sorted(c for c in now.keys() | seen.keys() if now.get(c) != seen.get(c))


def phase_check(entries, terms):
    """Phase 6 is done: lint, an ok/fixed story verdict on every chapter as the script is now, every graphics row redrawn."""
    failed = lint(entries, terms)
    manifest = ROOT / "work/qa/story/manifest.tsv"
    if changed := unreviewed(manifest):
        print(f"story pass out of date, run `python -X utf8 tools/review.py story`: {', '.join(changed)}")
        failed = 1
    steps = [["tools/run_skill.py", "qa_gate.py", "check", str(manifest), str(ROOT / "work/qa/story/verdicts")],
             ["tools/gfx.py", "check"], ["tools/movies.py", "check"]]
    for step in steps:
        failed |= subprocess.run([sys.executable, "-X", "utf8", *step], cwd=ROOT).returncode != 0
    return int(failed)


def digest(en):
    return hashlib.sha1(en.encode("utf-8")).hexdigest()[:10]


def stale(rows, since):
    """Rows whose English changed after the pairs file `since` was written, and the fresh rest."""
    seen = dict(r[:2] for r in read_tsv(ROOT / f"{since}.hashes"))
    now = {k: v for p in existing() for k, v in read_out(p.stem)}
    now.update((k, u["en"]) for k, u in index().items() if u["en"])
    old = [r for r in rows if r[0] in seen and now.get(r[0], "") != r[1] and digest(now.get(r[0], "")) != seen[r[0]]]
    return old, [r for r in rows if r not in old]


def reviewed(name):
    """The pairs file a fix file's name points to (fix_b012.tsv -> work/review/b012.txt), or None."""
    stems = [p.name[:-len(".txt.hashes")] for p in (ROOT / "work/review").glob("*.txt.hashes")]
    hits = [s for s in stems if re.search(rf"(?<![A-Za-z0-9]){re.escape(s)}(?![A-Za-z0-9-])", Path(name).stem)]
    return f"work/review/{max(hits, key=len)}.txt" if hits else None


def pairs(names, out):
    """Reviewer pairs file: `>> id | speaker | JP` / EN for each batch entry, neighbours within 2 lines as context."""
    want, new = set(), {}
    for b in names:
        want |= {r[0] for r in read_tsv(TL / f"{b}.tsv")}
        new.update(read_out(b))
    entries = list(index().values())
    english = {u["id"]: u["en"] or new.get(u["id"], "") for u in entries}
    show = sorted({j for n, u in enumerate(entries) if u["id"] in want for j in range(max(0, n - 2), min(len(entries), n + 3))})
    text, stem = [], None
    for j, n in enumerate(show):
        u = entries[n]
        if u["stem"] != stem:
            stem = u["stem"]
            text.append(f"## {stem}")
        elif n != show[j - 1] + 1:
            text.append("   ...")
        text.append(f"{'>>' if u['id'] in want else '  '} {u['id']} | {u['speaker']} | {u['jp']}")
        text.append(f"   {english[u['id']]}")
    text.append(f"## END - {len(want)} entries")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(text) + "\n", encoding="utf-8", newline="\n")
    (out.parent / f"{out.name}.hashes").write_text("".join(f"{k}\t{digest(english.get(k, ''))}\n" for k in sorted(want)),
                                                   encoding="utf-8", newline="\n")
    print(f"{len(want)} entries to {out}")
    return 0


def chapters(synopsis, out):
    """One file per chapter for the story pass, `>> id | speaker | JP` / EN in story order."""
    out.mkdir(parents=True, exist_ok=True)
    placed, written = set(), set()
    for n, (name, entries) in enumerate(story(synopsis), 1):
        path = out / f"{n:02d}_{re.sub(r'[^a-z0-9]+', '_', name.lower()).strip('_')}.txt"
        rows = [f">> {u['id']} | {u['speaker']} | {bare(u['jp'])}\n   {bare(u['en'])}\n" for u in entries]
        path.write_text("".join(rows) + f"## END - {len(rows)} entries\n", encoding="utf-8", newline="\n")
        placed |= {u["id"] for u in entries}
        written.add(path.name)
    lost = [k for k in index() if k not in placed]
    for stray in sorted(p.name for p in out.glob("*.txt") if p.name not in written):
        print(f"warning: old chapter file not written this run: {stray}")
    print(f"{len(written)} chapters in {out}" + (f"; {len(lost)} lines in no chapter: {lost[:8]}" if lost else ""))
    return 1 if lost or not written else 0


def fit(text, key=None):
    u = index()[key] if key else {"jp": text, "box": boxes_px.DIALOGUE, "places": [
        ("scenario/X", {"id": "000000", "kind": "dlg", "jp": "あ", "en": ""})]}
    stem, e = u["places"][0]
    print(tlform.layout(text, stem, e).replace("[w]", "[w]\n---\n").replace("[n]", "[n]\n"))
    bad = problems(u, text, glossary()) if key else width_problems(u, text)
    print("; ".join(bad) or "OK")
    return 1 if bad else 0


def find(text):
    for i, u in index().items():
        if text in bare(u["jp"]) or text.lower() in bare(u["en"]).lower():
            print(f"{i} | {u['speaker']} | {bare(u['jp'])} | {bare(u['en'])}")
    return 0


def terms_missing():
    """Katakana runs and 『』/「」 names in 2+ batches that glossary.md lacks."""
    known = {j for jps, _, _ in glossary() for j in jps}
    seen = {}
    for p in existing():
        jp = "\n".join(TOKEN.sub("", r[-1]) for r in read_tsv(p))
        found = {t.strip("・") for t in re.findall(r"[ァ-ヺ][ァ-ヺー・]{2,}", jp)}
        found |= {a or b for a, b in re.findall(r"『([^』\n]{1,12})』|「([^」。、！？…\n]{1,12})」", jp)}
        for t in found - known:
            seen.setdefault(t, set()).add(p.stem)
    for t, b in sorted(seen.items(), key=lambda r: (-len(r[1]), r[0])):
        if len(b) > 1:
            print(f"{t}\t{len(b)} batches\t{' '.join(sorted(b)[:6])}")
    return 0


def opt(args, flag, default=None):
    """The value after flag; both leave args."""
    if flag not in args:
        return default
    i = args.index(flag)
    value = args[i + 1]
    del args[i:i + 2]
    return value


def fix(args):
    dry, since = "--dry" in args, opt(args, "--since")
    name, = [a for a in args if a != "--dry"]
    rows = [(r[0], "\t".join(r[1:])) for r in read_tsv(ROOT / name)]
    since = since or reviewed(name)
    if since and since != "none":
        old, rows = stale(rows, since)
        if old:
            print(f"{len(old)} rows skipped, English changed since {since}: " + " ".join(i for i, _ in old))
    entries, terms = index(), glossary()
    bad = [f"{i}: {p}: {en!r}" for i, en in rows
           for p in (problems(entries[i], en, terms) if i in entries else ["unknown id"])]
    print("\n  ".join([f"{name}: " + (f"{len(bad)} problems" if bad else "OK"), *bad]))
    if not bad and not dry:
        merge(dict(rows), True)
    return 1 if bad else 0


def main(argv):
    if not argv or "-h" in argv or "--help" in argv:
        print(__doc__)
        return 0
    cmd, args = argv[0], list(argv[1:])
    if cmd == "split":
        return split(int(opt(args, "--size", 5000)), opt(args, "--only", "*"))
    if cmd == "terms":
        return terms_missing()
    if cmd == "find":
        return find(" ".join(args))
    if cmd == "fit":
        key = opt(args, "--id")
        return fit(" ".join(args), key)
    if cmd == "chapters":
        return chapters(ROOT / opt(args, "--synopsis", "docs/synopsis.md"), ROOT / opt(args, "--out", "work/qa/story/chapters"))
    if cmd == "pairs":
        out = opt(args, "--out")
        return pairs(args, ROOT / out)
    if cmd == "fix":
        return fix(args)
    if cmd == "auto":
        found = {i: en for i, u in index().items() if not u["en"] and (en := tlform.plain(u["jp"]))}
        merge(found, False)
        return 0
    overwrite = "--overwrite" in args
    names = [a for a in args if a != "--overwrite"]
    entries, terms = index(), glossary()
    if cmd == "lint":
        return lint(entries, terms)
    if cmd == "check" and not names:
        return phase_check(entries, terms)
    if cmd not in ("check", "merge") or not names:
        sys.exit(__doc__)
    failed, good = 0, {}
    for batch in names:
        bad, rows = check_batch(batch, entries, terms)
        failed += bool(bad)
        print("\n  ".join([f"{batch}: " + (f"{len(bad)} problems" if bad else "OK"), *bad]))
        if not bad:
            good |= rows
    if cmd == "merge" and good:
        merge(good, overwrite)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main(sys.argv[1:]))
