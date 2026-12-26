# Text

## Encoding (verified: `tests/test_extract.py` round trip)

Plain Shift-JIS (cp932). No custom table, no compression. The reader takes any non-lead byte as a one-byte
character (developer lines in the scripts use ASCII), so half-width text is possible.

## Extraction (verified: `tests/test_extract.py`)

`tools/extract.py dump` writes `script/`; `extract.rebuild(layout, data, {id: text})` puts text back and fixes
pointers; `tools/textfmt.py` has the token syntax (`[n] [w] [p:N] [r:..] [c:hex]`). `id` is the file offset.

| `script/` | Source | Stored as |
|---|---|---|
| `scenario/` | `RES/SCRIPT/*.BIN` | bytecode; choices and place names have a u8 length |
| `battle/` | `RES/BATTLE/MAP/*.BIN` | battle bytecode; title/win/lose strings NUL-terminated |
| `system.json` | `RES/SYSTEM.DAT` | records: character, item, skill names, descriptions |
| `advlist_*.json` | `ADVMODE/ADVLIST.BIN`, `BG/ADVLIST.BIN` | u32 length + name |
| `omake/` | `OMAKE/*.CSV` (first column), `OMAKE/TEXT/BU*.TXT` | CRLF text |
| `exe.json` | `SLPM_655.98` | NUL strings, rewritten in place |

57k strings, 1.2M characters; unique (speaker, jp) pairs are only ~13k / 270k, so translate each once (phase 6).

Left out: developer leftovers `SCRIPT/SCR1_*`, `SCR2_*` (old command layouts; only test maps name them),
`S02_OP_` (old draft), `BATTLE/MAP/YTEST_001`; voice-file paths; the name-entry keyboard grid at ELF
0xC2700-0xC5120 (needs engine work, phase 5); graphics text (`graphics.md`).

## Scenario script (verified: every command parsed, every jump lands on a command; `tools/scr.py`)

A byte stream, no header. Interpreter at 0x1407E0, jump table 0x1C52FC, script pointer `gp-0x6008`; main reader
0x1405D8: `00` end/return, `0A` line end, `FF op args` command, else one character. `tools/scr.py` holds every
argument layout. `ff 23` reads 2 bytes, but one `S03_02ROUKA` use stores 1 (training mode never returns there).

| Command | What |
|---|---|
| `ff 00/01` u32 | goto / call (relative, from the byte after the operand); `02` returns |
| `ff 0a/0b`, `0c`, `14`, `1e`, `4a` | conditional jumps, same relative u32 |
| `ff 16/17/18` | choice list: u8 length + text, u32 target; chained while the next byte is 16-18 |
| `ff 49` u16 / `ff 4c` | pause / wait for input, inside sentences |
| `ff 4b 03` | ruby reading (u8 length), written before its kanji; dropped in English |
| `ff 50` / `ff 56` | open a message window (byte 2 of `50` = speaker id) / narration window |
| `ff 59` | place name (u8 length) |
| `ff 7a` | voice file, `speaker/file` |

## Battle script (verified: all 27 scripted maps parse, jumps on commands; `tools/batl.py`)

Interpreter 0x128DA8, jump table 0x1C03B0. `ff op u16 length ...` except `00/01` (u32 jump), `0a/0b` (5 bytes +
u32), `0c/0d` (u16 + u32), `14` (choices), `02`, `72` (newline). `ff 84 08 00 02 00 <speaker> 00 00` opens a
line that ends `0A`. Header: [7] script, [9]-[14] strings, [23] end of the string block (16-aligned).

## Limits seen so far (guess; phase 5 measures)

- The line buffer holds 36 bytes per line (0x1405D8: cell < 0x24).
- Choice text: under 40 bytes (handler's "選択肢の文字が長すぎます" assert).
- `system.json` / `exe.json` strings may not grow past their original bytes until field widths or pointers are
  mapped (`extract.stored`).
