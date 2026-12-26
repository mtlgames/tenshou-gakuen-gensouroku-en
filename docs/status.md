# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 6. Translate: in progress. What remains, in order (delete lines as they finish):
  1. Translate: batches `work/tl/bNNN.tsv` -> `.out.tsv` (translator agents, `docs/translator-brief.md`); names and menus are done
     (`docs/names.tsv` + `tools/names.py`), the pilot (episode 1's opening) and b006-b011 (extras) are merged.
  2. Review each with `tools/review.py b012+b013 ...` (codex) -> `work/tl/review/*.md`; fix Critical and Important in the `.out.tsv`,
     Minor to `docs/polish.md`; then `tools/batches.py merge bNNN`.
  3. Story pass per chapter: `batches.py chapters`, `qa_gate.py` in `work/qa/story`, codex with `docs/story-reviewer-brief.md`.
  4. Pictures: recipes `gfx/*.json` (`tools/gfx.py`), rows in `gfx/rows.tsv`; movies: `gfx/movies/*.json` (`tools/movies.py`).
  5. Wire `gfx.patches()` and `movies.made()` into `tools/build.py` (phase 7), build, smoke.
- **Phase 5 passed (2026-12-26):** `tools/width_gate.py --marker`: 58 text groups, each with a measured width and a shot
  (`docs/boxes.tsv`; shots in `work/qa/shots/boxes/`, gitignored: without them the check fails, `docs/re/debug.md` says
  how to remake them). Rarely seen texts (soul god page, battle banners, bonus effects) were forced with `warp.lua`.
- **Engine (verified in game):** proportional Latin text in every box, 64-character dialogue lines, word wrap in
  descriptions, names of any length (long texts), Latin name entry: `asm/`, `docs/re/font.md`. The torture build
  (`tools/marker.py --torture`) shows all ASCII and 64 characters a line cleanly.
- **Phase 4 passed (2026-12-26):** `tools/extract.py dump` -> `script/` (57586 strings, 606 files);
  `extract.rebuild` puts text back and fixes jumps and header offsets. Formats and exclusions: `docs/re/text.md`.
- **Phase 3 passed (2026-12-26):** `tools/build.py` rebuilds the disc byte-identical (~10 s, ~4 GB in `build/`);
  `tests/test_build.py` runs in every check; the built ISO passes `tools/smoke.py`.
- **Phase 2 passed (2026-12-26):** `tools/debug/` (warp, scenes.tsv, save editor); 141 scenes + 1 stress save,
  all from cold boot; notes in `docs/re/debug.md`.
- **Done:** phase 0 (setup); phase 1 (recon, 2026-12-26): see `docs/re/`. `IMAGE.BIN` is an uncompressed ARC
  (`tools/arc.py x work/arc`), text is plain Shift-JIS, scripts are bytecode with relative jumps (interpreter at
  0x1407E0), fonts are `RES/FONT/*.GF`, graphics text is listed in `docs/re/graphics.md` (`tools/tim2.py`).
- **Facts for later phases:**
  - Put English in the `en` fields of `script/`; `tools/build.py` inserts it, `tools/width_gate.py` lints it (pixel
    widths, lines per page, `%`-codes, line ends that must stay). Budgets: `tools/boxes_px.py`.
  - `[n]` breaks a line, `[w]` starts a page; more pages may be added to a dialogue. `joined` in the JSON marks a text
    that shares its window with the one before or after it.
  - Short limits for the glossary: hero's default names 5 letters, nickname 8, forms of address 15 characters,
    item and skill names 182 units (~16 letters), speaker and character names 78 (~6-7 letters), descriptions 800 in all.
  - Translate unique (speaker, jp) once: ~13k strings / 270k characters instead of 57k / 1.2M (phase 6 adapter).
  - Six copies of a developer's note are in the scripts (`※飛河のres-r`.. in `S11_*`): leftovers, translate or drop.
  - Name entry still has two Japanese buttons drawn as graphics (delete, confirm): phase 6 graphics.
  - Title is up by frame 600 with no input; it waits for Start (circle alone does nothing).
  - `SLPM_655.98` copy: `work/orig/`. Redump also lists v1.04 (SLPM-65598); not supported.
  - Movies: `tools/pss.py` puts new pictures into a PSS at the same size and timing (played in PCSX2 in place of BUMPER.PSS).
    Only the changed GOPs are new, stuffed with zeros, so the patch stays small.
- **Open bugs:** none in the game. Tooling: pcsx2-headless hung at launch once (`docs/skill-gotchas.md`);
  `tools/smoke.py` retries that case, direct `emu.py` runs should pass a short `--timeout`.
- **Waiting on the user:** nothing.
