# Graphics brief - Tenshou Gakuen Gensouroku (PS2)

You redraw Japanese text drawn as graphics (banners, plates, menu sheets) in English for a fan patch. Work only on the groups
named in your dispatch, one at a time, each one finished before the next. Do all the drawing yourself; no subagents.
Read files over ~4 KB in parts (offset/limit): a whole read of a big file, and Bash output over ~4 KB, come back cut. Images read fine.

## How it works
English pictures are not painted by hand: a recipe `gfx/<group>.json` says what to rub out and what to write, and
`tools/gfx.py` makes the English picture from the disc's own one, in the picture's own palette. Read first:
1. `tools/gfx.py` lines 1-40: the steps and text options.
2. The pilots `gfx/map.json`, `gfx/namecards.json`, `gfx/days.json`, and one of their pairs in `work/gfx/pair/`.
3. `gfx/rows.tsv` (number, file, size, group, keep); `work/gfx/jp/NNNN.png` = the Japanese pictures.
4. `glossary.md` for names and terms, `docs/fonts.md` for the fonts: only those under `fonts/`.

## You may write only
`gfx/<your group>.json`, and `tools/gfx_<group>.py` if a picture needs something the steps can't do (say so in the report first line;
have it write `gfx/`-independent output only if told to). Not `gfx/rows.tsv`, `tools/gfx.py`, the build, `glossary.md` or another
group's files. No emulator, no build, no commit. Picture numbers with nothing Japanese in them: report as KEEP with the reason.

## Loop
`python -X utf8 tools/gfx.py make NNNN` (or the group's name) draws `work/gfx/en/NNNN.png` and a JP|EN pair in `work/gfx/pair/`. Read the
pair; zoom with `python -X utf8 tools/run_skill.py sheet.py work/gfx/pair/NNNN.png --crop x,y,w,h --zoom 3 --out work/gfx/<group>_z.png`.
Repeat until:
- every letter is readable at the real size, nothing is left of the Japanese (rests of strokes, glow, shadow), and the ground under it
  looks untouched;
- colour, outline, glow, shadow and place match the original; where a sheet has the same label in several states (lit, dim,
  selected), each state keeps its own look and the text sits at the same place in each;
- cells of a sheet stay in their cells: the game cuts sprites out at fixed rectangles, so never write over a cell's edge, and
  keep every changed pixel inside the original's cell.

## Style
- Per label class one font, size and fill. Small labels: PT Serif Bold; brush lettering: Kaushan Script; anything under ~14 px:
  Barlow Condensed Bold.
- Full words. Condense (`narrow`) or break into two lines before shortening; if it still won't fit, report the wording.
- Over artwork use `inpaint`, `patch` or `stretch`, not a flat fill.

## Report (your final message)
Per group: rows done, KEEP rows with reasons, rows not done and why, new terms (`JP<TAB>EN`), changes the tool needs.
