# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 2. Debug tool, not started. No build yet.
- **Done:** phase 0 (setup); phase 1 (recon, 2026-12-26): see `docs/re/`. `IMAGE.BIN` is an uncompressed ARC
  (`tools/arc.py x work/arc`), text is plain Shift-JIS, scripts are bytecode with relative jumps (interpreter at
  0x1407E0), fonts are `RES/FONT/*.GF`, graphics text is listed in `docs/re/graphics.md` (`tools/tim2.py`).
- **Next:** phase 2. Reach any scene from a cold boot. Leads: scripts load by name (`res/script/s%02d_op.bin`
  and `res/battle/map/%s.bin` format strings in the ELF), `RES/SCRIPT/*.BIN` has 567 files, the interpreter's
  start stores the script pointer at `gp-0x6008`; battle maps are `RES/BATTLE/MAP/00..50`.
- **Facts for later phases:**
  - Title is up by frame 600 with no input; it waits for Start (circle alone does nothing).
  - `SLPM_655.98` copy: `work/orig/`. Redump also lists v1.04 (SLPM-65598); not supported.
  - Burned-in Japanese in 43 movies (opening, ending, attack and summon names): video replacement is unproven,
    spike it early in phase 6.
- **Open bugs:** none in the game. Tooling: pcsx2-headless hung at launch once (`docs/skill-gotchas.md`);
  `tools/smoke.py` retries that case, direct `emu.py` runs should pass a short `--timeout`.
- **Waiting on the user:** nothing.
