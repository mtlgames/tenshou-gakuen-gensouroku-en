# Skill gotchas

One line each: the reference file it belongs in, then the fact.

- `references/platform-ps2.md`: pcsx2-headless qa-1 intermittently hangs at launch (2026-12-26: 1 of 8 runs, 8 emulator slots busy; empty `log.txt`, no frame, exit 124 at the 300 s default). Cause unknown. The same command passed 3 of 3 right after. Pass a short `--timeout` and retry only when `log.txt` is empty (`tools/smoke.py`).
- `references/setup.md`: PCSX2 GUI keyboard check without stealing focus: portable `inis/PCSX2.ini` with `SetupWizardIncomplete = false`, launch `pcsx2-qt -batch -fastboot -- ISO`, `PostMessage` WM_KEYDOWN/UP to its windows, `PrintWindow` before and after. Do it on a screen that doesn't move on its own.
