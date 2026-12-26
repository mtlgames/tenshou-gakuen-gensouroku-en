# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 4. Extract, not started.
- **Phase 3 passed (2026-12-26):** `tools/build.py` rebuilds the disc byte-identical (~10 s, ~4 GB in `build/`);
  `tests/test_build.py` runs in every check; the built ISO passes `tools/smoke.py`.
- **Phase 2 passed (2026-12-26):** `tools/debug/` (warp, scenes.tsv, save editor); 141 scenes + 1 stress save,
  all from cold boot; notes in `docs/re/debug.md`.
- **Done:** phase 0 (setup); phase 1 (recon, 2026-12-26): see `docs/re/`. `IMAGE.BIN` is an uncompressed ARC
  (`tools/arc.py x work/arc`), text is plain Shift-JIS, scripts are bytecode with relative jumps (interpreter at
  0x1407E0), fonts are `RES/FONT/*.GF`, graphics text is listed in `docs/re/graphics.md` (`tools/tim2.py`).
- **Next:** phase 4. Extract to `script/` with a roundtrip test and full text-range coverage (`docs/re/text.md`);
  changed files go back through `build(..., replace={name: bytes})`.
- **Facts for later phases:**
  - Title is up by frame 600 with no input; it waits for Start (circle alone does nothing).
  - `SLPM_655.98` copy: `work/orig/`. Redump also lists v1.04 (SLPM-65598); not supported.
  - Burned-in Japanese in 43 movies (opening, ending, attack and summon names): video replacement is unproven,
    spike it early in phase 6.
- **Open bugs:** none in the game. Tooling: pcsx2-headless hung at launch once (`docs/skill-gotchas.md`);
  `tools/smoke.py` retries that case, direct `emu.py` runs should pass a short `--timeout`.
- **Waiting on the user:** nothing.
