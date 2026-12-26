"""Writes gfx/battle.json, whose sheets and animation take too many steps to keep by hand.

    python -X utf8 tools/gfx_battle.py
"""
import json
from pathlib import Path

from PIL import ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT, FONT = ROOT / "gfx/battle.json", ROOT / "fonts/PT_Serif-Web-Bold.ttf"
CREAM, DARK_NAVY, CYAN = [255, 244, 225], [0, 22, 53], [1, 200, 251]

STYLES = {
    "title": {"size": 19, "color": [255, 255, 255], "outline": [15, 10, 5, 2], "shadow": [15, 10, 5, 2, 2]},
    "plate": {"size": 20, "color": [15, 5, 0], "outline": [235, 205, 160, 2], "shadow": [30, 10, 0, 2, 2]},
    "sound": {"font": "BarlowCondensed-Bold.ttf", "size": 24, "shadow": [25, 25, 25, 2, 3]},
    "stamp": {"font": "BarlowCondensed-Bold.ttf", "size": 22, "rotate": -90},
    "over": {"size": 40, "rotate": -90, "narrow": 0.7},
    "brush": {"font": "KaushanScript-Regular.ttf", "size": 54, "rotate": -90, "narrow": 0.55},
    "letters": {"size": 37, "glow": CYAN + [6]},
}


def text(t, box, style, **kw):
    return {"text": t, "box": box, "style": style} | kw


def title(t, box, inner, size=19):
    """A title on a dark oval: rub out the white letters and their edge."""
    return [{"inpaint": inner, "ink": [[255, 255, 255], [175, 175, 175]], "near": 95, "grow": 3},
            text(t, box, "title", size=size)]


def conditions(t):
    """Move the two ornaments apart, lay clean parchment between them."""
    return [{"patch": [146, 0, 44, 32], "from": [174, 0]},
            {"patch": [388, 0, 42, 32], "from": [350, 0]},
            {"patch": [190, 0, 198, 32], "from": [44, 0], "tile": [96, 32]},
            text(t, [192, 2, 194, 27], "title", size=21)]


def settings_sheet():
    steps = []
    labels = ["Voice", "Vibration", "Sound", "Battle Voices", "Battle Effects"]
    for i, t in enumerate(labels * 2):
        y = 32 * i
        steps += [{"stretch": [44, y + 2, 170, 29], "column": 30}, text(t, [44, y + 3, 170, 26], "plate")]
    for row, dim in ((2, False), (7, True)):
        y = 32 * row
        for x, t in ((256, "Stereo"), (384, "Mono"), (512, "Stereo"), (640, "Mono")):
            color = [68, 68, 68] if dim else [255, 255, 255]
            if x < 512:
                steps.append({"clear": [x, y, 128, 32]})
            else:  # the red brush stroke: take an ON cell's and draw its clean right part over the word
                steps += [{"patch": [x, y, 128, 32], "from": [512, 160 if dim else 0]},
                          {"stretch": [x + 36, y, 60, 32], "column": x + 96}]
            steps.append(text(t, [x + 16, y + 1, 92, 30], "sound", color=color))
    return steps


def brush(box, color, glow=None):
    """The column: a rim (or glow) under a second, fattened pass, as heavy as the disc's brush."""
    rim = glow or [116, 106, 85]
    under = {"glow": rim + [6]} if glow else {}
    return [text("BATTLE START", box, "brush", color=rim, outline=rim + [2], **under),
            text("BATTLE START", box, "brush", color=color, outline=color + [1])]


def column_cells(color, glow, black):
    """12 frames that write the column from the top down, then 12 that hold it."""
    steps = []
    ground = [0, 0, 0, 255] if black else [0, 0, 0, 0]
    for row in range(2):
        for k in range(12):
            x, y = 80 * k, 256 * row
            steps.append({"fill": [x, y, 80, 256], "color": ground})
            steps += brush([x, y + 4, 80, 248], color, glow)
            if row == 0 and k < 11:
                cut = 10 + round(236 * (k + 1) / 12)
                steps.append({"fill": [x, y + cut, 80, 256 - cut], "color": ground})
    return steps


def pictures():
    out = {
        "0116": title("Battle Rating", [18, 13, 112, 24], [14, 13, 122, 24], 18),
        "0137": title("Settings", [18, 13, 110, 24], [19, 14, 108, 22]),
        "0167": title("Ability", [34, 13, 82, 24], [44, 13, 64, 24]),
        "0166": title("Party Setup", [10, 8, 116, 24], [8, 8, 120, 24]),
        "0135": conditions("Victory Conditions"),
        "0136": conditions("Defeat Conditions"),
        "0138": settings_sheet(),
        "0141": [{"clear": [0, 0, 160, 320]},
                 text("BATTLE OVER", [32, 6, 100, 308], "over", color=[255, 255, 255],
                      outline=[144, 209, 251, 3], glow=[144, 209, 251, 9])],
        "0142": [{"clear": [0, 0, 160, 320]},
                 text("BATTLE OVER", [32, 6, 100, 308], "over", color=DARK_NAVY)],
        "0161": [{"clear": [0, 0, 80, 256]}] + brush([0, 4, 80, 248], [0, 0, 0]),
        "0162": column_cells([0, 0, 0], None, False),
        "0163": column_cells([255, 255, 255], [193, 190, 125], True),
    }
    for n, ground, color in (("0168", [50, 50, 50, 255], [255, 255, 255]), ("0169", [166, 84, 60, 255], [251, 241, 230])):
        out[n] = [{"fill": [5, 5, 22, 46], "color": ground}, text("JOIN", [4, 5, 24, 46], "stamp", color=color)]
    # one piece per kanji; each pair leans together so that the row reads BATTLE START
    for i, (piece, align) in enumerate((("BAT", "right"), ("TLE", "left"), ("STA", "right"), ("RT", "left"))):
        # centred in a box with 8 px either side of the word, so that the glow is not cut off
        wide = round(ImageFont.truetype(FONT, STYLES["letters"]["size"]).getlength(piece)) + 16
        box = [96 - wide if align == "right" else 0, 0, wide, 96]
        for n, color in ((151 + i, [255, 255, 255]), (155 + i, [0, 0, 0])):
            out[f"{n:04d}"] = [{"clear": [0, 0, 96, 96]}, text(piece, box, "letters", color=color)]
    return dict(sorted(out.items()))


def main():
    pics = pictures()
    assert len(pics["0162"]) == 24 * 3 + 11, "12 written frames, 12 held"
    body = ",\n".join(f'    "{n}": [\n' + ",\n".join("      " + json.dumps(s) for s in v) + "\n    ]" for n, v in pics.items())
    OUT.write_text('{\n  "styles": ' + json.dumps(STYLES) + ',\n  "pictures": {\n' + body + "\n  }\n}\n", encoding="utf-8")
    print(len(pics), "pictures")


if __name__ == "__main__":
    main()
