"""The form translators read and write, and the layout that turns it into script/ text (used by tools/batches.py).

    {CALL}                      what the speaker calls the hero (family, given or nickname, with its suffix)
    {FAMILY} {GIVEN} {NICK}     the hero's names
    {1} {2} ..                  other commands (expression, colour): all must stay, in order
    {p:20}                      a pause: may be moved or dropped
    [w]                         next page (wait for the button)
    [n]                         line break; dialogue is wrapped by layout(), so only where a break must fall
"""
import re
from functools import lru_cache

import boxes_px
import font
import width_gate

NAMES = {"[c:ff340000]": "{FAMILY}", "[c:ff340100]": "{GIVEN}", "[c:ff340200]": "{NICK}"}
RAW = {v: k for k, v in NAMES.items()}
CALL = re.compile(r"\[c:ff3203[0-9a-f]*\]\[c:ff340300\]")
PIECE = re.compile(CALL.pattern + r"|(?:\[[cx]:[^\]]*\])+")
MARK = re.compile(r"\{(?:CALL|FAMILY|GIVEN|NICK|\d+|p:\d+)\}")
GLUED = re.compile(r"(?:\{(?:\d+|p:\d+)\})+")  # a word that draws nothing
TITLE = re.compile(r"\b(?:Mt|Dr|Mr|Ms|Mrs)\.$")  # no line or page ends here
WRAPPED = {"dialogue", "battle message"}


def split_names(run):
    """A run of commands: its names apart, everything between them one piece."""
    return [p for p in re.split("(" + "|".join(map(re.escape, NAMES)) + ")", run) if p]


def pieces(jp):
    """[(start, end, raw)] of the commands of a string, in order."""
    out = []
    for m in PIECE.finditer(jp):
        at = m.start()
        for raw in [m[0]] if CALL.fullmatch(m[0]) else split_run(m[0]):
            out.append((at, at + len(raw), raw))
            at += len(raw)
    return out


def split_run(run):
    """The same for a run that may hold a {CALL} after other commands."""
    out, at = [], 0
    for m in CALL.finditer(run):
        out += split_names(run[at:m.start()]) + [m[0]]
        at = m.end()
    return out + split_names(run[at:])


def readable(text, jp):
    """script/ text (Japanese, or its laid-out English) in the translators' form. jp gives the commands their numbers."""
    numbers = {}
    for n, (_, _, raw) in enumerate((p for p in pieces(jp) if p[2] not in NAMES and not CALL.fullmatch(p[2])), 1):
        numbers.setdefault(raw, []).append(n)
    out, at = [], 0
    for start, end, raw in pieces(text):
        out.append(text[at:start])
        if CALL.fullmatch(raw):
            out.append("{CALL}")
        elif raw in NAMES:
            out.append(NAMES[raw])
        else:
            left = numbers.get(raw)
            out.append("{%d}" % (left.pop(0) if len(left) > 1 else left[0]) if left else raw)
        at = end
    text = "".join(out) + text[at:]
    text = re.sub(r"\[p:(\d+)\]", r"{p:\1}", text)
    return re.sub(r"(^|\[[nw]\]) +", r"\1", text)


def expand(en, jp):
    """Markers back to commands."""
    calls = [raw for _, _, raw in pieces(jp) if CALL.fullmatch(raw)]
    codes = [raw for _, _, raw in pieces(jp) if raw not in NAMES and not CALL.fullmatch(raw)]

    def raw(m):
        mark = m[0]
        if mark == "{CALL}":
            return calls.pop(0) if calls else mark
        if mark in RAW:
            return RAW[mark]
        if mark.startswith("{p:"):
            return f"[p:{mark[3:-1]}]"
        n = int(mark[1:-1])
        return codes[n - 1] if n <= len(codes) else mark
    return MARK.sub(raw, en)


@lru_cache(None)
def units(word):
    """(width with the widest names, characters) of a word."""
    s = width_gate.shown(MARK.sub(lambda m: {"{CALL}": "[c:ff340300]", **RAW}.get(m[0], m[0]), word))
    s = MARK.sub("", s)
    return font.measure(s, font.CELL), len(s)


