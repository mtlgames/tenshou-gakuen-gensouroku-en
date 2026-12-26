"""Japanese left in the built disc, whether or not the extractor knows the string.

    python -X utf8 tools/leftover.py          # after tools/build.py; exit 1 on a hit nothing explains

Scanned: the strings of every script and battle script as the interpreter parses them, the data of the executable,
SYSTEM.DAT, the name lists, the CSV files and the texts (skill's jp_left scanner, kanji-only runs of 2+ too).
A hit is explained by a rule below (kept by a ruling, a file path, the switched-off kanji page) or by its own line in
tools/japanese_left.tsv: file, offset, text, reason. A line that no longer matches fails as well."""
import re
import sys
from pathlib import Path

import batl
import boxes_px
import build
import extract
import jp_left
import scr

ROOT = Path(__file__).resolve().parents[1]
KNOWN = ROOT / "tools/japanese_left.tsv"
DATA = 0xA7000                      # the executable below is code: its "text" is instructions
KEYBOARD = (0xC2700, 0xC50B0)       # kana rows and kanji table of name entry, whose pages are switched off
VOICE_FILES = (0xC9800, 0xD4280)    # the table of voice file names (speaker/file, mostly without extension)
FILE = re.compile(r"\.(ads|adx|pss|tm2|bin)$")
JAPANESE = re.compile(r"[぀-ヺ一-鿿]")
LONG = re.compile(rb"\x01[\x80-\xff]{2}")   # the code of a long text (tools/fields.py), not Shift-JIS
FOLDERS = set(extract.SPEAKERS.values()) | set(extract.VOICES)  # of the voice files


def runs(data, start=0):
    """(offset, text) of each run of 2+ Japanese characters."""
    clean = LONG.sub(bytes(3), data)
    for a, b in jp_left.scan(clean, jp_left.sjis_char, start, len(clean), 2):
        yield a, clean[a:b].decode("cp932", "replace")


def script_hits(layout, data):
    """The text of a scenario or battle file: character runs and string operands of every instruction."""
    found, run, at = [], bytearray(), 0
    for i in (scr if layout == "scenario" else batl).parse(data):
        if i.kind == "char":
            at = i.at if not run else at
            run += data[i.at:i.end]
            continue
        found += [(at, bytes(run))] if run else []
        found += [(start, data[start:end]) for _, start, end in i.strings]
        run = bytearray()
    found += [(at, bytes(run))] if run else []
    if layout == "battle":
        found += [(start, data[start:end]) for _, start, end in batl.strings(data)]
    for at, raw in found:
        text = LONG.sub(b" ", raw).decode("cp932", "replace")
        if JAPANESE.search(text) and not FILE.search(text):
            yield at, text


def path_at(data, at):
    """Is the NUL-terminated string around offset at a file path (voice lines: speaker/file)?"""
    text = data[data.rfind(b"\0", 0, at) + 1:data.find(b"\0", at)].decode("cp932", "replace")
    folder, slash, _ = text.partition("/")
    listed = VOICE_FILES[0] <= at < VOICE_FILES[1] or folder in FOLDERS or FILE.search(text)
    return bool(slash) and " " not in text and bool(listed)


def column(data, at):
    return data.count(b",", data.rfind(b"\n", 0, at) + 1, at)


def kept_spans(layout, stem, original):
    """[(start, end)] of the strings boxes_px says stay Japanese (never shown, or lookup keys)."""
    return [(s.start, s.end) for s in extract.LAYOUT[layout](original)[0] if boxes_px.box(stem, extract.entry(s)) is None]


def hits(layout, data, kept):
    """(offset, text) of the Japanese in a built file that no rule explains. kept: kept_spans of the original, for the
    files whose strings stay in place."""
    if layout in ("scenario", "battle"):
        yield from script_hits(layout, data)
        return
    for at, text in runs(data, DATA if layout == "exe" else 0):
        if any(a <= at < b for a, b in kept):
            continue
        if layout == "exe" and (KEYBOARD[0] <= at < KEYBOARD[1] or path_at(data, at)):
            continue
        # column names of the header row, and the other columns: ids and file paths (D12)
        if layout == "csv" and (at < data.index(b"\n") or column(data, at)):
            continue
        yield at, text


def known():
    """{(file, offset, text)} of tools/japanese_left.tsv."""
    lines = KNOWN.read_text(encoding="utf-8").splitlines()
    rows = [line.split("\t") for line in lines if line and not line.startswith("#")]
    assert all(len(r) == 4 and r[3] for r in rows), "japanese_left.tsv: file, offset, text, reason"
    return {(r[0], int(r[1], 16), r[2]) for r in rows}


def scan(out):
    original = {stem: data for _, _, stem, data in extract.sources()}
    found = []
    for name, layout, stem, data in extract.sources(out):
        kept = [] if layout in ("scenario", "battle") else kept_spans(layout, stem, original[stem])
        found += [(stem, at, text) for at, text in hits(layout, data, kept)]
    return found


def report(found, listed):
    """The lines of what fails."""
    bad = [f"{f} {at:06x}: {text}" for f, at, text in found if (f, at, text) not in listed]
    return bad + [f"{f} {at:06x}: {text} is listed and not there" for f, at, text in sorted(listed - set(found))]


if __name__ == "__main__":
    bad = report(scan(build.OUT), known())
    print("\n".join(bad[:60]) or "leftover Japanese: none unexplained")
    print(f"{len(bad)} unexplained" if bad else "")
    sys.exit(bool(bad))
