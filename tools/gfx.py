"""English versions of the pictures that hold Japanese (docs/re/graphics.md): drawn from the disc's own pictures by recipes.

    python -X utf8 tools/gfx.py export                the Japanese pictures -> work/gfx/jp/NNNN.png
    python -X utf8 tools/gfx.py make [GROUP|NNNN ...]  recipes -> work/gfx/en/NNNN.png, and JP|EN pairs in work/gfx/pair/
    python -X utf8 tools/gfx.py check                 every row of gfx/rows.tsv has a recipe or a reason to stay

gfx/rows.tsv: number, file, offset of the TIM2, picture in it, width, height, group, keep (the reason, empty = redraw).
gfx/GROUP.json: {"styles": {name: {text options}}, "pictures": {"NNNN": [steps]}}; the same picture number may be in one group
only. Steps, in order; a box is [x, y, w, h]:
    {"clear": box}                                transparent
    {"fill": box, "color": [r, g, b, a]}          one colour
    {"patch": box, "from": [x, y]}                copy the same-sized box at from over it (tiles it if "tile": [w, h])
    {"inpaint": box, "ink": [r, g, b], "near": 60, "grow": 2}   rub out pixels within `near` of a colour of ink (or a list of
                                                  colours), widened by grow; without ink: the whole box; "within": [[x, y], ..]:
                                                  only inside these corners (a slanted sign)
    {"erase_alpha": box, "below": 255}            pixels as opaque as the lettering become transparent
    {"stretch": box, "column": x}                 fill the box with the picture column x (for bars with a vertical shading)
    {"text": "..", "box": box, "style": name, ..}  one line, shrunk to fit; options: font, size, color [r, g, b(, a)], color2 (gradient
        downwards), outline [r, g, b, width], shadow [r, g, b, dx, dy], glow [r, g, b, radius], align left/center/right,
        valign top/middle/bottom, narrow (smallest horizontal scale, default .75), spacing (extra pixels), rotate (degrees),
        lines: "\\n" breaks, leading (line height)
    {"replace": "..", "style": name, ..}          clear the whole picture, then text (in the whole picture without a box)
Colours the picture's palette lacks: nearest one, unless a step {"palette": "new"} asks for a new palette."""
import json
import struct
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

import arc
import tim2

ROOT = Path(__file__).resolve().parents[1]
GFX, WORK, FONTS = ROOT / "gfx", ROOT / "work/gfx", ROOT / "fonts"
DEFAULT = {"font": "PT_Serif-Web-Bold.ttf", "size": 24, "color": [255, 255, 255], "align": "center", "valign": "middle", "narrow": .75}


def rows():
    lines = (GFX / "rows.tsv").read_text(encoding="utf-8").splitlines()[1:]
    keys = "number file offset picture width height group keep".split()
    return {f"{int(r[0]):04d}": dict(zip(keys, r)) for r in (line.split("\t") for line in lines)}


@lru_cache(None)
def entries():
    with open(arc.ISO, "rb") as f:
        return {e[0].upper().replace("\\", "/"): e for e in arc.entries(f)}


@lru_cache(4)
def file(name):
    with open(arc.ISO, "rb") as f:
        return arc.read(f, entries()[name.upper()])


def place(data, row):
    return next(o for t, n, o in tim2.pictures(data) if t == int(row["offset"], 16) and n == int(row["picture"]))


def original(row):
    data = file(row["file"])
    return tim2.decode(data, place(data, row))


def recipes(group=None):
    """{number: (steps, styles)}"""
    out = {}
    for p in sorted(GFX.glob("*.json")):
        if group in (None, p.stem):
            doc = json.loads(p.read_text(encoding="utf-8"))
            for number, steps in doc["pictures"].items():
                if number in out:
                    raise ValueError(f"picture {number} is in two groups")
                out[number] = steps, doc.get("styles", {})
    return out


# ---- drawing ----


