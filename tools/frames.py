"""Sheet of frames of a movie, each labelled with its number.

    python -X utf8 tools/frames.py OUT.png COLUMNS WIDTH NAME:FIRST:LAST:STEP...      (NAME such as SUMMON/024)"""
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw

import pss

out, cols, w = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
h, tiles = w * 7 // 10, []
for a in sys.argv[4:]:
    name, lo, hi, step = a.split(":")
    lo, hi, step = int(lo), int(hi), int(step)
    r = subprocess.run(["ffmpeg", "-v", "error", "-f", "mpeg", "-i", str(pss.MOVIES / f"{name}.PSS"), "-vf",
                        f"select=between(n\\,{lo}\\,{hi})*not(mod(n-{lo}\\,{step})),scale={w}:{h}", "-fps_mode", "passthrough",
                        "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
    tiles += [(f"{name[-3:]} {lo + i * step}", x) for i, x in enumerate(np.frombuffer(r, np.uint8).reshape(-1, h, w, 3))]
sheet = Image.new("RGB", (cols * (w + 2), (len(tiles) + cols - 1) // cols * (h + 2)))
pen = ImageDraw.Draw(sheet)
for i, (label, x) in enumerate(tiles):
    p = i % cols * (w + 2), i // cols * (h + 2)
    sheet.paste(Image.fromarray(x), p)
    pen.rectangle((*p, p[0] + 50, p[1] + 11), fill=0)
    pen.text(p, label, fill=(255, 255, 0))
sheet.save(out)
