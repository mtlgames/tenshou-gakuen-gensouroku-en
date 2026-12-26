# Reverse-engineering notes

One file per subsystem (text engine, pointers, compression, font, graphics). Mark every finding with how far it is
proven, so a later session doesn't build on a guess:

- **verified** - and how: a decoded known string, a corrupt-and-boot test, a breakpoint hit on the drawing path, a
  passing roundtrip test. Name the test or savestate.
- **guess** - and why it seems likely (byte pattern, another game, an earlier patch's notes). Promote it to verified
  before code depends on it.

Addresses are for the dump in `rom.sha1` unless a note says otherwise.

| File | Covers | State |
|---|---|---|
| `debug.md` | scene warps, string viewer, save editor, mode/money addresses | verified by `tools/debug/regen.py` |
| `archive.md` | disc, `IMAGE.BIN` (ARC), sub-containers, executable, free space | verified / containers partly guessed |
| `text.md` | encoding, script bytecode, jumps, `script/` extraction, shared windows, fields that grow, what stays Japanese | verified by `tests/test_extract.py` and the marker build |
| `font.md` | the two `.GF` fonts, the text routines, the English engine (`asm/`), name entry | verified in game with `tools/marker.py`; boxes in `docs/boxes.tsv` |
| `graphics.md` | every Japanese element drawn as graphics or burned into video | static sweep done; no emulator tour yet |
