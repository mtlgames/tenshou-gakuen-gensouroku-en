# Skill gotchas

One line each: the reference file it belongs in, then the fact.

- `references/platform-ps2.md`: mkps2iso 1.1.1 is not byte-exact out of the box on UDF+ISO9660 DVDs when a name differs between the two (ISO `DUMMY.`, UDF `dummy`): dumps2iso writes `dummy` and loses the dot. Put `name="dummy."` in the XML and patch the UDF File Identifier Descriptor back (length, name, CRC, checksum).
- `references/platform-ps2.md`: pcsx2-headless qa-1 intermittently hangs at launch (2026-12-26: 1 of 8 runs, 8 emulator slots busy; empty `log.txt`, no frame, exit 124 at the 300 s default). Cause unknown. The same command passed 3 of 3 right after. Pass a short `--timeout` and retry only when `log.txt` is empty (`tools/smoke.py`).
- `references/emulator-qa.md`: `scene_states.py` scene names become folder names: `:` (as in `str:<script>:<off>`) crashes emu.py on Windows, use a file-safe alias. A scenes.tsv row is tab-separated: Edit can drop the tab.
- `references/setup.md`: PCSX2 GUI keyboard check without stealing focus: portable `inis/PCSX2.ini` with `SetupWizardIncomplete = false`, launch `pcsx2-qt -batch -fastboot -- ISO`, `PostMessage` WM_KEYDOWN/UP to its windows, `PrintWindow` before and after. Do it on a screen that doesn't move on its own.
- `references/platform-ps1.md` (armips): an `@@label` belongs to the last global label, so a global label in the middle of a routine hides the `@@` ones before it. `equ`/`-strequ` names are matched without case: `WIDTHS` and a label `widths` clash.
- `references/pipeline.md` §Extract: strings of the executable can be lookup keys (CSV column names, voice folder names). A marker build shows it at once: a menu that can't open a file. Keep them out of the translatable list.
- `references/pipeline.md` §Marker: fill the marker to the box, not to the Japanese, and mark strings that share a window with the next one; a trailing script line break scrolls a full two-line marker away and looks like an engine bug.
- `references/pipeline.md` §Extract: maps can hold further scripts at the end of the file, reached from a table of phases. A test that searches the rest of each file for kana (with pictures zeroed) finds them.
- `references/pipeline.md` §Marker: a text wider than its box makes unsigned centring math wrap, so it lands off screen: an empty window in the marker build can mean "too wide", not "not drawn".
- `references/pipeline.md` §Marker: tour every place a string is shown, not one per group: descriptions fitted their wrapped box but ran off the one-line battle banner.
