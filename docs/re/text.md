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
| `omake/` | `OMAKE/*.CSV` (first column), `OMAKE/TEXT/*.TXT` (`TEST.TXT` is the dog's) | CRLF text |
| `exe.json` | `SLPM_655.98` | NUL strings, 8-aligned, in place |

57k strings, 1.2M characters; unique (speaker, jp) pairs are only ~13k / 270k, so translate each once (phase 6).

Left out: developer leftovers `SCRIPT/SCR1_*`, `SCR2_*` (old command layouts; only test maps name them),
`S02_OP_` (old draft), `BATTLE/MAP/YTEST_001`; voice files and folders (ELF 0xC9800-0xD4280, 0xD9CB0-0xDA470:
translating those mutes the battle voices); the name-entry
keyboard grid at ELF 0xC2700-0xC50B0 (replaced by `asm/name_entry.asm`); graphics text (`graphics.md`).

In `script/` but **never translated** (`boxes_px.box` returns None, `tools/width_gate.py` refuses English): column names
of the extras' CSV files, which the game looks up (`画像`, `タイトル`, `フラグ`..: translated, the album can't open its
pictures); digits copied two bytes at a time; test mode (0x112AB0, entered only from inside itself) and the battle debug
viewer (`gp-0x6148`, only ever written by unused code); two lines the code replaces; the save title for the console's
browser; `BG/ADVLIST.BIN` (the game opens only the copy in `ADVMODE/`).

## Scenario script (verified: every command parsed, every jump lands on a command; `tools/scr.py`)

A byte stream, no header. Interpreter at 0x1407E0, jump table 0x1C52FC, script pointer `gp-0x6008`; main reader
0x1405D8: `00` end/return, `0A` wait for the button, then an empty window (`[w]`), `FF op args` command, else one
character. A window shows two lines, split by `FF 4C` (`[n]`). `tools/scr.py` holds every
argument layout. `ff 23` reads 2 bytes, but one `S03_02ROUKA` use stores 1 (training mode never returns there).

| Command | What |
|---|---|
| `ff 00/01` u32 | goto / call (relative, from the byte after the operand); `02` returns |
| `ff 0a/0b`, `0c`, `14`, `1e`, `4a` | conditional jumps, same relative u32 |
| `ff 16/17/18` | choice list: u8 length + text, u32 target; chained while the next byte is 16-18 |
| `ff 49` u16 / `ff 4c` | pause / line break, inside sentences |
| `ff 4b 03` | ruby reading (u8 length), written before its kanji; dropped in English |
| `ff 50` / `ff 56` | open a message window (byte 2 of `50` = speaker id) / narration window |
| `ff 59` | place name (u8 length) |
| `ff 7a` | voice file, `speaker/file` |

## Battle script (verified: all 27 scripted maps parse, jumps on commands; `tools/batl.py`)

Interpreter 0x128DA8, jump table 0x1C03B0. `ff op u16 length ...` except `00/01` (u32 jump), `0a/0b` (5 bytes +
u32), `0c/0d` (u16 + u32), `14` (choices), `02`, `72` (newline). `ff 84 08 00 02 00 <speaker> 00 00` opens a
line that ends `0A`. `75` colour and `76` ruby (`[r:..]`) sit inside sentences. Header: [7] opening script, [9]-[14]
strings, [23] end of the string block (16-aligned); [5] table of [6] phases, 0x40 bytes each, +8 = offset of the
phase's **event script** (0 = none), all at the end of the file, 64-aligned (77 scripts, ~550 strings).

## Shared windows

The window scrolls when a third line starts. Some strings share it with a neighbour: `"joined": "before" / "after" /
"both"` in `script/` means other text, or a line break of the script itself (before a choice or the emotion wheel),
comes in the same window. Such a page keeps the Japanese number of lines; every other page may use two, and `[w]` adds
a page anywhere.

## Text that grows (verified in-game with `tools/marker.py`; `tools/fields.py`)

Scripts, name lists and text files are rebuilt, so any length goes. Fixed fields keep English that fits; longer
English goes to a list inside SYSTEM.DAT (offset 0x2044C, up to 64 KB) and the field holds `01 xx yy`, a quarter of
its offset in the list as two 7-bit numbers with the high bit set. The engine patch (`long_text` in `asm/vwf.asm`)
follows the code wherever a string is drawn, measured, wrapped, put in the message window or used as a sprintf format.

| Field | Room (bytes, without NUL) |
|---|---|
| SYSTEM.DAT characters (0x140 records from 0x140) | 7, next field at +8 |
| SYSTEM.DAT items (0x40 records from 0x7D00), skills (0x3C records from 0xC800) | 15 |
| SYSTEM.DAT descriptions (from 0x20449) | any: pointers at +0x3C (items) and +0x38 (skills), file offsets |
| ADVLIST names | 6 (copied to `char[7]` at 0x1ED988 + 0x204) |
| executable strings | up to the next multiple of 8 |
| hero's default names (ELF 0xD9A20, 0xD9A28, 0xDAE68, 0xDAE70) | 5, copied as 5 bytes; nicknames 0xBEB18, 0xC50B0: 8 |

Limits left (checked by `extract.stored` and `tools/width_gate.py`): a choice under 40 bytes, else the game stops at
0x140D00 ("選択肢の文字が長すぎます"); a dialogue line 64 characters, a battle message line 36. A place name over 14 bytes
stops it at 0x142D9C, so `build.english` moves it to the long texts. A stop shows as `MODE 0` in the log and the
console's browser on screen. The long texts hold 64 KB, each different text once; the 82 place names fit easily.

Text the game copies or overwrites, found with the marker build (all linted by `tools/width_gate.py`):
- Forms of address (君, さん.. for `[c:ff340300]`) are copied to 16 bytes on the stack: `copy_long_text`, 15 characters.
- Four training results (0xC9040, 0xC90C0, 0xC90E8, 0xC91E0) are copied with the byte count of the Japanese: `fields.COPIED`.
  The default given name too (4 + 1 bytes, 0x13D298): the patch copies its end mark with it, else a sixth letter typed in
  the last game stayed ("Asukay").
- The fortune teller appends "-san, is it?" to a name (strcat, 0x155174); the name may be a long-text code, so
  `message_begin` follows a code at the start only when nothing comes after it. No other strcat builds text.
- `１位` (0xDB3F8): the ranking writes the digit into its second byte, so it keeps a full-width `１` first, 6 characters.
- Item and skill descriptions show twice: wrapped in 208 units x 4 lines (skills: 5), and whole on one line across the battle
  screen (drawn at size 20 by the patch): 800 units in all.
- Four questions are drawn at a fixed x that centres the Japanese: `centred_general` / `centred_clipped` centre them.
