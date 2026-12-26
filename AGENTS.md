# Tenshou Gakuen Gensouroku (PS2) English translation

Skill: translate-retro-game; `python tools/skill.py` prints its folder. Read its SKILL.md before ROM, text or QA work. `python -X utf8 tools/run_skill.py <script> ARGS` runs one of its scripts from any shell; never paste a `plugins/cache/<hash>` path.

## Commands (run from repo root)
- Build:    `python -X utf8 tools/build.py`  -> build/gensouroku_en.iso (`build(..., replace={})` takes changed IMAGE.BIN entries)
- Extract:  `python -X utf8 tools/extract.py dump`  -> `script/` (keeps English; formats in `docs/re/text.md`)
- Check:    `python -X utf8 tools/check.py`  (every test in `tests/`; the pre-commit hook runs this; fresh clone: `git config core.hooksPath tools/hooks`)
- Gate:     `python -X utf8 tools/gate.py`  (phase 7: check, batches check, widths, polish list, build, `audit.py`, `leftover.py`, smoke; a new asm hook goes in `tools/patch_ranges.txt`)
- Widths:   `python -X utf8 tools/width_gate.py`  (English against the boxes of `tools/boxes_px.py`; `--marker` also builds and boots the marker ISO)
- Marker:   `python -X utf8 tools/marker.py [--torture]`  -> build/marker.iso, torture.iso (ids in every box; all characters)
- Text:     `python -X utf8 tools/batches.py lint | find TEXT | fit TEXT --id ID | fix FILE --since none`; names: `docs/names.tsv` + `tools/names.py`; independent review: `tools/review.py bNNN | story` (a changed line re-opens its chapter's verdict)
- Pictures: `gfx/*.json` + `tools/gfx.py check`; movies `gfx/movies/*.json` + `tools/movies.py make|check|still` (all again: ~11 min), `tools/pss.py`, `tools/frames.py`
- Smoke:    `python -X utf8 tools/smoke.py build/gensouroku_en.iso`  (no argument: the original disc)
- Debug:    `python -X utf8 tools/debug/regen.py` (every scene from a cold boot, ~1 h; `--resume` skips proven ones; scene forms in `docs/re/debug.md`)
- Release:  `python -X utf8 tools/release.py --version X.Y` (written in phase 9; patch + verify; never publish without the user)
- Clean:    `python -X utf8 tools/clean.py` (lists rebuildable/downloadable files; `--yes` deletes)

## Paths
- Original: `rom/Tenshou Gakuen Gensouroku (Japan) (v2.01).iso` (gitignored DVD image; SHA-1 in `rom.sha1`, checked by `tools/check_rom.py`).
- Emulators, this repo's own copies (gitignored; refetch with `tools/run_skill.py fetch_emu.py <name> --version <tag>`): `tools/pcsx2-headless/` qa-1 (all automated runs), `tools/pcsx2/` v2.8.2 (playing, Qt debugger; portable, settings in `tools/emu-config/`), BIOS `tools/bios/ps2-0230j-20080220.bin` (`ps2-bios`).
- Tools, same way: `tools/mkps2iso/` v1.1.1, `tools/armips/` v0.11.0, `tools/xdelta3/` v3.1.0.
- Savestates: `work/states/`. Text: `script/`. Tables: `tbl/`. Glossary: `glossary.md`. RE notes index: `docs/re/README.md`. Fonts and licences: `docs/fonts.md`.

## Rulings
- Edit source files (.py .lua .asm .tbl .json) only with the file-edit tool; scripts here read and analyse, never `.replace()` and write back.
- Subagents: use the plugin's types (`translate-retro-game:translator`, `reviewer`, `visual-qa`, `playtester`, `graphics`), never general-purpose. Independent reviews: the review agent in `docs/decisions.md` D9.
- The user's decisions, with reasons: `docs/decisions.md`. Read it before asking anything; add each new ruling there the same session.
- Player bug reports: GitHub issues (`gh issue list --label bug`). Reproduce in the emulator, fix, commit with `Fixes #N`, update `docs/status.md`.
- `emu.py` runs queue for machine-wide slots shared with other repos: run long ones in the background, don't raise `EMU_SLOTS`, never pipe `emu.py` (the guard blocks it; redirect to a file).

## Status
`docs/status.md`: done, next, open bugs. `docs/status.json`: each phase's check and whether it passed (rules inside); flip `passes` only after its check exits 0. Update both at the end of every session.
