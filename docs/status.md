# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 3. Identity build, not started. No build yet.
- **Phase 2 passed (2026-12-26):** `tools/debug/` (warp, scenes.tsv, save editor); 141 scenes + 1 stress save,
  all from cold boot; notes in `docs/re/debug.md`.
- **Done:** phase 0 (setup); phase 1 (recon, 2026-12-26): see `docs/re/`. `IMAGE.BIN` is an uncompressed ARC
  (`tools/arc.py x work/arc`), text is plain Shift-JIS, scripts are bytecode with relative jumps (interpreter at
  0x1407E0), fonts are `RES/FONT/*.GF`, graphics text is listed in `docs/re/graphics.md` (`tools/tim2.py`).
- **Next:** phase 3. `tools/build.py`: unpack and repack the disc with no edits, byte-identical, as a test
  (`docs/re/archive.md`, `tools/arc.py`, `tools/mkps2iso/`); it must call `tools/check_rom.py` first.
- **Facts for later phases:**
  - Title is up by frame 600 with no input; it waits for Start (circle alone does nothing).
  - `SLPM_655.98` copy: `work/orig/`. Redump also lists v1.04 (SLPM-65598); not supported.
  - Burned-in Japanese in 43 movies (opening, ending, attack and summon names): video replacement is unproven,
    spike it early in phase 6.
- **Open bugs:** none in the game. Tooling: pcsx2-headless hung at launch once (`docs/skill-gotchas.md`);
  `tools/smoke.py` retries that case, direct `emu.py` runs should pass a short `--timeout`.
- **Waiting on the user:** nothing.
