"""PSS movies (MPEG-2 program stream, Sony audio in private stream 1): the same movie with new pictures.

    python -X utf8 tools/pss.py test [FILE...]        remux each movie's own video: must give the same bytes (no FILE: all)
    python -X utf8 tools/pss.py info FILE...

The packets keep their places and sizes, so the audio isn't touched: `replace` cuts a new video stream of the same length into
them and writes the time stamps where the new pictures start. `encode` makes such a stream with ffmpeg: new pictures only in
the GOPs that changed, with the original's picture types, matrices and headers."""
import re
import subprocess
import sys
import tempfile
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MOVIES = ROOT / "work/arc/RES/BATTLE/MOVIE"
PACK, SYSTEM, END, PADDING, VIDEO, AUDIO = 0xBA, 0xBB, 0xB9, 0xBE, 0xE0, 0xBD
W, H = 640, 448
START = re.compile(rb"\x00\x00\x01([\x00\xb3\xb8])", re.S)
RATES = {1: (24000, 1001), 2: (24, 1), 3: (25, 1), 4: (30000, 1001), 5: (30, 1)}


def packets(data):
    """[(stream id, start, start of its payload, end)]; a pack header has no payload."""
    out, i = [], 0
    while i + 4 <= len(data):
        if data[i:i + 3] != b"\0\0\1":
            raise ValueError(f"no start code at {i:#x}")
        kind = data[i + 3]
        if kind == END:
            out.append((kind, i, i + 4, i + 4))
            break
        if kind == PACK:
            end = i + 14 + (data[i + 13] & 7)
            out.append((kind, i, end, end))
        else:
            end = i + 6 + int.from_bytes(data[i + 4:i + 6], "big")
            out.append((kind, i, i + 9 + data[i + 8] if kind in (VIDEO, AUDIO) else i + 6, end))
        i = end
    return out


def stream(data, kind):
    return b"".join(data[b:c] for k, _, b, c in packets(data) if k == kind)


def pictures(es):
    """[(offset of the picture's start code, type, its number in display order)] in coded order."""
    out, base = [], 0
    for m in START.finditer(es):
        if m[1] == b"\xb8":
            base = len(out)
        elif m[1] == b"\0":
            head = int.from_bytes(es[m.end():m.end() + 2], "big")
            out.append((m.start(), "?IPB"[head >> 3 & 7], base + (head >> 6)))
    return out


def stamp(mark, t):
    return bytes([mark << 4 | (t >> 30 & 7) << 1 | 1, t >> 22 & 255, (t >> 15 & 127) << 1 | 1, t >> 7 & 255, (t & 127) << 1 | 1])


def read_stamp(b):
    return (b[0] >> 1 & 7) << 30 | b[1] << 22 | (b[2] >> 1) << 15 | b[3] << 7 | b[4] >> 1


def replace(data, es):
    """data with the video stream es, which is as long as the old one."""
    out, video = bytearray(data), [p for p in packets(data) if p[0] == VIDEO]
    if len(es) != sum(c - b for _, _, b, c in video):
        raise ValueError(f"video of {len(es)} bytes, the movie holds {sum(c - b for _, _, b, c in video)}")
    first = video[0][1]
    zero, rate = read_stamp(data[first + 14:first + 19]), RATES[es[7] & 15]
    pics, n, at = pictures(es), 0, 0
    for _, a, b, c in video:
        size = c - b
        out[b:c] = es[at:at + size]
        extension = data[a + 7] & 0x3F                      # the first packet also carries the buffer size
        tail = data[a + 19:b] if extension else b""
        head, flags = b"", 0
        if n < len(pics) and pics[n][0] < at + size:
            dts, pts = (zero + round(x * 90000 * rate[1] / rate[0]) for x in (n, pics[n][2] + 1))
            head, flags = (stamp(2, pts), 0x80) if pts == dts else (stamp(3, pts) + stamp(1, dts), 0xC0)
        out[a + 7] = flags | extension
        out[a + 9:b] = (head + tail).ljust(b - a - 9, b"\xff")
        at += size
        while n < len(pics) and pics[n][0] < at:
            n += 1
    return bytes(out)


def sequence(es):
    """The bytes before the first GOP: sequence header, extensions, user data."""
    return es[:es.index(b"\0\0\1\xb8")]


def groups(es):
    """[(offset of the GOP header, index of its first coded picture, display number of its I picture)], then the end."""
    out, n = [], 0
    pics = pictures(es)
    for m in START.finditer(es):
        if m[1] == b"\xb8":
            out.append((m.start(), n, pics[n][2]))
        elif m[1] == b"\0":
            n += 1
    return out + [(len(es) - 4, n, n)]


