# Text

## Encoding (verified: decodes to coherent Japanese everywhere below)

Plain Shift-JIS (cp932). No custom table, no compression. Strings in data tables end with NUL.

## Scenario script: `RES/SCRIPT/*.BIN` (verified: disassembly of the interpreter)

A byte stream, no header. Interpreter at 0x1407E0; script pointer at `gp-0x6008`; readers: u8 0x14EFF8,
u16 0x14F010, u32 0x14F030 (little-endian, unaligned).

| Byte | Meaning |
|---|---|
| `00` | end |
| `0A` | newline / end of line |
| `FF op args` | command; `op < 0x83`, jump table at 0x1C52FC (most unused ops fall to 0x140894) |
| other | 2-byte SJIS character |

Commands seen in text: `FF 4B` ruby (length byte, then base/ruby bytes, e.g. `ff 4b 01 08`, `ff 4b 03 04`),
`FF 49 nn 00` wait (guess), `FF 4C` (guess: wait for input), `FF 7A` voice line: length, speaker name, `/file.ads`
(guess on the exact layout). Argument lengths for all commands are phase 4's job: take them from each handler.

### Jumps (verified in the handlers)

All targets are **relative, u32, measured from the byte after the operand**, so changing text length means
recomputing every jump that spans it.

| Op | Args | Effect |
|---|---|---|
| `00`, `01` | u32 offset | call (return address pushed) |
| `02` | | return |
| `03` | u8, then u32 offset when the u8 is 0 | sets a jump target used later (0x1408FC) |
| `0A`, `0B` | var u16, compare u8, value (u32 for `0A`, var u16 for `0B`), u32 offset | conditional jump |
| `0C` | mode u8, var u16, bit u8; mode 3 adds u32 offset | flag set/clear/test-jump |

Other commands may jump too (choices, loops): check every handler that writes `gp-0x6008`.

## Battle script: inside `BATTLE/MAP/*.BIN` (verified on samples)

A different VM: `FF op u16 total_length ...`, e.g. `ff 84 08 00 02 00 06 00` precedes a line of text ending `0A`,
`ff 84 08 00 02 00 ff ff` ends it. About 18k characters.

## Text ranges

| Where | What | Size (kana/kanji chars, approx.) |
|---|---|---|
| `RES/SCRIPT/*.BIN` (567 files) | story, events, name pop-ups | ~1.1M (includes repeated branches) |
| `BATTLE/MAP/*.BIN` (51) | battle dialogue, conditions | ~18k |
| `SYSTEM.DAT` | fixed-size records: character, item, skill names; NUL-terminated descriptions (from 0x1E00) | ~2.3k+ |
| `OMAKE/TEXT/*.TXT`, `OMAKE/*.CSV` | bios, sound/voice test titles (CRLF text) | ~5k |
| `ADVMODE/ADVLIST.BIN`, `BG/ADVLIST.BIN` | length-prefixed names | small |
| ELF 0xA8A80 | save title | |
| ELF 0xAD004-0xAD18C | character full names | |
| ELF 0xBF5C8-0xC28D0 | save/load, battle and menu messages | ~2k |
| ELF 0xC2CE0-0xC5120 | kanji table of the name-entry screen (not text) | 3k |
| ELF 0xC5EC0-0xC6240 | name-entry errors | |
| ELF 0xC6AF8-0xC9718 | fortunes, shop lines | ~2.6k |
| ELF 0xC9BA8-0xD4280 | voice file paths (`name/挨拶/1`): **do not translate** | |
| ELF 0xD9758-0xDB690 | name table | |

Found by scanning every file except `ADS`/`PSS`/`TM2`; phase 4 proves coverage with a roundtrip and must re-scan the
sub-containers (`CHAR`, `SKILL`, `MAPMODE`, `TRAMODE` hits looked like binary noise, unproven).
