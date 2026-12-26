# Status

Updated at the end of every session. Keep it to what the next session needs; history is in git.

- **Phase:** 1. Research and recon, not started. No build yet.
- **Done:** phase 0 (setup, 2026-12-26). The dump matches Redump v2.01 (SLPM-66382 by MD5; its executable is
  still named `SLPM_655.98`). `emu.py --selfcheck` passed; Enter (Start) changes the title screen in the PCSX2 GUI.
- **Next:** recon. Facts so far:
  - Disc files (LBA, size): `/SYSTEM.CNF` 285; `/SLPM_655.98` 286, 903612 bytes; `/MODULES/*.IRX` 728-1055;
    `/IMAGE.BIN` 1056, 1928929280 bytes; `/DUMMY.` 942916, 104857600 bytes. Everything of interest is presumably inside
    IMAGE.BIN (format not looked at yet).
  - `SLPM_655.98` is copied to `work/orig/` only if you extract it: `tools/run_skill.py iso9660.py x ISO OUTDIR`.
  - Title is up by frame 600 with no input; it waits for Start (pressing only circle does nothing).
  - Redump also lists v1.04 (SLPM-65598); not supported here.
- **Open bugs:** none in the game. Tooling: pcsx2-headless hung at launch once (`docs/skill-gotchas.md`);
  `tools/smoke.py` retries that case, direct `emu.py` runs should pass a short `--timeout`.
- **Waiting on the user:** nothing.
