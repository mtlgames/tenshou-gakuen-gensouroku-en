# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** done. v1.0 published 2026-12-28 (GitHub release `v1.0`). Next: player bug reports (GitHub issues).
- **Disk cleaned after the release** (skill's `scripts/clean.py`): `build/`, the emulators and tools under `tools/` and most
  of `work/` are gone; refetch and rebuild as in `AGENTS.md`. Saves, `work/states/` and the QA records are kept;
  savestates and cards of old test runs are in `work/states/_runs/` (2.8 GB, safe to delete).
- **Phase 9 passed (2026-12-28):** `tools/release.py --version 1.0` (`--force` to rebuild it) -> `release/`: xdelta (137 MB)
  and zip with `docs/patch/README.md`, re-applied to the clean disc and audited. Agent playtests of episodes 1-12 from their
  openings (early part of each; no battle, default answers); findings in `docs/bugs.md`, all fixed or ruled, tours re-run.
  Scenes past those openings were seen only in the viewer and menu tours.
- The patch carries 169 MB of re-encoded movie pictures; the owner approved publishing it so (D24). Not tested on real
  hardware.
- **Phase 8 passed (2026-12-27):** every line of the scripts, menus, records, pictures and movies seen in the emulator on one
  build, every contact sheet with a codex verdict (`qa_gate.py check`); `tools/coverage.py`: no line unseen but those
  `docs/text_unshown.tsv` explains, and none drawn beside the screen.
  - Tours: `tools/tour.py state|play|sheets` (scripts, ~50 min), then in this order `tools/menus.py` (rows in
    `tools/debug/menus.tsv`), `tools/records.py`, `tools/moviesheets.py`. Never run `menus.py` and `records.py` at the same
    time: they make the same savestates. A run whose files did not change is skipped; any new code or font repeats all.
  - After a new tour: `qa_gate.py init .. --build build/gensouroku_en.iso --glob "*.png"`, `todo`, `vqa.py codex`.
    A sheet with the same pixels keeps its verdict.
  - Found and fixed last: "Tamagami", Sakakibara and Wakabayashi were invisible in the shop's boxes and in the affinity
    reading (`docs/re/font.md`, "Centred text").
- **Phase 7 passed (2026-12-27):** `tools/gate.py` (tests, `batches.py check`, width gate, `docs/polish.md`, build,
  audit, leftover scan, smoke). The harness's review of the phase (3 Important) is fixed:
  - `tools/audit.py`: every changed byte of the disc accounted for (exe and SYSTEM.DAT by `romdiff.py --writes`, asm
    ranges pinned in `tools/patch_ranges.txt`; scripts, font, pictures, movies, archive, disc metadata).
  - Widths use the widest typed names (`W`) and each speaker's forms of address (`width_gate.CALLS`); 108 lines rewrapped.
    The one full-name address (Nasuno, low affinity) now reads "Asuka Inami" (seen in a message; the battle-message
    path has the same patch, not seen).
  - `tools/leftover.py` scans the built disc for Japanese; ruled hits in `tools/japanese_left.tsv`.
  - Second review (3 Important) fixed: the width gate rebuilds each battle window with the names the game prints
    between strings (`width_gate.windows`, 9 lines reworded, `14_battles` re-reviewed); the audit wants an exact
    text or three-byte long-text code in every fixed field; battle "family given" is built as given, family
    (`extract.name_swaps`, map 33). Phase 8 to see these battles in the emulator.
  - Harness review of 2026-12-27 (2 Important) fixed: `width_gate.row_problems` walks every path of a scenario script
    and checks rows several strings share (width, 64 characters, no third row): 88 distinct lines got a break or a new
    page where they join (D23). Typed names wider than their field are drawn smaller (D22: name entry, ranking list).
  - Open Minor findings (both reviews): the pre-commit hook does not lint the script; short last lines are not
    flagged; the hook check ignores branches into replaced blocks; the disc audit skips padding after a file's end.
- **Phase 6 passed (2026-12-26):** every line is English (12678 unique), reviewed per batch and per chapter by codex (reports and
  verdicts in `work/qa/story/`, gitignored; findings turned down, with reasons: `reports/*.settled.txt`). A changed line re-opens its
  chapter: `batches.py check` compares the script as it is now with the reviewed chapters and says when to run
  `tools/review.py story`. 214 pictures and every movie with Japanese text redrawn, 36 pictures kept (`gfx/rows.tsv`).
  The harness's second review of the phase (8 findings) is fixed, the changed screens checked from cold boots.
  Seen in the game: title, extras, album, dialogue, training menu, party setup, a combination movie (507) from the disc.
- **Meant to be so:** battle lines the game puts the hero's name into (maps 03, 10, 15, 19, 23, 25-27, 30, 32, 33) start or end
  with `,` `'s` `--`; summon movies 024, 046, 147, 166, 213, 302 and OPENING frames 74-90 have soft smudges where letters
  flew. 魂・手 / 魂・自 = "Manual / Auto" is a guess (battle panel).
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
    item and skill names 182 units (~16 letters; a skill up to 234 is drawn smaller), place names 290, speaker and character names 78 (~6-7 letters), descriptions 800 in all.
  - Translate unique (speaker, jp) once: ~13k strings / 270k characters instead of 57k / 1.2M (phase 6 adapter).
  - Six copies of a developer's note are in the scripts (`※飛河のres-r`.. in `S11_*`): "..." in English.
  - Title is up by frame 600 with no input; it waits for Start (circle alone does nothing).
  - `SLPM_655.98` copy: `work/orig/`. Redump also lists v1.04 (SLPM-65598); not supported.
  - Movies: `tools/pss.py` puts new pictures into a PSS at the same size and timing (played in PCSX2 in place of BUMPER.PSS).
    Only the changed GOPs are new, stuffed with zeros, so the patch stays small.
- **Open bugs:** none in the game. Tooling: pcsx2-headless hung at launch once (`docs/skill-gotchas.md`);
  `tools/smoke.py` retries that case, direct `emu.py` runs should pass a short `--timeout`.
- **Waiting on the user (nothing holds the work up):** staff names whose reading is a guess are marked `?` in `docs/credits.md` (D19).