def encode(data, raw, changed):
    """data's video stream with the pictures of raw, a file of all its yuv420p frames. Only the GOPs that show a frame of the
    set changed are new: I pictures at the same places, in the same bytes (zeros before a picture fill the rest, so that each one
    arrives when its old one did, and the patch stays small)."""
    old = stream(data, VIDEO)
    head, was, gops = sequence(old), pictures(old), groups(old)
    assert old[-4:] == b"\0\0\1\xb7"
    assert head[11] & 3 == 1                                # default intra matrix, own non-intra matrix (zigzag order)
    matrix = [0] * 64
    for k, cell in enumerate(sorted(range(64), key=lambda i: (s := i // 8 + i % 8, i // 8 if s % 2 else i % 8))):
        matrix[cell] = head[12 + k]
    rate = RATES[head[7] & 15]
    keys = [f"eq(n,{g[2]})" for g in gops[:-1]]
    while len(keys) > 1:                                    # a tree: ffmpeg refuses a flat sum of 100 terms
        keys = [f"({'+'.join(keys[i:i + 2])})" for i in range(0, len(keys), 2)]
    intra = all(p[1] == "I" for p in was)
    progressive = head[head.index(b"\0\0\1\xb5") + 5] >> 3 & 1
    # The B pictures that lead a GOP also build on the last P picture before it, three frames before its I picture.
    todo = {k for k, (g, after) in enumerate(zip(gops, gops[1:])) if any(f in changed for f in range(g[2] - 3, after[2]))}
    out = bytearray(old)
    with tempfile.TemporaryDirectory() as tmp:
        for q in (2, 3, 4, 5, 6, 8, 10, 12):
            es = Path(tmp) / "v.m2v"
            cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{W}x{H}", "-r", f"{rate[0]}/{rate[1]}",
                   "-i", str(raw), "-c:v", "mpeg2video", "-q:v", str(q),
                   *(("-g", "1") if intra else ("-g", "600", "-bf", "2", "-force_key_frames", "expr:" + keys[0])), "-sc_threshold", "1000000000",
                   "-inter_matrix", ",".join(map(str, matrix)), "-threads", "1", "-fps_mode", "passthrough"]
            if not progressive:
                cmd += ["-flags", "+ildct+ilme", "-vf", "setfield=bff"]
            subprocess.run(cmd + ["-f", "mpeg2video", str(es)], check=True)
            new = body(es.read_bytes())
            now, fresh = pictures(new), groups(new + b"\0\0\1\xb7")
            if [g[2] for g in fresh] != [g[2] for g in gops]:
                raise ValueError(f"I pictures at {[g[2] for g in fresh]}, not at {[g[2] for g in gops]}")
            # The original ends some GOPs on a P picture where ffmpeg shows a B picture of the next one: change both together.
            while q == 2 and (more := {n for k in todo for n, edge in ((k - 1, k), (k + 1, k + 1)) if fresh[edge][1] != gops[edge][1]} - todo):
                todo |= more
            for k in sorted(todo):                          # a GOP that fits at this quality is done
                if (made := fill(new, now, was, gops[k], gops[k + 1], fresh[k], fresh[k + 1])) is not None:
                    out[gops[k][0]:gops[k + 1][0]] = made
                    todo.remove(k)
            if not todo:
                return bytes(out)
    raise ValueError(f"{len(todo)} GOPs don't fit the movie's size")


def fill(new, now, was, gop, after, first, last):
    """The bytes for the old GOP from gop to after with the new one's pictures (from first to last), each no earlier than its
    old one; None: too long."""
    out, at = bytearray(), gop[0]
    for n in range(first[1], last[1]):
        a, b = first[0] if n == first[1] else now[n][0], last[0] if n + 1 == last[1] else now[n + 1][0]
        start = at if n == first[1] else was[min(n, after[1] - 1)][0]
        out += bytes(max(0, start - at - len(out)))
        out += new[a:b]
    room = after[0] - at
    return bytes(out) + bytes(room - len(out)) if len(out) <= room else None


def body(es):
    """ffmpeg's stream without its sequence headers (the game's movies have one, at the start) and end code."""
    out, marks = [], [(m.start(), m[1]) for m in START.finditer(es)]
    for (a, kind), (b, _) in zip(marks, marks[1:] + [(len(es), b"")]):
        if kind != b"\xb3":
            out.append(es[a:b])
    return b"".join(out).removesuffix(b"\0\0\1\xb7")


def check(path):
    data = Path(path).read_bytes()
    return path, replace(data, stream(data, VIDEO)) == data


def info(path):
    data = Path(path).read_bytes()
    p, es = packets(data), stream(data, VIDEO)
    count, pics = Counter(k for k, *_ in p), pictures(es)
    print(f"{path}: {len(data)} bytes; packets", {f"{k:02x}": n for k, n in count.items()})
    print(f"  video {len(es)} bytes, {len(pics)} pictures {dict(Counter(x[1] for x in pics))}, rate {es[7] & 15}, head {sequence(es).hex()}")


if __name__ == "__main__":
    what, files = sys.argv[1], sys.argv[2:] or sorted(map(str, MOVIES.rglob("*.PSS")))
    if what == "info":
        for f in files:
            info(f)
    else:
        with ProcessPoolExecutor(4) as pool:
            bad = [f for f, ok in pool.map(check, files) if not ok]
        print(f"{len(files)} movies, not identical: {bad or 'none'}")
        sys.exit(bool(bad))