def words(text):
    """Split at spaces; a word that draws nothing sticks to the next one (or to the last one), "Mt." to its name."""
    out, held = [], ""
    for w in text.split():
        if GLUED.fullmatch(w):
            held += w
        elif out and TITLE.search(out[-1]):
            out[-1] += " " + held + w
            held = ""
        else:
            out.append(held + w)
            held = ""
    if held:
        if out:
            out[-1] += held
        else:
            out.append(held)
    return out


def fill(ws, box):
    """Words to lines, as many as it takes."""
    lines, wide, count = [], 0, 0
    space = font.measure(" ", font.CELL)
    for w in ws:
        u, n = units(w)
        if lines and wide + space + u <= box.units and count + 1 + n <= box.chars:
            lines[-1] += " " + w
            wide, count = wide + space + u, count + 1 + n
        else:
            lines.append(w)
            wide, count = u, n
    return lines


def balanced(ws, box):
    """fill(), but no lone word on the last line: words move down until it is two fifths as wide as the one above."""
    lines = fill(ws, box)
    if len(lines) < 2 or len(words(lines[-1])) > 1 or MARK.sub("", lines[-2])[-1:] in (*".!?~", ""):
        return lines  # a sentence of one word may stand alone
    above, below = words(lines[-2]), [lines[-1]]
    while len(above) > 1:
        moved = " ".join([above[-1], *below])
        wide, count = units(moved)
        if wide > box.units or count > box.chars:
            break
        below.insert(0, above.pop())
        if wide >= 0.4 * units(" ".join(above))[0]:
            break
    return [*lines[:-2], " ".join(above), " ".join(below)]


def rows(segment, box):
    """Lines of a page's text: [n] breaks where the translator wants, the box breaks the rest."""
    return [line for part in segment.split("[n]") for line in (balanced(words(part), box) or [""])]


def cut(ws, box, first, last, middle):
    """Words to pages of at most first / middle / last lines: few pages, broken after a sentence where possible."""
    @lru_cache(None)
    def best(at, opening):
        found = None
        for end in range(at + 1, len(ws) + 1):
            final = end == len(ws)
            need = len(fill(ws[at:end], box))
            limit = min(first if opening else middle, last if final else middle)
            if need > max(first, middle, last):
                break
            if need > limit:
                continue
            tail = width_gate.COMMAND.sub("", MARK.sub("", ws[end - 1])).rstrip("\"')")
            cost = 100 + (0 if final or tail[-1:] in (".", "!", "?") else 25 if tail[-1:] in (",", ";", ":", "-") else 60)
            if not final and tail[-1:] not in (".", "!", "?") and units(" ".join(ws[at:end]))[0] < 0.5 * box.units:
                cost += 50  # "How" alone on a page
            rest = (0, ()) if final else best(end, False)
            if rest is not None and (found is None or cost + rest[0] < found[0]):
                found = cost + rest[0], (end, *rest[1])
        return found
    plan = best(0, True)
    if plan is None:  # a word wider than the box: the width gate reports it
        return [ws]
    ends = plan[1]
    return [ws[a:b] for a, b in zip((0, *ends), ends)]


def centred(jp):
    """The Japanese is centred with full-width spaces."""
    return re.sub(r"\[[^nw\]][^\]]*\]", "", jp).startswith("　")


