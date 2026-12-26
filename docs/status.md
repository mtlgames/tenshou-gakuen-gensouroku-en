# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 5. Engine spike and marker build, not started.
- **Phase 4 passed (2026-12-26):** `tools/extract.py dump` -> `script/` (57149 strings, 606 files);
  `extract.rebuild` puts text back and fixes jumps and header offsets (`tests/test_extract.py`, ~2 min).
  Formats and exclusions: `docs/re/text.md`.
- **Phase 3 passed (2026-12-26):** `tools/build.py` rebuilds the disc byte-identical (~10 s, ~4 GB in `build/`);
  `tests/test_build.py` runs in every check; the built ISO passes `tools/smoke.py`.
- **Phase 2 passed (2026-12-26):** `tools/debug/` (warp, scenes.tsv, save editor); 141 scenes + 1 stress save,
  all from cold boot; notes in `docs/re/debug.md`.
- **Done:** phase 0 (setup); phase 1 (recon, 2026-12-26): see `docs/re/`. `IMAGE.BIN` is an uncompressed ARC
  (`tools/arc.py x work/arc`), text is plain Shift-JIS, scripts are bytecode with relative jumps (interpreter at
  0x1407E0), fonts are `RES/FONT/*.GF`, graphics text is listed in `docs/re/graphics.md` (`tools/tim2.py`).
- **Next:** phase 5. Marker build: `extract.rebuild` every source -> `build(..., replace={name: bytes})`; the
  ELF (`SLPM_655.98`) is outside IMAGE.BIN, so `build.py` still needs a way to replace it. Decide the font (the
  reader already takes one-byte characters), measure every box, `docs/boxes.tsv`.
- **Facts for later phases:**
  - Translate unique (speaker, jp) once: ~13k strings / 270k characters instead of 57k / 1.2M (phase 6 adapter).
  - `system.json`/`exe.json` strings can't grow yet (`extract.stored` refuses); map field widths and pointers.
  - The name-entry keyboard (ELF 0xC2700) is not in `script/`: replace with a Latin grid in phase 5.
  - Title is up by frame 600 with no input; it waits for Start (circle alone does nothing).
  - `SLPM_655.98` copy: `work/orig/`. Redump also lists v1.04 (SLPM-65598); not supported.
  - Burned-in Japanese in 43 movies (opening, ending, attack and summon names): video replacement is unproven,
    spike it early in phase 6.
- **Open bugs:** none in the game. Tooling: pcsx2-headless hung at launch once (`docs/skill-gotchas.md`);
  `tools/smoke.py` retries that case, direct `emu.py` runs should pass a short `--timeout`.
- **Waiting on the user:** nothing.