def glyphs(text, o, size):
    """The line as an opacity mask, with room for descenders; one line of text."""
    font = ImageFont.truetype(FONTS / o["font"], size)
    up, down = font.getmetrics()
    space = o.get("spacing", 0)
    widths = [font.getlength(text[:i]) for i in range(len(text) + 1)]
    mask = Image.new("L", (round(widths[-1] + space * len(text)) + size, up + down + 4))
    draw = ImageDraw.Draw(mask)
    if space:
        for i, c in enumerate(text):
            draw.text((size // 2 + widths[i] + i * space, 2), c, 255, font)
    else:
        draw.text((size // 2, 2), text, 255, font)
    x0, _, x1, _ = mask.getbbox() or (0, 0, 1, 1)
    return mask.crop((x0, 0, x1, mask.height))


def lettering(o):
    """A picture of the text with outline, shadow and glow; its size is that of the box."""
    x, y, w, h = o["box"]
    turned = o.get("rotate", 0) % 180 == 90
    if turned:
        w, h = h, w
    lines, edge = o["text"].split("\n"), (o.get("outline") or [0, 0, 0, 0])[3]
    pad = max(edge, 0)
    for size in range(o["size"], 7, -1):
        masks = [glyphs(t, o, size) if t.strip() else Image.new("L", (1, 1)) for t in lines]
        step = o.get("leading") or round(size * 1.15)
        ink = [m.getbbox() or (0, 0, 1, 1) for m in masks]
        top, bottom = ink[0][1], step * (len(lines) - 1) + ink[-1][3]
        scale = min(1, (w - 2 * pad) / max(m.width for m in masks))
        if scale >= o["narrow"] and bottom - top + 2 * pad <= h:
            break
    else:
        raise ValueError(f"{o['text']!r} doesn't fit {o['box']}")
    free = h - 2 * pad - (bottom - top)
    first = pad - top + {"top": 0, "middle": free // 2, "bottom": free}[o["valign"]]
    ink = Image.new("L", (w, h))
    for i, m in enumerate(masks):
        if scale < 1:
            m = m.resize((max(1, int(m.width * scale)), m.height), Image.LANCZOS)
        left = {"left": pad, "center": (w - m.width) // 2, "right": w - pad - m.width}[o["align"]]
        ink.paste(m, (left, first + i * step), m)
    if o.get("rotate"):
        ink = ink.rotate(o["rotate"], expand=turned, resample=Image.BICUBIC)
        w, h = ink.size
    out = Image.new("RGBA", (w, h))

    def layer(color, mask):
        a = color[3] if len(color) > 3 else 255
        out.alpha_composite(Image.merge("RGBA", [Image.new("L", (w, h), c) for c in color[:3]] + [mask.point(lambda v: v * a // 255)]))

    fat = ink
    if edge:
        big = np.pad(np.asarray(ink, np.float32), edge)
        r = range(-edge, edge + 1)
        near = [np.roll(big, (dy, dx), (0, 1)) for dy in r for dx in r if dx * dx + dy * dy <= (edge + .3) ** 2]
        fat = Image.fromarray(np.max(near, 0)[edge:-edge, edge:-edge].astype(np.uint8))
    if glow := o.get("glow"):
        soft = fat.filter(ImageFilter.GaussianBlur(glow[3])).point(lambda v: min(255, v * 2))
        layer(glow[:3], soft)
    if shadow := o.get("shadow"):
        moved = Image.new("L", (w, h))
        moved.paste(fat, tuple(shadow[3:5]))
        layer(shadow[:3], moved)
    if edge:
        layer(o["outline"][:3], fat)
    if o.get("color2"):
        a, b = np.array(o["color"][:3], float), np.array(o["color2"][:3], float)
        box = ink.getbbox() or (0, 0, w, h)
        t = np.clip((np.arange(h) - box[1]) / max(1, box[3] - box[1] - 1), 0, 1)[:, None]
        shade = np.repeat((a + (b - a) * t)[:, None], w, 1).astype(np.uint8)
        out.alpha_composite(Image.fromarray(np.dstack([shade, np.asarray(ink)]), "RGBA"))
    else:
        layer(o["color"], ink)
    return out


def ink_mask(area, step):
    if "ink" not in step:
        return np.ones(area.shape[:2], np.uint8)
    inks = step["ink"] if isinstance(step["ink"][0], list) else [step["ink"]]
    mask = np.zeros(area.shape[:2], np.uint8)
    for c in inks:
        mask |= (np.abs(area[:, :, :3].astype(int) - c).max(2) <= step.get("near", 60)).astype(np.uint8)
    grow = step.get("grow", 2)
    if grow:
        import cv2
        mask = cv2.dilate(mask, np.ones((2 * grow + 1,) * 2, np.uint8))
    return mask


def draw(picture, steps, styles):
    a = np.array(picture.convert("RGBA"))
    whole = [0, 0, a.shape[1], a.shape[0]]
    for step in (s for one in steps for s in ([{"clear": whole}, {"box": whole} | one | {"text": one["replace"]}] if "replace" in one else [one])):
        kind = next(k for k in ("clear", "fill", "patch", "inpaint", "erase_alpha", "stretch", "text", "palette") if k in step)
        if kind == "palette":
            continue
        x, y, w, h = step["box"] if kind == "text" else step[kind]
        if x < 0 or y < 0 or x + w > a.shape[1] or y + h > a.shape[0]:
            raise ValueError(f"box {[x, y, w, h]} leaves the picture {a.shape[1]}x{a.shape[0]}")
        area = a[y:y + h, x:x + w]
        if kind == "clear":
            area[:] = 0
        elif kind == "fill":
            area[:] = (step["color"] + [255])[:4]
        elif kind == "patch":
            u, v = step["from"]
            tw, th = step.get("tile", (w, h))
            source = a[v:v + th, u:u + tw].copy()
            area[:] = np.tile(source, (h // th + 1, w // tw + 1, 1))[:h, :w]
        elif kind == "stretch":
            area[:] = a[y:y + h, step["column"]][:, None].copy()
        elif kind == "erase_alpha":
            area[area[:, :, 3] <= step.get("below", 255)] = 0
        elif kind == "inpaint":
            import cv2
            m = 12
            y0, x0 = max(0, y - m), max(0, x - m)
            around = a[y0:y + h + m, x0:x + w + m]
            mask = np.zeros(around.shape[:2], np.uint8)
            mask[y - y0:y - y0 + h, x - x0:x - x0 + w] = ink_mask(area, step)
            if "within" in step:
                mask &= cv2.fillPoly(np.zeros_like(mask), [np.array(step["within"]) - (x0, y0)], 1)
            fixed = cv2.inpaint(around[:, :, :3].copy(), mask, 4, cv2.INPAINT_TELEA)
            alpha = cv2.inpaint(around[:, :, 3].copy(), mask, 4, cv2.INPAINT_TELEA)
            around[mask > 0] = np.dstack([fixed, alpha])[mask > 0]
        else:
            o = DEFAULT | styles.get(step.get("style", ""), {}) | step
            letters = lettering(o)
            base = Image.fromarray(a)
            base.alpha_composite(letters.crop((0, 0, w, h)), (x, y))
            a = np.array(base)
    return Image.fromarray(a)


# ---- back into the TIM2 ----


def encode(data, o, picture, new_palette=False):
    """The bytes of the TIM2 picture at o showing picture; pixels that didn't change keep their palette index."""
    total, clut_size, image_size, header, colours = struct.unpack_from("<IIIHH", data, o)
    _, _, clut_type, image_type, w, h = struct.unpack_from("<BBBBHH", data, o + 16)
    out = bytearray(data[o:o + total])
    was, now = np.array(tim2.decode(data, o)), np.array(picture.convert("RGBA"))
    if was.shape != now.shape:
        raise ValueError(f"size {now.shape} instead of {was.shape}")
    changed = (was != now).any(2).ravel()
    flat = now.reshape(-1, 4).astype(int)

    def direct(pixels, kind):
        if kind == 1:
            v = pixels[:, 0] >> 3 | pixels[:, 1] >> 3 << 5 | pixels[:, 2] >> 3 << 10 | (pixels[:, 3] >= 128).astype(int) << 15
            return v.astype("<u2").tobytes()
        if kind == 2:
            return pixels[:, :3].astype(np.uint8).tobytes()
        p = pixels.copy()
        p[:, 3] = (p[:, 3] + 1) // 2
        return p.astype(np.uint8).tobytes()

    if image_type in (1, 2, 3):
        size = {1: 2, 2: 3, 3: 4}[image_type]
        fresh = np.frombuffer(direct(flat, image_type), np.uint8).reshape(-1, size)
        body = np.frombuffer(bytes(out[header:header + w * h * size]), np.uint8).reshape(-1, size).copy()
        body[changed] = fresh[changed]
        out[header:header + w * h * size] = body.tobytes()
        return bytes(out)
    n = 256 if image_type == 5 else 16
    csm1 = image_type == 5 and not clut_type & 0x80
    order = [(k & ~24) | ((k & 8) << 1) | ((k & 16) >> 1) if csm1 else k for k in range(n)]
    at = header + image_size
    raw = tim2.colours(bytes(out[at:at + clut_size]), clut_type & 7)
    palette = np.frombuffer(bytes(raw), np.uint8).reshape(-1, 4)[order].astype(int)
    stored = np.frombuffer(bytes(out[header:header + image_size]), np.uint8)
    index = stored.copy() if image_type == 5 else np.stack([stored & 15, stored >> 4], 1).ravel().copy()
    if new_palette:
        clear = flat[:, 3] == 0
        solid = Image.fromarray(now[:, :, :3]).quantize(n - 1, Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
        colors = np.array(solid.getpalette()[:3 * (n - 1)]).reshape(-1, 3)
        index[:w * h] = np.asarray(solid).ravel() + 1
        index[:w * h][clear] = 0
        palette = np.zeros((n, 4), int)
        palette[1:1 + len(colors), :3], palette[1:, 3] = colors, 255
        if (flat[~clear, 3] < 255).any():
            raise ValueError("a new palette needs an opaque picture")
        disc = np.zeros((n, 4), int)
        disc[order] = palette
        body = direct(disc, clut_type & 7)
        out[at:at + len(body)] = body
    else:
        want, back = np.unique(flat[changed], axis=0, return_inverse=True)
        weight = palette[:, 3:] / 255
        seen = np.concatenate([palette[:, :3] * weight, palette[:, 3:] * 1.5], 1)        # colour counts as far as it is visible
        mine = np.concatenate([want[:, :3] * (want[:, 3:] / 255), want[:, 3:] * 1.5], 1)
        best = np.concatenate([((part[:, None] - seen[None]) ** 2).sum(2).argmin(1) for part in np.array_split(mine, len(mine) // 4096 + 1)])
        index[:w * h][changed] = best[back.ravel()]
    if image_type == 5:
        out[header:header + image_size] = index.astype(np.uint8).tobytes()
    else:
        pair = index.reshape(-1, 2).astype(np.uint8)
        out[header:header + image_size] = (pair[:, 0] | pair[:, 1] << 4).tobytes()
    return bytes(out)


def english(number, row, steps, styles):
    """(the picture's new bytes, the picture as the game will show it)"""
    data = file(row["file"])
    o = place(data, row)
    new = encode(data, o, draw(tim2.decode(data, o), steps, styles), any("palette" in s for s in steps))
    return new, tim2.decode(new, 0)


def patches(changed):
    """{IMAGE.BIN entry name: its bytes with every redrawn picture}, in all the copies of each picture on the disc.
    changed: the entries that are new already (same form)."""
    todo, table = {}, rows()
    for number, (steps, styles) in recipes().items():
        row = table[number]
        data = file(row["file"])
        o = place(data, row)
        old = data[o:o + struct.unpack_from("<I", data, o)[0]]
        todo[old] = english(number, row, steps, styles)[0]
    out = {}
    if todo:
        with open(arc.ISO, "rb") as f:
            for name, entry in entries().items():
                if name.endswith((".PSS", ".ADS")):
                    continue
                data = changed.get(entry[0]) or arc.read(f, entry)
                new = None
                for _, _, o in tim2.pictures(data):
                    old = data[o:o + struct.unpack_from("<I", data, o)[0]]
                    if old in todo:
                        new = new or bytearray(data)
                        new[o:o + len(old)] = todo[old]
                if new:
                    out[entry[0]] = bytes(new)
    return out


def on_ground(picture):
    """On a ground that shows transparent parts and light and dark lettering."""
    ground = Image.new("RGBA", picture.size, (90, 110, 90, 255))
    ground.alpha_composite(picture)
    return ground.convert("RGB")


def export():
    (WORK / "jp").mkdir(parents=True, exist_ok=True)
    for number, row in rows().items():
        original(row).save(WORK / f"jp/{number}.png")


def make(names):
    table, found = rows(), recipes()
    for d in ("en", "pair"):
        (WORK / d).mkdir(parents=True, exist_ok=True)
    for number, (steps, styles) in found.items():
        if names and number not in names and table[number]["group"] not in names:
            continue
        try:
            en = english(number, table[number], steps, styles)[1]
        except Exception as e:
            raise SystemExit(f"{number}: {type(e).__name__}: {e}")
        en.save(WORK / f"en/{number}.png")
        jp = on_ground(original(table[number]))
        side = jp.width <= jp.height * 2
        pair = Image.new("RGB", (jp.width * 2 + 8, jp.height) if side else (jp.width, jp.height * 2 + 8), (255, 0, 255))
        pair.paste(jp, (0, 0))
        pair.paste(on_ground(en), (jp.width + 8, 0) if side else (0, jp.height + 8))
        pair.save(WORK / f"pair/{number}.png")
        print(number, "ok")


def check():
    table, found = rows(), recipes()
    bad = [f"{n} {r['file']} ({r['group']}): neither recipe nor reason to keep" for n, r in table.items() if n not in found and not r["keep"]]
    bad += [f"{n}: recipe without a row" for n in found if n not in table]
    print("\n".join(bad) or f"graphics OK: {len(found)} redrawn, {sum(bool(r['keep']) for r in table.values())} kept")
    return bool(bad)


def selftest():
    """Every listed picture written back unchanged gives the same bytes."""
    for number, row in rows().items():
        data = file(row["file"])
        o = place(data, row)
        assert encode(data, o, tim2.decode(data, o)) == data[o:o + struct.unpack_from("<I", data, o)[0]], number
    print("selftest ok")


if __name__ == "__main__":
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    if what == "make":
        make(sys.argv[2:])
    elif what in ("export", "check", "selftest"):
        sys.exit(globals()[what]())
    else:
        sys.exit(__doc__)