def layout(en, stem, e):
    """The translator's English as script/ stores it for entry e."""
    box, jp = boxes_px.box(stem, e), e["jp"]
    if box is None or not en:
        return ""
    if box.group not in WRAPPED:
        return expand(en, jp)
    body = en.strip().removesuffix("[n]")
    join = boxes_px.join_break(e)
    join = join if join and body.startswith(join) else ""
    body = body.removeprefix(join)
    calls = iter([raw for _, _, raw in pieces(jp) if CALL.fullmatch(raw)])
    body = body.replace("{CALL}", "\0").split("\0")  # measured by who says it: wrap with the commands themselves
    body = body[0] + "".join(next(calls, "{CALL}") + part for part in body[1:])
    allowed = boxes_px.pages(e, box)
    out, segments = [], body.split("[w]")
    for k, segment in enumerate(segments):
        first = allowed[0] if k == 0 else box.lines
        last = allowed[-1] if k == len(segments) - 1 else box.lines
        lines = rows(segment, box)
        if len(segments) > 1 and len(segments) == len(allowed):
            first = last = allowed[k]
        if len(lines) <= min(first, last):
            out.append(lines)
        elif "[n]" in segment:  # too long as the translator broke it: only the box breaks lines then
            out += [balanced(p, box) for p in cut(words(segment.replace("[n]", " ")), box, first, last, box.lines)]
        else:
            out += [balanced(p, box) for p in cut(words(segment), box, first, last, box.lines)]
    if centred(jp):
        space = font.measure(" ", font.CELL)
        # the game drops the first space of a page's first row: one less on the others keeps them in line
        def pad(line):  # centred with the default name, room kept for the widest one
            usual = units(line.replace("{FAMILY}", "Inami").replace("{GIVEN}", "Asuka"))[0]
            return min((box.units - usual) // 2, box.units - units(line)[0]) // space
        out = [[" " * (pad(line) - (k > 0)) + line for k, line in enumerate(page)] for page in out]
        out = [[line[-box.chars:] if len(line) > box.chars and line.startswith(" ") else line for line in page] for page in out]
    text = join + "[w]".join("[n]".join(page) for page in out)
    space = " " * en.endswith(" ")  # another string goes on in the row (width_gate.missing_spaces)
    lead = " " * (en.startswith(" ") and not centred(jp))  # after a name the battle prints
    return lead + expand(text, jp) + ("[n]" if jp.endswith("[n]") else space)


FULL = str.maketrans({"…": "...", "！": "!", "？": "?", "、": ",", "。": ".", "　": " ", "～": "~", "―": "--", "・": ".",
                      "「": '"', "」": '"', "『": "'", "』": "'", "（": "(", "）": ")", "－": "-", "：": ":", "％": "%", "＋": "+"})


def plain(jp_readable):
    """English of a line with no Japanese in it ("……！？"), or None."""
    if re.search(r"[぀-ヺー-ヿ一-鿿々]", MARK.sub("", jp_readable)):
        return None
    text = jp_readable.translate(FULL)
    text = "".join(chr(ord(c) - 0xFEE0) if "！" <= c <= "～" else c for c in text)
    text = re.sub(r"\.{4,}(?=(?:[^.]|$))", "......", text).strip()
    return text if all(" " <= c <= "~" for c in MARK.sub("", text)) else None


def _selftest():
    e = {"id": "000001", "kind": "dlg", "en": "",
         "jp": "お、[c:ff69010103][c:ff32030003000000][c:ff340300]、[p:20][c:ff340000]さん[n]ね[c:ff6a030200]"}
    r = readable(e["jp"], e["jp"])
    assert r == "お、{1}{CALL}、{p:20}{FAMILY}さん[n]ね{2}", r
    assert expand(r, e["jp"]) == e["jp"].replace("お", "お")
    en = "Oh, {1}{CALL}, " + "this is a rather long line of text that has to wrap. " * 4 + "{2}"
    done = layout(en, "scenario/X", e)
    assert not list(width_gate.problems("scenario/X", {**e, "en": done})), done
    again = layout(readable(done, e["jp"]), "scenario/X", e)
    assert again == done, (done, again)
    tied = {**e, "jp": "ある[n]", "joined": "after"}
    done = layout("A line that is much too long for the single row it shares with the choice below it, so there.", "scenario/X", tied)
    assert done.endswith("[n]") and not list(width_gate.problems("scenario/X", {**tied, "en": done})), done
    done = layout("You see, I was invited to a tea gathering being held today...", "scenario/X", {**e, "jp": "ある"})
    assert done == "You see, I was invited to a tea gathering[n]being held today...", done
    done = layout("How it feels to fail the preliminaries of the promotion bouts{p:20} and be reduced to a mere pool scrubber, "
                  "and to be laughed at by all of Mt. Fuji...", "scenario/X", {**e, "jp": "ある[p:20]"})
    assert not done.startswith("How[w]") and "Mt. Fuji" in done, done
    assert layout("Huh? ","scenario/X", {**e, "jp": "え？"}) == "Huh? "
    assert layout(" needs help.", "scenario/X", {**e, "jp": "ある"}) == " needs help."
    assert plain("……{p:20}！？") == "......{p:20}!?" and plain("はい") is None
    print("selftest ok")


if __name__ == "__main__":
    _selftest()
